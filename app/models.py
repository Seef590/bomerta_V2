from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional
from uuid import uuid4


class Platform(str, Enum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"


class URLKind(str, Enum):
    VIDEO = "video"
    SHORT = "short"
    LIVE = "live"
    EMBED = "embed"
    PLAYLIST = "playlist"
    CHANNEL = "channel"
    PROFILE = "profile"
    POST = "post"
    REEL = "reel"
    STORY = "story"
    REDIRECT = "redirect"


class AuthenticationMode(str, Enum):
    PUBLIC = "public"
    AUTHENTICATED = "authenticated"
    AUTH_REQUIRED = "auth_required"
    AUTH_FAILED = "auth_failed"
    PLATFORM_BLOCKED = "platform_blocked"
    RATE_LIMITED = "rate_limited"


class DownloadStatus(str, Enum):
    SUCCESS = "success"
    SKIPPED = "skipped"
    AUTH_REQUIRED = "auth_required"
    FAILED_RETRYABLE = "failed_retryable"
    FAILED_FINAL = "failed_final"
    INTERRUPTED = "interrupted"


class DownloadJobStatus(str, Enum):
    CREATED = "created"
    VALIDATED = "validated"
    SCANNING = "scanning"
    READY = "ready"
    DOWNLOADING = "downloading"
    VALIDATING = "validating"
    COMMITTING = "committing"
    COMPLETED = "completed"
    FAILED_RETRYABLE = "failed_retryable"
    FAILED_FINAL = "failed_final"
    INTERRUPTED = "interrupted"


class FormatPolicy(str, Enum):
    BEST_QUALITY = "best_quality"
    MP4_COMPATIBLE = "mp4_compatible"
    AUDIO_ONLY = "audio_only"


@dataclass(frozen=True)
class BrowserAuthConfig:
    browser: str
    profile: str


@dataclass(frozen=True)
class ParsedURL:
    original: str
    canonical: str
    platform: Platform
    kind: URLKind
    identifier: Optional[str] = None


@dataclass(frozen=True)
class MediaValidationResult:
    valid: bool
    path: Path
    reason: str = ""
    size: int = 0


@dataclass
class DownloadItemResult:
    url: str
    platform: Platform
    status: DownloadStatus
    output_path: Optional[Path] = None
    error_code: Optional[str] = None
    message: str = ""
    retry_count: int = 0


@dataclass
class BatchDownloadResult:
    items: list[DownloadItemResult] = field(default_factory=list)

    def summary(self):
        return {
            "requested": len(self.items),
            "successful": sum(item.status == DownloadStatus.SUCCESS for item in self.items),
            "skipped": sum(item.status == DownloadStatus.SKIPPED for item in self.items),
            "failed": sum(item.status in {DownloadStatus.FAILED_RETRYABLE, DownloadStatus.FAILED_FINAL} for item in self.items),
            "authentication_required": sum(item.status == DownloadStatus.AUTH_REQUIRED for item in self.items),
        }


@dataclass
class DownloadJob:
    user: str
    platform: Platform
    source: str
    authentication_mode: AuthenticationMode
    temp_directory: Path
    job_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status: DownloadJobStatus = DownloadJobStatus.CREATED
