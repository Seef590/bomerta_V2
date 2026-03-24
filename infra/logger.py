#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
infra/logger.py - Logger centralisé (fichiers + console) avec rotation.
"""

import json
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_CONFIG_FILE = Path(__file__).parent.parent / "config" / "settings.json"
_loggers: dict = {}


def _get_logs_dir() -> Path:
    try:
        with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        logs_dir = Path(cfg.get("logs_dir", "logs"))
    except Exception:
        logs_dir = Path("logs")
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_logger(name: str) -> logging.Logger:
    """
    Retourner un logger nommé `name`.
    Chaque logger écrit dans logs/<name>.log (rotation 5 Mo × 3 fichiers)
    et dans la console (niveau WARNING+).
    """
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s [%(name)s] %(levelname)s : %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # ── Handler fichier (rotation) ──
    log_file = _get_logs_dir() / f"{name}.log"
    fh = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=3,
                              encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # ── Handler console ──
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    _loggers[name] = logger
    return logger
