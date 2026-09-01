import os
import subprocess
import sys

import main
from app.config import AppPaths
from YouTube_Smart_Downloader import safe_username


def snapshot(directory):
    if not directory.exists():
        return []
    return sorted((str(path.relative_to(directory)), path.stat().st_size, path.stat().st_mtime_ns) for path in directory.rglob("*") if path.is_file())


def test_importing_legacy_module_does_not_touch_runtime_data():
    before = {name: snapshot(main.ROOT / name) for name in ("donnees", "telechargements", "logs", "temp")}
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    subprocess.run([sys.executable, "-c", "import YouTube_Smart_Downloader"], cwd=main.ROOT, env=environment, check=True)
    after = {name: snapshot(main.ROOT / name) for name in before}
    assert after == before


def test_cli_migration_and_reset_default_to_dry_run(tmp_path, monkeypatch):
    paths = AppPaths.from_root(tmp_path)
    user = paths.data / "user"
    user.mkdir(parents=True)
    legacy = user / "etat.json"
    legacy.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(main, "PATHS", paths)
    assert main.run_cli(["--migrate-state"]) == 0
    assert not (user / "etat_youtube.json").exists()
    assert main.run_cli(["reset", "--dry-run"]) == 0
    assert legacy.exists()


def test_windows_username_is_bounded_and_avoids_reserved_names():
    assert safe_username("CON") == "_CON"
    assert len(safe_username("x" * 300)) <= 80
