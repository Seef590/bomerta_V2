#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOMERTA v3 - Gestionnaire multi-plateformes (TikTok / Instagram / Facebook)
Interface principale — MySQL + queue + rotation de comptes.
"""

import json
import os
import sys
import time
from pathlib import Path
from typing import List, Dict, Tuple

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from infra.db_manager import init_db, test_connection
from infra.account_manager import (
    add_account, remove_account, list_accounts, set_account_status,
)
from infra.logger import get_logger
from infra.queue_manager import get_queue_stats
from core.collector import collect_feed
from core.processor import run_smartmix, load_state, save_state
from core.downloader import process_queue
from core.scheduler import run_loop, run_once, get_all_platform_users

logger = get_logger("bomerta")

DOWNLOADS_DIR = ROOT / "downloads"
DATA_DIR      = ROOT / "data"
for d in [DOWNLOADS_DIR, DATA_DIR, ROOT / "logs", ROOT / "tmp"]:
    d.mkdir(parents=True, exist_ok=True)

PLATFORMS = ["tiktok", "instagram", "facebook"]
PLATFORM_ICONS = {"tiktok": "🎵", "instagram": "📸", "facebook": "📘"}


# ─────────────────────── CONFIG UTILISATEUR ────────────────────────

def _cfg_file(platform: str, username: str) -> Path:
    return DATA_DIR / platform / username / "user_config.json"

def load_user_config(platform: str, username: str) -> Dict:
    f = _cfg_file(platform, username)
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"smartmix_target": 4, "embed_thumbnail": False}

def save_user_config(platform: str, username: str, cfg: Dict):
    f = _cfg_file(platform, username)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


# ─────────────────────── AFFICHAGE ─────────────────────────────────

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def print_header(title: str):
    print("\n" + "=" * 62)
    print(title.center(62))
    print("=" * 62 + "\n")

def ok(msg):   print(f"✅ {msg}")
def err(msg):  print(f"❌ {msg}")
def warn(msg): print(f"⚠️  {msg}")
def info(msg): print(f"ℹ️  {msg}")
def pause():   input("\nAppuyez sur Entrée pour continuer...")


# ─────────────────────── LISTE DES UTILISATEURS ────────────────────

def get_platform_users() -> List[Tuple[str, str]]:
    """Retourner tous les (platform, username) depuis data/."""
    result = []
    if not DATA_DIR.exists():
        return result
    for platform_dir in sorted(DATA_DIR.iterdir()):
        if not platform_dir.is_dir():
            continue
        platform = platform_dir.name
        if platform not in PLATFORMS:
            continue
        for user_dir in sorted(platform_dir.iterdir()):
            if user_dir.is_dir() and not user_dir.name.startswith("."):
                result.append((platform, user_dir.name))
    return result


# ─────────────────────── GESTION COMPTES ───────────────────────────

def manage_accounts():
    while True:
        clear_screen()
        print_header("GESTION DES COMPTES")
        accounts = list_accounts()
        print(f"Comptes enregistrés : {len(accounts)}\n")
        for a in accounts:
            icon = {"active": "✅", "cooldown": "⏳", "banned": "🚫"}.get(a["status"], "?")
            pficon = PLATFORM_ICONS.get(a["platform"], "🌐")
            print(f"  [{a['id']:2}] {icon} {pficon} @{a['username']:20} "
                  f"proxy={a['proxy'] or 'aucun'}")

        print("\n  1. Ajouter un compte")
        print("  2. Supprimer un compte")
        print("  3. Réactiver un compte")
        print("  4. Retour")
        choice = input("\nChoix : ").strip()

        if choice == "1":
            uname = input("Username (identifiant interne) : ").strip()
            print("Plateforme :")
            for i, p in enumerate(PLATFORMS, 1):
                print(f"  {i}. {p}")
            try:
                pidx = int(input("Choix : ").strip()) - 1
                platform = PLATFORMS[pidx]
            except (ValueError, IndexError):
                err("Choix invalide")
                pause()
                continue
            proxy  = input("Proxy (vide si aucun) : ").strip() or None
            cookie = input("Chemin cookies.txt (vide si aucun) : ").strip() or None
            try:
                new_id = add_account(uname, platform, proxy, cookie)
                ok(f"Compte ajouté [{platform}] id={new_id}")
            except Exception as e:
                err(f"Erreur : {e}")
            pause()

        elif choice == "2":
            try:
                aid = int(input("ID à supprimer : ").strip())
                if input(f"Supprimer id={aid} ? (oui) : ").strip().lower() == "oui":
                    remove_account(aid)
                    ok("Compte supprimé")
            except Exception as e:
                err(f"Erreur : {e}")
            pause()

        elif choice == "3":
            try:
                aid = int(input("ID à réactiver : ").strip())
                set_account_status(aid, "active")
                ok(f"Compte id={aid} réactivé")
            except Exception as e:
                err(f"Erreur : {e}")
            pause()

        elif choice == "4":
            return


# ─────────────────────── ACTIONS UTILISATEUR ───────────────────────

def update_feed(platform: str, username: str):
    clear_screen()
    icon = PLATFORM_ICONS.get(platform, "🌐")
    print_header(f"MISE À JOUR DU FEED — {icon} @{username}")
    print("⏳ Collecte en cours...\n")
    try:
        collect_feed(platform, username)
        ok("Feed mis à jour")
    except Exception as e:
        err(f"Erreur : {e}")
    pause()


def run_smartmix_ui(platform: str, username: str):
    clear_screen()
    print_header(f"SMARTMIX — {PLATFORM_ICONS.get(platform, '')} @{username}")
    cfg     = load_user_config(platform, username)
    current = cfg.get("smartmix_target", 4)
    print(f"Cible actuelle : {current}")
    new_val = input("\nNouvelle cible (vide pour garder) : ").strip()
    if new_val.isdigit() and int(new_val) > 0:
        current = int(new_val)
        cfg["smartmix_target"] = current
        save_user_config(platform, username, cfg)
        ok(f"Cible mise à jour : {current}")

    print(f"\n🎯 SmartMix cible={current}...")
    try:
        queued = run_smartmix(platform, username, target=current)
        ok(f"{queued} vidéos ajoutées en queue")
    except Exception as e:
        err(f"Erreur : {e}")
    pause()


def download_videos_ui(platform: str, username: str):
    clear_screen()
    print_header(f"TÉLÉCHARGEMENT — {PLATFORM_ICONS.get(platform, '')} @{username}")
    stats   = get_queue_stats()
    pending = stats.get("pending", 0)
    info(f"Éléments en queue (pending) : {pending}")
    if pending == 0:
        warn("Queue vide — lancez SmartMix d'abord")
        pause()
        return
    print("\n⏳ Téléchargement en cours...\n")
    try:
        process_queue(batch_size=pending)
        ok("Téléchargement terminé")
    except Exception as e:
        err(f"Erreur : {e}")
    pause()


def auto_mode(platform: str, username: str):
    clear_screen()
    print_header(f"MODE AUTOMATIQUE — {PLATFORM_ICONS.get(platform, '')} @{username}")
    cfg    = load_user_config(platform, username)
    target = cfg.get("smartmix_target", 4)
    info(f"Cible SmartMix : {target}")
    info("Ctrl+C pour arrêter\n")
    try:
        run_loop(platform=platform, platform_user=username, smartmix_target=target)
    except KeyboardInterrupt:
        ok("Mode automatique arrêté")
    pause()


def user_configuration(platform: str, username: str):
    while True:
        clear_screen()
        print_header(f"CONFIGURATION — {PLATFORM_ICONS.get(platform, '')} @{username}")
        cfg        = load_user_config(platform, username)
        target     = cfg.get("smartmix_target", 4)
        embed_thumb = cfg.get("embed_thumbnail", False)
        state      = load_state(platform, username)

        print(f"  1. Cible SmartMix     : {target}")
        print(f"  2. Miniature intégrée : {'✅ Oui' if embed_thumb else '❌ Non'}")
        print(f"  3. Ancres SmartMix    : "
              f"Haut={'✅' if state.get('top_anchor') else '—'} "
              f"Bas={'✅' if state.get('bot_anchor') else '—'}")
        print(f"  4. Réinitialiser les ancres")
        print(f"  5. Retour")
        choice = input("\nChoix : ").strip()

        if choice == "1":
            v = input(f"Nouvelle cible ({target}) : ").strip()
            if v.isdigit() and int(v) > 0:
                cfg["smartmix_target"] = int(v)
                save_user_config(platform, username, cfg)
                ok(f"Cible → {v}")
            pause()
        elif choice == "2":
            cfg["embed_thumbnail"] = not embed_thumb
            save_user_config(platform, username, cfg)
            ok(f"Miniature {'activée' if cfg['embed_thumbnail'] else 'désactivée'}")
            pause()
        elif choice == "4":
            save_state(platform, username, {"top_anchor": None, "bot_anchor": None})
            ok("Ancres réinitialisées")
            pause()
        elif choice == "5":
            return


# ─────────────────────── MENU UTILISATEUR ──────────────────────────

def user_menu(platform: str, username: str):
    while True:
        clear_screen()
        icon = PLATFORM_ICONS.get(platform, "🌐")
        print_header(f"[{platform.upper()}] {icon} @{username}")
        cfg     = load_user_config(platform, username)
        target  = cfg.get("smartmix_target", 4)
        stats   = get_queue_stats()
        pending = stats.get("pending", 0)
        done    = stats.get("done",    0)

        print(f"  📊 Queue : {pending} en attente | {done} terminées")
        print(f"  🎯 SmartMix cible : {target}\n")
        print("  1. Mettre à jour le feed")
        print("  2. SmartMix → ajouter en queue")
        print("  3. Télécharger la queue")
        print("  4. Mode automatique (boucle)")
        print("  5. Configuration")
        print("  6. Retour")
        choice = input("\nChoix : ").strip()

        if choice == "1":   update_feed(platform, username)
        elif choice == "2": run_smartmix_ui(platform, username)
        elif choice == "3": download_videos_ui(platform, username)
        elif choice == "4": auto_mode(platform, username)
        elif choice == "5": user_configuration(platform, username)
        elif choice == "6": return
        else:
            err("Choix invalide")
            pause()


# ─────────────────────── AJOUT / SUPPRESSION ───────────────────────

def add_platform_user():
    clear_screen()
    print_header("AJOUTER UN UTILISATEUR")

    print("Choisissez la plateforme :")
    for i, p in enumerate(PLATFORMS, 1):
        print(f"  {i}. {PLATFORM_ICONS.get(p, '')} {p.capitalize()}")
    try:
        pidx     = int(input("\nChoix : ").strip()) - 1
        platform = PLATFORMS[pidx]
    except (ValueError, IndexError):
        err("Choix invalide")
        pause()
        return

    username = input(f"Nom d'utilisateur {platform} (sans @) : ").strip().lstrip("@")
    if not username:
        err("Nom invalide")
        pause()
        return

    user_dir = DATA_DIR / platform / username
    if user_dir.exists():
        err(f"@{username} [{platform}] existe déjà")
    else:
        user_dir.mkdir(parents=True)
        save_user_config(platform, username,
                         {"smartmix_target": 4, "embed_thumbnail": False})
        ok(f"@{username} [{platform}] ajouté — lancez 'Mettre à jour le feed'")
    pause()


def delete_platform_user():
    clear_screen()
    print_header("SUPPRIMER UN UTILISATEUR")
    users = get_platform_users()
    if not users:
        err("Aucun utilisateur")
        pause()
        return

    for i, (pf, u) in enumerate(users, 1):
        print(f"  {i:2}. {PLATFORM_ICONS.get(pf, '')} [{pf}] @{u}")

    try:
        idx = int(input("\nNuméro (0 annuler) : ").strip()) - 1
        if idx == -1:
            return
        platform, username = users[idx]
        if input(f"⚠️  Supprimer @{username} [{platform}] ? (oui) : ").strip().lower() == "oui":
            import shutil
            shutil.rmtree(DATA_DIR / platform / username, ignore_errors=True)
            shutil.rmtree(DOWNLOADS_DIR / platform / username, ignore_errors=True)
            ok(f"@{username} [{platform}] supprimé")
    except (ValueError, IndexError):
        err("Numéro invalide")
    pause()


# ─────────────────────── OUTILS SYSTÈME ────────────────────────────

def check_installation():
    clear_screen()
    print_header("VÉRIFICATION INSTALLATION")
    yt_found = False
    yt_cfg   = ROOT / "yt_dlp_path.txt"
    if yt_cfg.exists():
        p = yt_cfg.read_text().strip()
        yt_found = bool(p and Path(p).exists())
    if not yt_found:
        try:
            import subprocess as _sp
            r = _sp.run(["yt-dlp", "--version"], capture_output=True,
                        timeout=5, shell=True)
            yt_found = r.returncode == 0
        except Exception:
            pass

    checks = [
        ("MySQL connecté",          test_connection()),
        ("yt-dlp disponible",       yt_found),
        ("infra/db_manager.py",     (ROOT / "infra" / "db_manager.py").exists()),
        ("core/collector.py",       (ROOT / "core" / "collector.py").exists()),
        ("core/collectors/tiktok",  (ROOT / "core" / "collectors" / "tiktok.py").exists()),
        ("core/collectors/insta",   (ROOT / "core" / "collectors" / "instagram.py").exists()),
        ("core/collectors/fb",      (ROOT / "core" / "collectors" / "facebook.py").exists()),
        ("core/downloader.py",      (ROOT / "core" / "downloader.py").exists()),
    ]
    for name, status in checks:
        print(f"  {'✅' if status else '❌'} {name}")
    pause()


def system_tools_menu():
    while True:
        clear_screen()
        print_header("OUTILS SYSTÈME")
        print("  1. Tester la connexion MySQL")
        print("  2. Initialiser / réparer la base")
        print("  3. Vérifier l'installation")
        print("  4. Gérer les comptes")
        print("  5. Retour")
        choice = input("\nChoix : ").strip()

        if choice == "1":
            clear_screen()
            print_header("TEST CONNEXION MYSQL")
            ok("Connexion MySQL OK") if test_connection() else err("Connexion échouée")
            pause()
        elif choice == "2":
            clear_screen()
            print_header("INIT BASE")
            try:
                init_db()
                ok("Base initialisée")
            except Exception as e:
                err(f"Erreur : {e}")
            pause()
        elif choice == "3": check_installation()
        elif choice == "4": manage_accounts()
        elif choice == "5": return
        else:
            err("Choix invalide")
            pause()


# ─────────────────────── MENU PRINCIPAL ────────────────────────────

def main_menu():
    while True:
        clear_screen()
        print_header("BOMERTA v3 — GESTIONNAIRE MULTI-PLATEFORMES")

        users    = get_platform_users()
        accounts = list_accounts()
        stats    = get_queue_stats()
        pending  = stats.get("pending", 0)
        done     = stats.get("done",    0)

        print(f"  📊 Utilisateurs : {len(users)}  "
              f"({sum(1 for p,_ in users if p=='tiktok')} TikTok | "
              f"{sum(1 for p,_ in users if p=='instagram')} Instagram | "
              f"{sum(1 for p,_ in users if p=='facebook')} Facebook)")
        print(f"  🔑 Comptes      : {len(accounts)}")
        print(f"  📥 Queue        : {pending} en attente | {done} terminées\n")
        print("  1. Sélectionner un utilisateur")
        print("  2. Ajouter un utilisateur")
        print("  3. Supprimer un utilisateur")
        print("  4. Mode automatique (tous)")
        print("  5. Outils système")
        print("  6. Quitter")

        choice = input("\nChoix : ").strip()

        if choice == "1":
            if not users:
                err("Aucun utilisateur — ajoutez-en un d'abord")
                pause()
                continue
            clear_screen()
            print_header("SÉLECTION UTILISATEUR")
            for i, (pf, u) in enumerate(users, 1):
                print(f"  {i:2}. {PLATFORM_ICONS.get(pf, '')} [{pf:9}] @{u}")
            print(f"\n   0. Retour")
            try:
                idx = int(input("\nNuméro : ").strip()) - 1
                if idx == -1:
                    continue
                if 0 <= idx < len(users):
                    user_menu(*users[idx])
                else:
                    err("Numéro invalide")
                    pause()
            except ValueError:
                err("Numéro invalide")
                pause()

        elif choice == "2": add_platform_user()
        elif choice == "3": delete_platform_user()

        elif choice == "4":
            clear_screen()
            print_header("MODE AUTOMATIQUE — TOUS LES UTILISATEURS")
            if not users:
                err("Aucun utilisateur")
                pause()
                continue
            for pf, u in users:
                print(f"  {PLATFORM_ICONS.get(pf, '')} [{pf}] @{u}")
            info("Ctrl+C pour arrêter\n")
            try:
                run_loop()
            except KeyboardInterrupt:
                ok("Mode automatique arrêté")
            pause()

        elif choice == "5": system_tools_menu()

        elif choice == "6":
            clear_screen()
            print_header("AU REVOIR !")
            print("Merci d'avoir utilisé Bomerta v3.")
            time.sleep(1)
            sys.exit(0)

        else:
            err("Choix invalide")
            pause()


# ─────────────────────── POINT D'ENTRÉE ────────────────────────────

def main():
    try:
        print("\n🔧 Bomerta v3 — démarrage...")
        if not test_connection():
            err("Impossible de se connecter à MySQL.")
            err("Vérifiez config/settings.json puis relancez.")
            input("\nEntrée pour quitter...")
            sys.exit(1)
        init_db()
        main_menu()
    except KeyboardInterrupt:
        print("\n\n👋 Programme interrompu")
        sys.exit(0)
    except Exception as e:
        err(f"Erreur inattendue : {e}")
        import traceback
        traceback.print_exc()
        input("\nEntrée pour quitter...")
        sys.exit(1)


if __name__ == "__main__":
    main()
