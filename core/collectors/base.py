#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/collectors/base.py - Classe abstraite pour tous les collecteurs.
Gère : compte actif, rate-limit, stockage DB, queue, erreurs 429/403.
"""

import json
import os
import re
import subprocess
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

from infra.account_manager import (
    get_active_account_blocking,
    mark_account_cooldown,
    mark_account_banned,
    mark_account_used,
    wait_for_rate_limit,
)
from infra.db_manager import get_connection
from infra.logger import get_logger
from infra.queue_manager import enqueue_video

ROOT          = Path(__file__).parent.parent.parent
YT_DLP_CONFIG = ROOT / "yt_dlp_path.txt"


def get_yt_dlp_path() -> str:
    if YT_DLP_CONFIG.exists():
        p = YT_DLP_CONFIG.read_text(encoding="utf-8").strip()
        if p and Path(p).exists():
            return p
    for c in [ROOT / "yt-dlp.exe", ROOT / "yt-dlp"]:
        if c.exists():
            YT_DLP_CONFIG.write_text(str(c), encoding="utf-8")
            return str(c)
    return "yt-dlp"


def run_yt_dlp(cmd: list, timeout: int = 600) -> tuple:
    try:
        p = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, shell=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 999, b"", b"Timeout"
    except Exception as e:
        return 1, b"", str(e).encode()


def extract_json(output: bytes) -> dict:
    text = output.decode("utf-8", errors="ignore").strip()
    start = text.find("{")
    end   = text.rfind("}") + 1
    if start == -1 or end == 0:
        return {}
    try:
        return json.loads(text[start:end])
    except Exception:
        return {}


class BaseCollector(ABC):
    """
    Classe de base pour TikTok, Instagram et Facebook.
    Les sous-classes implémentent :
      - build_url(platform_user) → str
      - extra_yt_dlp_args()      → list  (options supplémentaires)
      - filter_entry(entry)      → bool  (True = garder)
      - parse_entries(data)      → list[dict]  (liste {id, url, title})
    """

    def __init__(self, platform: str):
        self.platform = platform
        self.logger   = get_logger(f"collector.{platform}")

    @abstractmethod
    def build_url(self, platform_user: str) -> str:
        pass

    def extra_yt_dlp_args(self) -> list:
        return []

    def filter_entry(self, entry: dict) -> bool:
        """Retourner True pour garder l'entrée, False pour l'ignorer."""
        return True

    def parse_entries(self, data: dict) -> List[Dict]:
        """
        Parcourir récursivement le JSON yt-dlp et retourner une liste de
        {'id': ..., 'url': ..., 'title': ...}.
        Peut être surchargé par les sous-classes si la structure diffère.
        """
        entries = []

        def _walk(item):
            if isinstance(item, dict):
                if "entries" in item:
                    for e in item["entries"]:
                        _walk(e)
                elif "url" in item or "id" in item:
                    entries.append(item)
            elif isinstance(item, list):
                for sub in item:
                    _walk(sub)

        _walk(data)
        return entries

    # ── Méthode principale ────────────────────────────────────────

    def collect_feed(self, platform_user: str):
        """
        Point d'entrée principal.
        Collecte, filtre, stocke en DB et ajoute à la queue.
        """
        self.logger.info(f"Début collecte [{self.platform}] @{platform_user}")

        account  = get_active_account_blocking(self.platform)
        wait_for_rate_limit(account["id"])

        existing = self._get_existing_ids(platform_user)
        playlist_end = self._playlist_end(len(existing))
        self.logger.info(f"Existant={len(existing)} → limit={playlist_end}")

        try:
            data = self._fetch_with_fallback(platform_user, account, playlist_end)
        except RuntimeError as e:
            err = str(e)
            if "429" in err:
                mark_account_cooldown(account["id"])
                self.logger.error("HTTP 429 → cooldown")
            elif "403" in err:
                mark_account_banned(account["id"])
                self.logger.error("HTTP 403 → banni")
            return
        except Exception as e:
            self.logger.error(f"Collecte échouée : {e}")
            return
        finally:
            mark_account_used(account["id"])

        if not data:
            self.logger.warning("Aucune donnée reçue")
            return

        raw_entries = self.parse_entries(data)
        new_videos  = []

        for entry in raw_entries:
            vid_id = entry.get("id") or ""
            if not vid_id and "url" in entry:
                for part in reversed(str(entry["url"]).split("/")):
                    if part and not part.startswith("http"):
                        vid_id = part
                        break
            if not vid_id or vid_id in existing:
                continue
            if not self.filter_entry(entry):
                continue

            url   = entry.get("url") or self.build_url(platform_user) + f"/{vid_id}"
            title = entry.get("title") or entry.get("description") or f"Video {vid_id}"
            title = re.sub(r"\s+", " ", title).strip()[:200]
            new_videos.append({"id": vid_id, "url": url, "title": title})
            existing.add(vid_id)

        self.logger.info(f"Nouvelles vidéos : {len(new_videos)}")

        if new_videos:
            added = self._save_to_db(platform_user, new_videos, account["id"])
            self.logger.info(f"{added} vidéos insérées + enqueued")

    # ── Méthodes internes ─────────────────────────────────────────

    def _build_cmd(self, url: str, account: dict,
                   playlist_end: Optional[int]) -> list:
        yt = get_yt_dlp_path()
        cmd = [
            yt, "-J", "--flat-playlist",
            "--ignore-errors", "--no-warnings", "--quiet", "--no-call-home",
            "--socket-timeout", "60",
            "--retries", "5",
            "--no-check-certificate",
            "--force-ipv4",
            "--throttled-rate", "100K",
        ] + self.extra_yt_dlp_args()

        if account and account.get("cookies_path"):
            cpath = Path(account["cookies_path"])
            if cpath.exists():
                cmd += ["--cookies", str(cpath)]
        if account and account.get("proxy"):
            cmd += ["--proxy", account["proxy"]]
        if playlist_end:
            cmd += ["--playlist-end", str(playlist_end)]
        cmd.append(url)
        return cmd

    def _fetch_once(self, platform_user: str, account: dict,
                    playlist_end: Optional[int]) -> dict:
        import random, time as _time
        url = self.build_url(platform_user)
        cmd = self._build_cmd(url, account, playlist_end)
        wait = random.uniform(10, 25)
        self.logger.info(f"Attente initiale {wait:.1f}s")
        _time.sleep(wait)

        MAX_RETRIES = 3
        for attempt in range(MAX_RETRIES + 1):
            timeout = 600 if attempt == 0 else 300
            if attempt > 0:
                w = random.uniform(30, 90)
                self.logger.info(f"Retry {attempt} dans {w:.1f}s...")
                _time.sleep(w)

            code, stdout, stderr = run_yt_dlp(cmd, timeout)
            err_str = stderr.decode("utf-8", errors="ignore")

            if code == 0:
                data = extract_json(stdout)
                if data:
                    return data
            elif code != 999:
                if "429" in err_str:
                    raise RuntimeError("HTTP 429")
                elif "403" in err_str:
                    raise RuntimeError("HTTP 403")
        return {}

    def _fetch_with_fallback(self, platform_user: str, account: dict,
                             playlist_end: Optional[int]) -> dict:
        """Essayer les URLs de fallback si la principale échoue."""
        urls = self._fallback_urls(platform_user)
        for url in urls:
            try:
                cmd  = self._build_cmd(url, account, playlist_end)
                code, stdout, stderr = run_yt_dlp(cmd, 600)
                err_str = stderr.decode("utf-8", errors="ignore")
                if code == 0:
                    data = extract_json(stdout)
                    if data:
                        return data
                if "429" in err_str:
                    raise RuntimeError("HTTP 429")
                if "403" in err_str:
                    raise RuntimeError("HTTP 403")
            except RuntimeError:
                raise
            except Exception as e:
                self.logger.warning(f"URL {url} échouée : {e}")
        return {}

    def _fallback_urls(self, platform_user: str) -> list:
        """Peut être surchargé pour fournir des URLs alternatives."""
        return [self.build_url(platform_user)]

    def _playlist_end(self, existing_count: int) -> int:
        if existing_count == 0:
            return 30
        if existing_count > 100:
            return 15
        return 50

    def _get_existing_ids(self, platform_user: str) -> set:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM videos WHERE platform = %s AND platform_user = %s",
            (self.platform, platform_user)
        )
        ids = {row[0] for row in cursor.fetchall()}
        cursor.close()
        conn.close()
        return ids

    def _save_to_db(self, platform_user: str, videos: list,
                    account_id: int) -> int:
        conn   = get_connection()
        cursor = conn.cursor()
        added  = 0
        now    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for v in videos:
            try:
                cursor.execute("""
                    INSERT IGNORE INTO videos
                        (id, platform, platform_user, url, title, status, discovered_at, account_id)
                    VALUES (%s, %s, %s, %s, %s, 'pending', %s, %s)
                """, (v["id"], self.platform, platform_user,
                      v["url"], v["title"], now, account_id))
                conn.commit()
                if enqueue_video(v["id"]):
                    added += 1
            except Exception as e:
                self.logger.warning(f"Erreur insertion {v['id']} : {e}")
                conn.rollback()

        cursor.close()
        conn.close()
        return added
