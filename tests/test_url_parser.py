import pytest

from app.exceptions import InvalidURL, UnsupportedPlatform
from app.models import Platform, URLKind
from app.url_parser import parse_platform_url, youtube_scan_targets


@pytest.mark.parametrize(
    ("url", "platform", "kind"),
    [
        ("https://www.youtube.com/watch?v=abc123", Platform.YOUTUBE, URLKind.VIDEO),
        ("https://youtu.be/abc123", Platform.YOUTUBE, URLKind.VIDEO),
        ("https://www.youtube.com/shorts/abc123", Platform.YOUTUBE, URLKind.SHORT),
        ("https://www.youtube.com/live/abc123", Platform.YOUTUBE, URLKind.LIVE),
        ("https://www.youtube.com/playlist?list=PL123", Platform.YOUTUBE, URLKind.PLAYLIST),
        ("https://www.youtube.com/@creator", Platform.YOUTUBE, URLKind.CHANNEL),
        ("https://www.instagram.com/reel/ABC123/", Platform.INSTAGRAM, URLKind.REEL),
        ("https://www.instagram.com/p/ABC123/", Platform.INSTAGRAM, URLKind.POST),
        ("https://www.instagram.com/creator/", Platform.INSTAGRAM, URLKind.PROFILE),
        ("https://www.tiktok.com/@creator/video/123456789", Platform.TIKTOK, URLKind.VIDEO),
        ("https://vm.tiktok.com/ABC123/", Platform.TIKTOK, URLKind.REDIRECT),
    ],
)
def test_supported_url_types(url, platform, kind):
    parsed = parse_platform_url(url)
    assert parsed.platform == platform
    assert parsed.kind == kind


@pytest.mark.parametrize("url", ["youtube.com/watch?v=abc", "ftp://youtube.com/watch?v=abc", "https://youtube.com.evil.test/watch?v=abc", "https://youtube.com/watch"])
def test_rejects_invalid_or_spoofed_urls(url):
    with pytest.raises((InvalidURL, UnsupportedPlatform)):
        parse_platform_url(url)


def test_channel_scan_targets_are_explicit():
    parsed = parse_platform_url("https://www.youtube.com/@creator")
    assert youtube_scan_targets(parsed, "both") == [
        ("videos", "https://www.youtube.com/@creator/videos"),
        ("shorts", "https://www.youtube.com/@creator/shorts"),
    ]

