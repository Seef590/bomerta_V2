#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
infra/account_manager.py - Gestion des comptes multi-plateformes
Rotation automatique, cooldown, ban, token-bucket par compte.
"""

import time
from datetime import datetime, timedelta
from typing import Optional

from infra.db_manager import get_connection
from infra.logger import get_logger

logger = get_logger("account_manager")

_rate_limit_store: dict = {}


# ─────────────────────────── LECTURE ────────────────────────────────

def get_active_account(platform: str = None) -> Optional[dict]:
    """
    Retourner le premier compte actif disponible.
    Si `platform` est précisé, filtrer par plateforme.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if platform:
        cursor.execute("""
            SELECT * FROM accounts
            WHERE platform = %s
              AND (status = 'active'
                OR (status = 'cooldown' AND (cooldown_until IS NULL OR cooldown_until <= %s)))
            ORDER BY last_used ASC
            LIMIT 1
        """, (platform, now))
    else:
        cursor.execute("""
            SELECT * FROM accounts
            WHERE status = 'active'
               OR (status = 'cooldown' AND (cooldown_until IS NULL OR cooldown_until <= %s))
            ORDER BY last_used ASC
            LIMIT 1
        """, (now,))

    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row and row["status"] == "cooldown":
        set_account_status(row["id"], "active")
        row["status"] = "active"

    return row


def get_active_account_blocking(platform: str = None, wait_seconds: int = 30) -> dict:
    """Bloque jusqu'à ce qu'un compte actif soit disponible."""
    while True:
        account = get_active_account(platform)
        if account:
            return account
        logger.warning(f"Aucun compte actif{' [' + platform + ']' if platform else ''}. "
                       f"Nouvelle tentative dans {wait_seconds}s...")
        time.sleep(wait_seconds)


def list_accounts() -> list:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM accounts ORDER BY platform, id")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows


# ─────────────────────────── ÉCRITURE ───────────────────────────────

def add_account(username: str, platform: str = "tiktok",
                proxy: str = None, cookies_path: str = None) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO accounts (username, platform, proxy, cookies_path, status)
        VALUES (%s, %s, %s, %s, 'active')
    """, (username, platform, proxy, cookies_path))
    conn.commit()
    new_id = cursor.lastrowid
    cursor.close()
    conn.close()
    logger.info(f"Compte ajouté : {username} [{platform}] (id={new_id})")
    return new_id


def remove_account(account_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts WHERE id = %s", (account_id,))
    conn.commit()
    cursor.close()
    conn.close()
    logger.info(f"Compte supprimé : id={account_id}")


def set_account_status(account_id: int, status: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE accounts SET status = %s WHERE id = %s", (status, account_id))
    conn.commit()
    cursor.close()
    conn.close()


def mark_account_used(account_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE accounts SET last_used = %s WHERE id = %s",
                   (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), account_id))
    conn.commit()
    cursor.close()
    conn.close()


def mark_account_cooldown(account_id: int, minutes: int = 30):
    until = (datetime.now() + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE accounts SET status = 'cooldown', cooldown_until = %s WHERE id = %s
    """, (until, account_id))
    conn.commit()
    cursor.close()
    conn.close()
    logger.warning(f"Compte id={account_id} en cooldown jusqu'à {until}")


def mark_account_banned(account_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE accounts SET status = 'banned' WHERE id = %s", (account_id,))
    conn.commit()
    cursor.close()
    conn.close()
    logger.error(f"Compte id={account_id} BANNI")


# ─────────────────────────── RATE LIMIT ─────────────────────────────

def wait_for_rate_limit(account_id: int, max_per_minute: int = 5):
    now = time.time()
    window = 60.0
    timestamps = _rate_limit_store.get(account_id, [])
    timestamps = [t for t in timestamps if now - t < window]

    if len(timestamps) >= max_per_minute:
        sleep_time = window - (now - timestamps[0]) + 0.5
        logger.info(f"Rate-limit compte {account_id} : attente {sleep_time:.1f}s")
        time.sleep(sleep_time)
        timestamps = []

    timestamps.append(time.time())
    _rate_limit_store[account_id] = timestamps
