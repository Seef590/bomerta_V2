import argparse
import json
import sys
from pathlib import Path

from app.config import AppPaths
from app.exceptions import AppError
from app.healthcheck import health_exit_code, run_health_check
from app.storage import apply_migration, archive_runtime_state, migration_plan, reconcile_state, reset_plan


ROOT = Path(__file__).resolve().parent
PATHS = AppPaths.from_root(ROOT)


def configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def build_parser():
    parser = argparse.ArgumentParser(description="Smart Downloader local securise")
    parser.add_argument("--health-check", action="store_true", help="diagnostic local en lecture seule")
    parser.add_argument("--reconcile-state", action="store_true", help="inspecte l'etat sans le modifier")
    parser.add_argument("--migrate-state", action="store_true", help="affiche le plan de migration")
    parser.add_argument("--apply", action="store_true", help="applique explicitement une operation destructive")
    subparsers = parser.add_subparsers(dest="command")
    reset = subparsers.add_parser("reset", help="archive les fichiers temporaires et journaux")
    reset.add_argument("--dry-run", action="store_true", help="affiche uniquement les fichiers concernes")
    reset.add_argument("--apply", action="store_true", help="archive apres confirmation")
    return parser


def print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run_cli(arguments=None):
    configure_stdio()
    args = build_parser().parse_args(arguments)
    if args.health_check:
        results = run_health_check(PATHS)
        for item in results:
            print(f"[{item.status}] {item.name}: {item.detail}")
        return health_exit_code(results)
    if args.reconcile_state:
        findings = reconcile_state(PATHS.data, PATHS.downloads)
        print_json(findings)
        return 1 if any(item["severity"] == "ERROR" for item in findings) else 0
    if args.migrate_state:
        actions = migration_plan(PATHS.data)
        if not args.apply:
            print("DRY-RUN: aucune donnee modifiee.")
            print_json(actions)
            return 0
        confirmation = input("Tapez MIGRER pour creer les sauvegardes et appliquer: ").strip()
        if confirmation != "MIGRER":
            print("Migration annulee.")
            return 2
        print_json(apply_migration(PATHS.data))
        return 0
    if args.command == "reset":
        candidates = reset_plan(PATHS)
        if args.dry_run or not args.apply:
            print("DRY-RUN: les telechargements et donnees utilisateur sont preserves.")
            print_json(candidates)
            return 0
        confirmation = input("Tapez ARCHIVER pour archiver logs et temporaires: ").strip()
        if confirmation != "ARCHIVER":
            print("Reinitialisation annulee.")
            return 2
        print_json(archive_runtime_state(PATHS))
        return 0
    from YouTube_Smart_Downloader import run_application

    return run_application()


if __name__ == "__main__":
    try:
        sys.exit(run_cli())
    except AppError as error:
        print(f"ERREUR [{error.code}]: {error}")
        sys.exit(1)
