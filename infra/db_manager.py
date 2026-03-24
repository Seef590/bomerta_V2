#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
infra/db_manager.py - Gestionnaire base de données MySQL (multi-plateformes)
Tables : accounts, videos, queue, event_logs
"""

import json
import mysql.connector
from mysql.connector import Error
from pathlib import Path

CONFIG_FILE = Path(__file__).parent.parent / "config" / "settings.json"


def get_db_config() -> dict:
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)["mysql"]


def get_connection():
    cfg = get_db_config()
    try:
        return mysql.connector.connect(
            host=cfg["host"], user=cfg["user"],
            password=cfg["password"], database=cfg["database"],
            autocommit=False, charset="utf8mb4",
        )
    except Error as e:
        raise ConnectionError(f"Connexion MySQL impossible : {e}") from e


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id              INT AUTO_INCREMENT PRIMARY KEY,
            username        VARCHAR(100) UNIQUE NOT NULL,
            platform        ENUM('tiktok','instagram','facebook') DEFAULT 'tiktok',
            proxy           VARCHAR(255)  DEFAULT NULL,
            cookies_path    VARCHAR(512)  DEFAULT NULL,
            status          ENUM('active','cooldown','banned') DEFAULT 'active',
            last_used       DATETIME      DEFAULT NULL,
            cooldown_until  DATETIME      DEFAULT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS videos (
            id              VARCHAR(100) PRIMARY KEY,
            platform        ENUM('tiktok','instagram','facebook') NOT NULL,
            platform_user   VARCHAR(100) NOT NULL,
            url             TEXT         NOT NULL,
            title           TEXT,
            status          ENUM('pending','downloaded','failed') DEFAULT 'pending',
            discovered_at   DATETIME     DEFAULT CURRENT_TIMESTAMP,
            downloaded_at   DATETIME     DEFAULT NULL,
            account_id      INT          DEFAULT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS queue (
            id              INT AUTO_INCREMENT PRIMARY KEY,
            video_id        VARCHAR(100) NOT NULL,
            action          ENUM('download') DEFAULT 'download',
            status          ENUM('pending','done','failed') DEFAULT 'pending',
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            processed_at    DATETIME DEFAULT NULL,
            retry_count     INT DEFAULT 0,
            FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS event_logs (
            id          INT AUTO_INCREMENT PRIMARY KEY,
            level       ENUM('INFO','WARNING','ERROR') DEFAULT 'INFO',
            module      VARCHAR(100),
            message     TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    conn.commit()
    cursor.close()
    conn.close()
    print("[db_manager] Tables initialisées avec succès.")


def test_connection() -> bool:
    try:
        conn = get_connection()
        conn.close()
        return True
    except Exception as e:
        print(f"[db_manager] Erreur : {e}")
        return False


if __name__ == "__main__":
    if test_connection():
        print("✅ Connexion MySQL OK")
        init_db()
    else:
        print("❌ Connexion échouée — vérifiez config/settings.json")
