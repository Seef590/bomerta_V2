"""Lanceur de compatibilite pour la reinitialisation sure."""

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    print("Cet ancien outil ne supprime plus aucune donnee directement.")
    print("Ouverture du mode dry-run securise...")
    return subprocess.call([sys.executable, str(ROOT / "main.py"), "reset", "--dry-run"])


if __name__ == "__main__":
    raise SystemExit(main())
