from urllib.parse import parse_qs, urlparse, urlunparse

from .exceptions import InvalidURL, UnsupportedPlatform
from .models import ParsedURL, Platform, URLKind


ALLOWED_SCHEMES = {"http", "https"}


def _is_domain(hostname, domain):
    return hostname == domain or hostname.endswith(f".{domain}")


def _clean_url(parsed):
    return urlunparse(("https", parsed.netloc.lower(), parsed.path or "/", "", parsed.query, ""))


def parse_platform_url(value):
    raw = str(value or "").strip()
    if not raw:
        raise InvalidURL("URL vide.")
    if "://" not in raw:
        raise InvalidURL("Le schema http:// ou https:// est obligatoire.")
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise InvalidURL(f"Schema URL interdit: {parsed.scheme or 'absent'}")
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise InvalidURL("Nom d'hote absent.")
    if _is_domain(hostname, "youtube.com") or _is_domain(hostname, "youtube-nocookie.com") or _is_domain(hostname, "youtu.be"):
        return _parse_youtube(raw, parsed, hostname)
    if _is_domain(hostname, "instagram.com"):
        return _parse_instagram(raw, parsed)
    if _is_domain(hostname, "tiktok.com"):
        return _parse_tiktok(raw, parsed, hostname)
    raise UnsupportedPlatform(f"Plateforme non supportee: {hostname}")


def _parse_youtube(raw, parsed, hostname):
    parts = [part for part in parsed.path.split("/") if part]
    if _is_domain(hostname, "youtu.be"):
        if not parts:
            raise InvalidURL("Identifiant YouTube absent.")
        identifier = parts[0]
        canonical = f"https://www.youtube.com/watch?v={identifier}"
        return ParsedURL(raw, canonical, Platform.YOUTUBE, URLKind.VIDEO, identifier)

    first = parts[0].lower() if parts else ""
    if first == "watch":
        identifier = parse_qs(parsed.query).get("v", [None])[0]
        if not identifier:
            raise InvalidURL("Parametre video YouTube absent.")
        return ParsedURL(raw, _clean_url(parsed), Platform.YOUTUBE, URLKind.VIDEO, identifier)
    if first in {"shorts", "live", "embed"}:
        if len(parts) < 2:
            raise InvalidURL("Identifiant YouTube absent.")
        kind = {"shorts": URLKind.SHORT, "live": URLKind.LIVE, "embed": URLKind.EMBED}[first]
        return ParsedURL(raw, _clean_url(parsed), Platform.YOUTUBE, kind, parts[1])
    if first == "playlist":
        identifier = parse_qs(parsed.query).get("list", [None])[0]
        if not identifier:
            raise InvalidURL("Identifiant de playlist absent.")
        return ParsedURL(raw, _clean_url(parsed), Platform.YOUTUBE, URLKind.PLAYLIST, identifier)
    if first.startswith("@") or first in {"channel", "c", "user"}:
        return ParsedURL(raw, _clean_url(parsed).rstrip("/"), Platform.YOUTUBE, URLKind.CHANNEL, parts[-1])
    raise InvalidURL("Type d'URL YouTube non reconnu.")


def _parse_instagram(raw, parsed):
    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        raise InvalidURL("Profil ou contenu Instagram absent.")
    first = parts[0].lower()
    if first in {"reel", "reels"} and len(parts) >= 2:
        return ParsedURL(raw, _clean_url(parsed), Platform.INSTAGRAM, URLKind.REEL, parts[1])
    if first in {"p", "tv"} and len(parts) >= 2:
        return ParsedURL(raw, _clean_url(parsed), Platform.INSTAGRAM, URLKind.POST, parts[1])
    if first == "stories" and len(parts) >= 2:
        return ParsedURL(raw, _clean_url(parsed), Platform.INSTAGRAM, URLKind.STORY, parts[-1])
    if len(parts) == 1:
        return ParsedURL(raw, _clean_url(parsed).rstrip("/"), Platform.INSTAGRAM, URLKind.PROFILE, parts[0])
    raise InvalidURL("Type d'URL Instagram non reconnu.")


def _parse_tiktok(raw, parsed, hostname):
    parts = [part for part in parsed.path.split("/") if part]
    if hostname in {"vm.tiktok.com", "vt.tiktok.com"}:
        return ParsedURL(raw, _clean_url(parsed), Platform.TIKTOK, URLKind.REDIRECT, parts[0] if parts else None)
    if len(parts) >= 3 and parts[0].startswith("@") and parts[1].lower() == "video":
        return ParsedURL(raw, _clean_url(parsed), Platform.TIKTOK, URLKind.VIDEO, parts[2])
    if len(parts) == 1 and parts[0].startswith("@"):
        return ParsedURL(raw, _clean_url(parsed).rstrip("/"), Platform.TIKTOK, URLKind.PROFILE, parts[0][1:])
    raise InvalidURL("Type d'URL TikTok non reconnu.")


def youtube_scan_targets(parsed_url, content_choice="both"):
    if parsed_url.platform != Platform.YOUTUBE:
        return [("standard", parsed_url.canonical)]
    if parsed_url.kind != URLKind.CHANNEL:
        content_type = "shorts" if parsed_url.kind == URLKind.SHORT else "videos"
        return [(content_type, parsed_url.canonical)]
    targets = []
    if content_choice in {"videos", "both"}:
        targets.append(("videos", f"{parsed_url.canonical}/videos"))
    if content_choice in {"shorts", "both"}:
        targets.append(("shorts", f"{parsed_url.canonical}/shorts"))
    return targets
