#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/update_all_feeds.py - Mise à jour batch multi-plateformes.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from core.collector import collect_feed
from core.scheduler import get_all_platform_users
from infra.db_manager import test_connection, init_db
from infra.logger import get_logger

logger = get_logger("update_all_feeds")


def get_local_users() -> list:
    """Fallback : lire data/{platform}/{user}/ localement."""
    result   = []
    data_dir = ROOT / "data"
    if not data_dir.exists():
        return result
    platforms = ["tiktok", "instagram", "facebook"]
    for pf in platforms:
        pf_dir = data_dir / pf
        if pf_dir.exists():
            for u in sorted(pf_dir.iterdir()):
                if u.is_dir() and not u.name.startswith("."):
                    result.append((pf, u.name))
    return result


def main():
    print("=" * 60)
    print("MISE À JOUR BATCH — MULTI-PLATEFORMES".center(60))
    print("=" * 60)

    if not test_connection():
        print("[ERROR] Connexion MySQL échouée")
        input("\nEntrée pour quitter...")
        sys.exit(1)

    init_db()

    users = get_all_platform_users()
    if not users:
        users = get_local_users()
    if not users:
        print("[ERROR] Aucun utilisateur trouvé")
        input("\nEntrée pour quitter...")
        return

    print(f"\n[INFO] {len(users)} utilisateur(s) à mettre à jour")
    time.sleep(2)

    success = fail = 0
    delay   = 10

    for i, (platform, username) in enumerate(users, 1):
        print(f"\n[{i}/{len(users)}] [{platform}] @{username}...")
        try:
            collect_feed(platform, username)
            print(f"[SUCCESS] [{platform}] @{username}")
            success += 1
        except Exception as e:
            print(f"[ERROR] [{platform}] @{username} : {e}")
            fail += 1
        if i < len(users):
            print(f"Pause {delay}s...")
            time.sleep(delay)

    print("\n" + "=" * 60)
    print(f"  Succès : {success}  |  Échecs : {fail}  |  Total : {len(users)}")
    print("=" * 60)
    input("\nEntrée pour quitter...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrompu")
        sys.exit(0)
