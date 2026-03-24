#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/processor.py - SmartMix multi-plateformes (remplace smartmix.py).
État stocké dans data/{platform}/{platform_user}/state.json.
"""

import json
import random
from pathlib import Path
from typing import Optional

from infra.db_manager import get_connection
from infra.logger import get_logger
from infra.queue_manager import enqueue_video

logger   = get_logger("processor")
ROOT     = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"


# ─────────────────────────── ÉTAT ───────────────────────────────────

def _state_file(platform: str, platform_user: str) -> Path:
    return DATA_DIR / platform / platform_user / "state.json"


def load_state(platform: str, platform_user: str) -> dict:
    f = _state_file(platform, platform_user)
    if not f.exists():
        return {"top_anchor": None, "bot_anchor": None}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return {"top_anchor": None, "bot_anchor": None}


def save_state(platform: str, platform_user: str, state: dict):
    f = _state_file(platform, platform_user)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


# ─────────────────────────── BASE ───────────────────────────────────

def load_videos_from_db(platform: str, platform_user: str) -> list:
    conn   = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id, url, title, status
        FROM videos
        WHERE platform = %s AND platform_user = %s
        ORDER BY discovered_at DESC
    """, (platform, platform_user))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows


# ─────────────────────────── SMARTMIX ───────────────────────────────

def _find_index(videos: list, anchor_url: str) -> Optional[int]:
    if not anchor_url:
        return None
    anchor_id = anchor_url.split("/")[-1].split("?")[0]
    for i, v in enumerate(videos):
        if v["id"] == anchor_id or anchor_url in v["url"]:
            return i
    return None


def run_smartmix(platform: str, platform_user: str, target: int = 4,
                 n_recent: int = 3, n_random: int = 2) -> int:
    """
    Sélectionner `target` vidéos et les ajouter à la queue.
    Retourne le nombre de vidéos mises en queue.
    """
    if target <= 0:
        logger.error("target doit être > 0")
        return 0

    videos = load_videos_from_db(platform, platform_user)
    if not videos:
        logger.warning(f"Aucune vidéo en base pour [{platform}] @{platform_user}")
        return 0

    logger.info(f"SmartMix [{platform}] @{platform_user} : "
                f"{len(videos)} vidéos | cible={target}")

    state      = load_state(platform, platform_user)
    top_anchor = state.get("top_anchor")
    bot_anchor = state.get("bot_anchor")

    # ── Première exécution ─────────────────────────────────────────
    if not top_anchor or not bot_anchor:
        logger.info("Première exécution — initialisation")
        recent   = videos[:min(n_recent, len(videos))]
        pool     = videos[len(recent):]
        rand     = random.sample(pool, min(n_random, len(pool))) if pool else []
        selected = (recent + rand)[:target]

        if not selected:
            return 0

        queued = sum(1 for v in selected if enqueue_video(v["id"]))
        save_state(platform, platform_user, {
            "top_anchor": selected[0]["url"],
            "bot_anchor": selected[-1]["url"],
        })
        logger.info(f"{queued} vidéos en queue (init)")
        return queued

    # ── Exécutions suivantes ───────────────────────────────────────
    top_idx = _find_index(videos, top_anchor)
    bot_idx = _find_index(videos, bot_anchor)

    if top_idx is None or bot_idx is None:
        logger.warning("Ancres introuvables → réinitialisation")
        save_state(platform, platform_user, {"top_anchor": None, "bot_anchor": None})
        return run_smartmix(platform, platform_user, target, n_recent, n_random)

    selected = []

    if top_idx > 0:
        new_above = list(reversed(videos[:top_idx]))
        for v in new_above:
            if len(selected) >= target:
                break
            selected.append(v)

    if len(selected) < target and bot_idx < len(videos) - 1:
        remaining = target - len(selected)
        old_below = videos[bot_idx + 1: bot_idx + 1 + remaining]
        selected.extend(old_below)

    selected = selected[:target]

    if not selected:
        logger.warning("Aucune vidéo sélectionnée")
        return 0

    queued  = sum(1 for v in selected if enqueue_video(v["id"]))
    new_top = selected[0]["url"] if selected else top_anchor
    new_bot = selected[-1]["url"] if selected else bot_anchor
    save_state(platform, platform_user, {"top_anchor": new_top, "bot_anchor": new_bot})

    logger.info(f"SmartMix → {queued} vidéos en queue")
    return queued
