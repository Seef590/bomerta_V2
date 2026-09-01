import pytest

from app.config import AppConfig, AppPaths, load_config
from app.exceptions import ConfigurationError
from app.healthcheck import run_health_check
from app.models import FormatPolicy


def test_malformed_configuration_is_rejected(tmp_path):
    config = tmp_path / "application_config.json"
    config.write_text("{bad", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(config)


def test_format_policy_is_explicit_and_validated():
    config = AppConfig.from_mapping({"format_policy": "best_quality", "max_retries": 3})
    assert config.format_policy == FormatPolicy.BEST_QUALITY
    with pytest.raises(ConfigurationError):
        AppConfig.from_mapping({"format_policy": "unknown"})


def test_health_check_does_not_create_runtime_directories(tmp_path):
    paths = AppPaths.from_root(tmp_path)
    before = set(tmp_path.rglob("*"))
    results = run_health_check(paths)
    after = set(tmp_path.rglob("*"))
    assert after == before
    assert any(item.name == "yt-dlp" for item in results)
