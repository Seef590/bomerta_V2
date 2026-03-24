#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/downloader.py - Téléchargeur parallèle avec retry (remplace omerta_downloader.py).
Consomme la table `queue`, télécharge avec les cookies/proxy du compte actif,
met à jour la DB en conséquence.
"""

import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Optional

from infra.account_manager import (
    get_active_account_blocking,
    mark_account_cooldown,
    mark_account_banned,
    mark_account_used,
    wait_for_rate_limit,
)
from infra.db_manager import get_connection
from infra.logger import get_logger
from infra.queue_manager import (
    get_next_pending,
    mark_queue_done,
    mark_queue_failed,
)

logger = get_logger("downloader")

ROOT = Path(__file__).parent.parent
YT_DLP_CONFIG = ROOT / "yt_dlp_path.txt"


# ═══════════════════════════════════════════════════════════════════
#  CONFIGURATION
# ═══════════════════════════════════════════════════════════════════

def _get_settings() -> dict:
    cfg_file = ROOT / "config" / "settings.json"
    try:
        return json.loads(cfg_file.read_text(encoding="utf-8"))
    except Exception:
        return {"downloads_dir": "downloads", "max_retries": 3, "max_workers": 3}


def get_yt_dlp_path() -> str:
    if YT_DLP_CONFIG.exists():
        p = YT_DLP_CONFIG.read_text(encoding="utf-8").strip()
        if p and Path(p).exists():
            return p
    for c in [ROOT / "yt-dlp.exe", ROOT / "yt-dlp"]:
        if c.exists():
            return str(c)
    return "yt-dlp"


# ═══════════════════════════════════════════════════════════════════
#  NOM DE FICHIER PROPRE
# ═══════════════════════════════════════════════════════════════════

def _clean_filename(text: str, max_len: int = 100) -> str:
    if not text:
        return "video_sans_titre"
    text = re.sub(r"\(\d{10,}\)", "", text)
    text = re.sub(r"\b\d{10,}\b", "", text)
    text = re.sub(r"#\d+", "", text)
    text = re.sub(r"[\\/*?:\"<>|]", "", text)
    text = re.sub(r"\s+", " ", text).strip(" .-_")
    if not text:
        text = "video_sans_titre"
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0] + "..."
    return text


def _unique_path(directory: Path, base: str, ext: str = ".mp4") -> Path:
    p = directory / f"{base}{ext}"
    i = 1
    while p.exists():
        p = directory / f"{base}_{i}{ext}"
        i += 1
    return p


# ═══════════════════════════════════════════════════════════════════
#  MISE À JOUR BASE
# ═══════════════════════════════════════════════════════════════════

def _mark_video_downloaded(video_id: str, account_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE videos SET status = 'downloaded', downloaded_at = %s, account_id = %s
        WHERE id = %s
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), account_id, video_id))
    conn.commit()
    cursor.close()
    conn.close()


def _mark_video_failed(video_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE videos SET status = 'failed' WHERE id = %s", (video_id,))
    conn.commit()
    cursor.close()
    conn.close()


# ═══════════════════════════════════════════════════════════════════
#  TÉLÉCHARGEMENT D'UNE VIDÉO
# ═══════════════════════════════════════════════════════════════════

def _download_one(item: dict, account: dict, output_dir: Path,
                  max_retries: int) -> bool:
    """
    Télécharger une entrée de queue.
    Retourne True si succès.
    Gère les erreurs 429/403 en levant des RuntimeError.
    """
    yt_dlp = get_yt_dlp_path()
    url     = item["url"]
    title   = item.get("title") or "video"
    clean   = _clean_filename(title)

    username = item.get("tiktok_username", "unknown")
    dest_dir = output_dir / username
    dest_dir.mkdir(parents=True, exist_ok=True)

    output_template = str(_unique_path(dest_dir, clean, ".%(ext)s"))

    cmd = [
        yt_dlp,
        url,
        "-o", output_template,
        "--no-mtime",
        "--embed-metadata",
        "--no-part",
        "--retries", str(max_retries),
        "--socket-timeout", "30",
        "--no-check-certificate",
        "--force-ipv4",
        "--quiet",
        "--progress",
    ]

    if account.get("cookies_path") and Path(account["cookies_path"]).exists():
        cmd += ["--cookies", account["cookies_path"]]
    if account.get("proxy"):
        cmd += ["--proxy", account["proxy"]]

    logger.info(f"Téléchargement : {clean} ({url[:60]}...)")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            shell=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

        if result.returncode == 0:
            logger.info(f"✅ OK : {clean}")
            return True

        err = result.stderr + result.stdout
        if "429" in err:
            raise RuntimeError("HTTP 429")
        elif "403" in err:
            raise RuntimeError("HTTP 403")
        elif "timeout" in err.lower():
            logger.warning(f"Timeout pour {url}")
            return False
        else:
            logger.error(f"Échec yt-dlp ({result.returncode}) : {err[:150]}")
            return False

    except subprocess.TimeoutExpired:
        logger.warning(f"Timeout subprocess pour {url}")
        return False
    except RuntimeError:
        raise
    except Exception as e:
        logger.error(f"Exception téléchargement : {e}")
        return False


# ═══════════════════════════════════════════════════════════════════
#  BOUCLE PRINCIPALE
# ═══════════════════════════════════════════════════════════════════

def process_queue(batch_size: int = 20):
    """
    Consommer la queue par lots de `batch_size`.
    Télécharge en parallèle (ThreadPoolExecutor).
    """
    settings   = _get_settings()
    max_workers = settings.get("max_workers", 3)
    max_retries = settings.get("max_retries", 3)
    output_dir  = Path(settings.get("downloads_dir", "downloads"))
    output_dir.mkdir(parents=True, exist_ok=True)

    items = get_next_pending(limit=batch_size)
    if not items:
        logger.info("Queue vide — rien à télécharger")
        return

    logger.info(f"{len(items)} élément(s) à traiter | workers={max_workers}")

    account = get_active_account_blocking()

    def _worker(item: dict):
        wait_for_rate_limit(account["id"])
        try:
            success = _download_one(item, account, output_dir, max_retries)
        except RuntimeError as e:
            err = str(e)
            if "429" in err:
                mark_account_cooldown(account["id"])
            elif "403" in err:
                mark_account_banned(account["id"])
            mark_queue_failed(item["id"], max_retries)
            _mark_video_failed(item["video_id"])
            return False

        mark_account_used(account["id"])

        if success:
            mark_queue_done(item["id"])
            _mark_video_downloaded(item["video_id"], account["id"])
            return True
        else:
            mark_queue_failed(item["id"], max_retries)
            return False

    success_count = 0
    fail_count    = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_worker, item): item for item in items}
        for future in as_completed(futures):
            try:
                if future.result():
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                logger.error(f"Worker exception : {e}")
                fail_count += 1

    logger.info(f"Résumé : ✅ {success_count} | ❌ {fail_count}")
