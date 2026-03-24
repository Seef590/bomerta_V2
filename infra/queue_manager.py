#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
infra/queue_manager.py - Gestion de la file d'attente de téléchargement.
Couche d'abstraction au-dessus de la table `queue` MySQL.
"""

from datetime import datetime
from typing import Optional

from infra.db_manager import get_connection
from infra.logger import get_logger

logger = get_logger("queue_manager")


def enqueue_video(video_id: str) -> bool:
    """
    Ajouter une vidéo dans la queue (statut 'pending').
    Ignoré si elle est déjà présente et non-failed.
    Retourne True si ajoutée, False si déjà présente.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Vérifier existence
    cursor.execute("""
        SELECT id FROM queue WHERE video_id = %s AND status IN ('pending','done')
    """, (video_id,))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        return False

    cursor.execute("""
        INSERT INTO queue (video_id, action, status, created_at)
        VALUES (%s, 'download', 'pending', %s)
    """, (video_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    cursor.close()
    conn.close()
    return True


def get_next_pending(limit: int = 1) -> list:
    """Récupérer les prochains éléments 'pending' de la queue."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT q.*, v.url, v.title, v.tiktok_username
        FROM queue q
        JOIN videos v ON v.id = q.video_id
        WHERE q.status = 'pending'
        ORDER BY q.created_at ASC
        LIMIT %s
    """, (limit,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows


def mark_queue_done(queue_id: int):
    """Marquer un élément de la queue comme traité avec succès."""
    _update_queue_status(queue_id, "done")


def mark_queue_failed(queue_id: int, max_retries: int = 3):
    """
    Incrémenter le compteur de retry.
    Si retry_count >= max_retries, marquer 'failed' ; sinon remettre 'pending'.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT retry_count FROM queue WHERE id = %s", (queue_id,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return

    new_count = row["retry_count"] + 1
    if new_count >= max_retries:
        new_status = "failed"
        logger.warning(f"Queue id={queue_id} : {max_retries} échecs → failed")
    else:
        new_status = "pending"
        logger.info(f"Queue id={queue_id} : retry {new_count}/{max_retries}")

    cursor.execute("""
        UPDATE queue SET status = %s, retry_count = %s, processed_at = %s
        WHERE id = %s
    """, (new_status, new_count, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), queue_id))
    conn.commit()
    cursor.close()
    conn.close()


def count_pending() -> int:
    """Nombre d'éléments en attente dans la queue."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM queue WHERE status = 'pending'")
    count = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return count


def get_queue_stats() -> dict:
    """Retourner les statistiques de la queue."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT status, COUNT(*) as cnt FROM queue GROUP BY status
    """)
    stats = {row[0]: row[1] for row in cursor.fetchall()}
    cursor.close()
    conn.close()
    return stats


def _update_queue_status(queue_id: int, status: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE queue SET status = %s, processed_at = %s WHERE id = %s
    """, (status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), queue_id))
    conn.commit()
    cursor.close()
    conn.close()
