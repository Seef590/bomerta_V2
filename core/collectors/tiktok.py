#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/collectors/tiktok.py - Collecteur TikTok
Reprend la logique de l'ancien core/collector.py.
"""

from typing import Optional
from .base import BaseCollector


def _is_slideshow(entry: dict) -> bool:
    url = str(entry.get("url", "")).lower()
    if "/photo/" in url or "slideshow" in url:
        return True
    if entry.get("image_post_info") is not None:
        return True
    if entry.get("playlist_count") and int(entry.get("playlist_count", 0)) > 1:
        return True
    duration = entry.get("duration")
    if duration in (None, 0, 0.0, "0", "0.0"):
        return True
    title = str(entry.get("title") or entry.get("description") or "").lower()
    if any(w in title for w in ["photo", "slideshow", "album", "carousel"]):
        return True
    return False


class TikTokCollector(BaseCollector):

    def __init__(self):
        super().__init__("tiktok")

    def build_url(self, platform_user: str) -> str:
        return f"https://www.tiktok.com/@{platform_user}"

    def filter_entry(self, entry: dict) -> bool:
        return not _is_slideshow(entry)

    def _fallback_urls(self, platform_user: str) -> list:
        return [
            f"https://www.tiktok.com/@{platform_user}",
            f"https://vm.tiktok.com/@{platform_user}",
        ]
