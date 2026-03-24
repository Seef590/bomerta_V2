#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/scheduler.py - Orchestration multi-plateformes.
"""

import json
import time
from pathlib import Path

from core.collector import collect_feed
from core.downloader import process_queue
from core.processor import run_smartmix
from infra.db_manager import get_connection
from infra.logger import get_logger

logger = get_logger("scheduler")
ROOT   = Path(__file__).parent.parent


def _settings() -> dict:
    try:
        return json.loads((ROOT / "config" / "settings.json").read_text())
    except Exception:
        return {"scheduler_interval_minutes": 60,
                "smartmix_recent": 3, "smartmix_random": 2,
                "delay_between_accounts": 10}


def get_all_platform_users() -> list:
    """Retourner tous les couples (platform, platform_user) distincts."""
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT platform, platform_user FROM videos
        ORDER BY platform, platform_user
    """)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows   # [(platform, platform_user), ...]


def run_once(platform: str, platform_user: str, smartmix_target: int = 4):
    """Cycle complet pour un utilisateur : collecte → SmartMix → download."""
    s = _settings()
    logger.info(f"═══ Cycle [{platform}] @{platform_user} ═══")

    logger.info("1/3 Collecte...")
    collect_feed(platform, platform_user)

    logger.info("2/3 SmartMix → queue...")
    run_smartmix(platform, platform_user,
                 target=smartmix_target,
                 n_recent=s.get("smartmix_recent", 3),
                 n_random=s.get("smartmix_random", 2))

    logger.info("3/3 Téléchargement...")
    process_queue()

    logger.info(f"═══ Fin cycle [{platform}] @{platform_user} ═══")


def run_all_once(smartmix_target: int = 4):
    """Exécuter un cycle pour tous les utilisateurs connus."""
    users = get_all_platform_users()
    if not users:
        logger.warning("Aucun utilisateur en base")
        return
    delay = _settings().get("delay_between_accounts", 10)
    logger.info(f"Cycle global : {len(users)} utilisateur(s)")
    for i, (platform, platform_user) in enumerate(users, 1):
        run_once(platform, platform_user, smartmix_target)
        if i < len(users):
            logger.info(f"Pause {delay}s...")
            time.sleep(delay)


def run_loop(platform: str = None, platform_user: str = None,
             smartmix_target: int = 4):
    """
    Boucle infinie.
    Si platform + platform_user → un seul utilisateur.
    Sinon → tous les utilisateurs.
    """
    s        = _settings()
    interval = s.get("scheduler_interval_minutes", 60) * 60
    target   = f"[{platform}] @{platform_user}" if platform and platform_user else "TOUS"
    logger.info(f"Scheduler démarré | cible={target} | intervalle={interval // 60} min")

    while True:
        try:
            if platform and platform_user:
                run_once(platform, platform_user, smartmix_target)
            else:
                run_all_once(smartmix_target)
        except KeyboardInterrupt:
            logger.info("Scheduler interrompu")
            break
        except Exception as e:
            logger.error(f"Erreur cycle : {e}")

        logger.info(f"Prochain cycle dans {interval // 60} min...")
        time.sleep(interval)
