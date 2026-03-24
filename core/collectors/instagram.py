#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/collectors/instagram.py - Collecteur Instagram (Reels + vidéos)
Nécessite des cookies Instagram valides pour accéder au feed.
"""

from .base import BaseCollector


class InstagramCollector(BaseCollector):

    def __init__(self):
        super().__init__("instagram")

    def build_url(self, platform_user: str) -> str:
        return f"https://www.instagram.com/{platform_user}/"

    def extra_yt_dlp_args(self) -> list:
        # Instagram nécessite un user-agent mobile pour certains feeds
        return [
            "--user-agent",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram",
        ]

    def filter_entry(self, entry: dict) -> bool:
        """
        Garder uniquement les vidéos (Reels, vidéos de post).
        Exclure les photos (duration = 0 ou None).
        """
        duration = entry.get("duration")
        if duration in (None, 0, 0.0, "0", "0.0"):
            return False
        url = str(entry.get("url", "")).lower()
        # Exclure les stories (non supportées via flat-playlist)
        if "/stories/" in url:
            return False
        return True

    def _fallback_urls(self, platform_user: str) -> list:
        return [
            f"https://www.instagram.com/{platform_user}/",
            f"https://www.instagram.com/{platform_user}/reels/",
        ]
