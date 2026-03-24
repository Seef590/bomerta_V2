#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/test_connection.py - Test de connexion par compte et par plateforme.
Usage :
  python scripts/test_connection.py                  # teste tous les comptes
  python scripts/test_connection.py --platform tiktok
  python scripts/test_connection.py --platform instagram
  python scripts/test_connection.py --platform facebook
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from infra.account_manager import list_accounts
from infra.db_manager import test_connection, init_db
from infra.logger import get_logger

logger        = get_logger("test_connection")
YT_DLP_CONFIG = ROOT / "yt_dlp_path.txt"

TEST_URLS = {
    "tiktok":    "https://www.tiktok.com/@tiktok",
    "instagram": "https://www.instagram.com/instagram/",
    "facebook":  "https://www.facebook.com/facebook/videos",
}

EXTRA_ARGS = {
    "tiktok":    [],
    "instagram": [
        "--user-agent",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 Mobile/15E148 Instagram",
    ],
    "facebook": [
        "--user-agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    ],
}


def get_yt_dlp() -> str:
    if YT_DLP_CONFIG.exists():
        p = YT_DLP_CONFIG.read_text(encoding="utf-8").strip()
        if p and Path(p).exists():
            return p
    for c in [ROOT / "yt-dlp.exe", ROOT / "yt-dlp"]:
        if c.exists():
            return str(c)
    return "yt-dlp"


def test_account(account: dict, platform: str) -> bool:
    yt_dlp   = get_yt_dlp()
    test_url = TEST_URLS.get(platform, TEST_URLS["tiktok"])

    cmd = [yt_dlp, "--dump-json", "--quiet", "--no-warnings",
           "--flat-playlist",                # évite de lister toutes les vidéos
           "--playlist-end", "1",            # ne prend que la première vidéo
           "--socket-timeout", "30", "--no-check-certificate", "--force-ipv4",
           ] + EXTRA_ARGS.get(platform, [])

    if account.get("cookies_path") and Path(account["cookies_path"]).exists():
        cmd += ["--cookies", account["cookies_path"]]
        print(f"  🍪 Cookies : {account['cookies_path']}")
    else:
        print("  🍪 Cookies : aucun")

    if account.get("proxy"):
        cmd += ["--proxy", account["proxy"]]
        print(f"  🌐 Proxy   : {account['proxy']}")

    cmd.append(test_url)
    print(f"  🔗 URL test : {test_url}")

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=45, shell=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

        if result.returncode == 0:
            print("  ✅ Connexion réussie !")
            try:
                data = json.loads(result.stdout)
                if "uploader" in data:
                    print(f"  📝 Uploader : @{data.get('uploader', '?')}")
            except Exception:
                pass
            return True

        err_lower = (result.stderr + result.stdout).lower()
        if "429" in err_lower:
            print("  🚫 HTTP 429 — trop de requêtes")
        elif "403" in err_lower:
            print("  🚫 HTTP 403 — accès refusé (cookies ?)")
        elif "blocked" in err_lower:
            print("  🚫 IP bloquée")
        else:
            print(f"  ❌ Échec ({result.returncode}) : {result.stderr[:120]}")
        return False

    except subprocess.TimeoutExpired:
        print("  ⏱️  Timeout")
        return False
    except Exception as e:
        print(f"  ❌ Exception : {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Test connexion Bomerta v3")
    parser.add_argument("--platform", choices=["tiktok", "instagram", "facebook"],
                        default=None, help="Filtrer par plateforme")
    args = parser.parse_args()

    print("=" * 60)
    print("TEST DE CONNEXION — MULTI-PLATEFORMES".center(60))
    print("=" * 60)

    if not test_connection():
        print("[ERROR] Connexion MySQL échouée")
        input("\nEntrée pour quitter...")
        sys.exit(1)

    init_db()
    accounts = list_accounts()

    if args.platform:
        accounts = [a for a in accounts if a["platform"] == args.platform]
        print(f"\nFiltrage : plateforme = {args.platform}")

    if not accounts:
        print("\n[INFO] Aucun compte enregistré.")
        print("Ajoutez des comptes via Bomerta.py → Outils système → Gérer les comptes")
        input("\nEntrée pour quitter...")
        return

    print(f"\n{len(accounts)} compte(s) à tester\n")
    success = fail = 0

    for a in accounts:
        platform = a.get("platform", "tiktok")
        icons    = {"active": "✅", "cooldown": "⏳", "banned": "🚫"}
        print(f"── [{platform}] id={a['id']} @{a['username']} "
              f"[{icons.get(a['status'], '?')} {a['status']}]")
        if test_account(a, platform):
            success += 1
        else:
            fail += 1
        print()

    print("=" * 60)
    print(f"Résultat : ✅ {success} OK  |  ❌ {fail} échec(s)")
    print("\nConseils :")
    print("  • HTTP 429 → attendez 15-30 min ou changez de proxy")
    print("  • HTTP 403 → renouvelez les cookies")
    print("  • Mettez à jour yt-dlp : yt-dlp --update")
    input("\nEntrée pour quitter...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest interrompu")
        sys.exit(0)