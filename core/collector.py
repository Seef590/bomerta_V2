#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/collector.py - Dispatcher multi-plateformes.
Point d'entrée unique : collect_feed(platform, platform_user)
"""

from core.collectors import TikTokCollector, InstagramCollector, FacebookCollector


_COLLECTORS = {
    "tiktok":    TikTokCollector,
    "instagram": InstagramCollector,
    "facebook":  FacebookCollector,
}


def collect_feed(platform: str, platform_user: str):
    """
    Collecter le feed d'un utilisateur sur une plateforme donnée.
    platform : 'tiktok' | 'instagram' | 'facebook'
    platform_user : nom d'utilisateur sur la plateforme (sans @)
    """
    platform      = platform.lower()
    platform_user = platform_user.lstrip("@")

    if platform not in _COLLECTORS:
        raise ValueError(f"Plateforme inconnue : {platform}. "
                         f"Valeurs acceptées : {list(_COLLECTORS.keys())}")

    collector = _COLLECTORS[platform]()
    collector.collect_feed(platform_user)
