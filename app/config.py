import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .exceptions import ConfigurationError
from .models import FormatPolicy


@dataclass(frozen=True)
class AppPaths:
    root: Path
    data: Path
    downloads: Path
    logs: Path
    temp: Path

    @classmethod
    def from_root(cls, root):
        resolved = Path(root).resolve()
        configured_downloads = os.environ.get("SMART_DOWNLOADER_DOWNLOAD_DIR")
        downloads = Path(configured_downloads).expanduser().resolve() if configured_downloads else resolved / "telechargements"
        return cls(
            root=resolved,
            data=resolved / "donnees",
            downloads=downloads,
            logs=resolved / "logs",
            temp=resolved / "temp",
        )


@dataclass(frozen=True)
class AppConfig:
    download_delay: int = 3
    format_policy: FormatPolicy = FormatPolicy.MP4_COMPATIBLE
    download_timeout: int = 1800
    scan_timeout: int = 300
    max_retries: int = 3

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict):
            raise ConfigurationError("La configuration doit etre un objet JSON.")
        try:
            delay = int(raw.get("download_delay", raw.get("delai_entre_telechargements", 3)))
            download_timeout = int(raw.get("download_timeout", 1800))
            scan_timeout = int(raw.get("scan_timeout", 300))
            retries = int(raw.get("max_retries", 3))
            policy = FormatPolicy(raw.get("format_policy", FormatPolicy.MP4_COMPATIBLE.value))
        except (TypeError, ValueError) as error:
            raise ConfigurationError(f"Configuration invalide: {error}") from error
        if not 0 <= delay <= 300:
            raise ConfigurationError("download_delay doit etre compris entre 0 et 300.")
        if download_timeout < 30 or scan_timeout < 10:
            raise ConfigurationError("Les delais d'expiration sont trop courts.")
        if not 1 <= retries <= 5:
            raise ConfigurationError("max_retries doit etre compris entre 1 et 5.")
        return cls(delay, policy, download_timeout, scan_timeout, retries)

    def to_mapping(self):
        values = asdict(self)
        values["format_policy"] = self.format_policy.value
        return values


def load_config(path):
    config_path = Path(path)
    if not config_path.exists():
        return AppConfig()
    try:
        with config_path.open("r", encoding="utf-8-sig") as handle:
            return AppConfig.from_mapping(json.load(handle))
    except json.JSONDecodeError as error:
        raise ConfigurationError(f"JSON de configuration invalide ({config_path.name}): {error}") from error
