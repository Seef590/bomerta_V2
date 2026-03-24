#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/collectors/facebook.py - Collecteur Facebook (vidéos publiques)
Nécessite des cookies Facebook valides.
"""

from .base import BaseCollector


class FacebookCollector(BaseCollector):

    def __init__(self):
        super().__init__("facebook")

    def build_url(self, platform_user: str) -> str:
        return f"https://www.facebook.com/{platform_user}/videos"

    def extra_yt_dlp_args(self) -> list:
        return [
            "--user-agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36",
        ]

    def filter_entry(self, entry: dict) -> bool:
        """
        Garder uniquement les vraies vidéos.
        Exclure les photos et posts sans durée.
        """
        duration = entry.get("duration")
        if duration in (None, 0, 0.0, "0", "0.0"):
            return False
        url = str(entry.get("url", "")).lower()
        # Exclure les photos et albums
        if "/photos/" in url or "/photo/" in url:
            return False
        return True

    def _fallback_urls(self, platform_user: str) -> list:
        return [
            f"https://www.facebook.com/{platform_user}/videos",
            f"https://www.facebook.com/{platform_user}",
            f"https://www.facebook.com/watch?id={platform_user}",
        ]
