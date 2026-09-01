import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


URL_PATTERN = re.compile(r"https?://[^\s<>'\"]+", re.IGNORECASE)
AUTH_PATTERN = re.compile(r"(?i)(authorization\s*[:=]\s*)([^\s,;]+)")
TOKEN_PATTERN = re.compile(r"(?i)(token|signature|sig|auth|session|cookie)(\s*[:=]\s*)([^\s&;,]+)")
COOKIE_PATH_PATTERN = re.compile(r"(?i)(?:[A-Z]:\\|/)[^\s\"']*cookies[^\s\"']*")


def get_logger(name="smart_downloader"):
    return logging.getLogger(name)


def _redact_url(match):
    value = match.group(0).rstrip(".,);]")
    suffix = match.group(0)[len(value):]
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or "unknown"
        if parsed.query:
            sanitized = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "<redacted>", ""))
        else:
            sanitized = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
        if any(marker in host.lower() for marker in ("cdn", "fbcdn", "googlevideo")):
            sanitized = f"<{parsed.scheme}://{host}/signed-media-redacted>"
        return sanitized + suffix
    except ValueError:
        return "<url-redacted>" + suffix


def redact_text(value):
    text = str(value or "")
    text = AUTH_PATTERN.sub(r"\1<redacted>", text)
    text = TOKEN_PATTERN.sub(r"\1\2<redacted>", text)
    text = COOKIE_PATH_PATTERN.sub("<cookie-file-redacted>", text)
    return URL_PATTERN.sub(_redact_url, text)


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact_text(super().format(record))


def configure_logging(log_dir, level="INFO", max_bytes=1_000_000, backup_count=5):
    path = Path(log_dir)
    path.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("smart_downloader")
    logger.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    logger.handlers.clear()
    formatter = RedactingFormatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(
        path / "application.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger
