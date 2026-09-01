import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.config import AppPaths
from app.exceptions import PermissionDenied, StateCorruption
from app.storage import JsonRepository, apply_migration, migration_plan, reconcile_state, reset_plan


def test_atomic_json_write_and_backup(tmp_path):
    path = tmp_path / "state.json"
    repository = JsonRepository(path)
    repository.write({"version": 1})
    repository.write({"version": 2})
    assert repository.read(required=True) == {"version": 2}
    assert json.loads(path.with_suffix(".json.bak").read_text(encoding="utf-8")) == {"version": 1}
    assert not list(tmp_path.glob("*.tmp"))


def test_concurrent_writes_never_corrupt_json(tmp_path):
    path = tmp_path / "state.json"
    repository = JsonRepository(path)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda number: repository.write({"number": number}), range(20)))
    assert isinstance(repository.read(required=True)["number"], int)


def test_corrupt_json_is_not_silently_replaced(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(StateCorruption):
        JsonRepository(path).read(default={})
    assert path.read_text(encoding="utf-8") == "{broken"


def test_permission_denied_is_typed(tmp_path, monkeypatch):
    repository = JsonRepository(tmp_path / "state.json")
    monkeypatch.setattr(type(repository.path), "open", lambda *args, **kwargs: (_ for _ in ()).throw(PermissionError("denied")))
    with pytest.raises(PermissionDenied):
        repository.write({"ok": True})


def test_migration_is_dry_run_by_default(tmp_path):
    user = tmp_path / "data" / "user"
    user.mkdir(parents=True)
    (user / "etat.json").write_text("{}", encoding="utf-8")
    actions = migration_plan(tmp_path / "data")
    assert [action["action"] for action in actions] == ["copy", "upgrade_schema"]
    assert not (user / "etat_youtube.json").exists()


def test_migration_applies_with_backup(tmp_path):
    user = tmp_path / "data" / "user"
    user.mkdir(parents=True)
    legacy = user / "etat.json"
    legacy.write_text('{"urls_telechargees": []}', encoding="utf-8")
    applied = apply_migration(tmp_path / "data")
    migrated = json.loads((user / "etat_youtube.json").read_text(encoding="utf-8"))
    assert migrated["schema_version"] == 2
    assert all((tmp_path / "data" / "backups") in path.parents for path in [Path(item["backup"]) for item in applied])


def test_reconciliation_reports_without_modifying(tmp_path):
    data = tmp_path / "data"
    downloads = tmp_path / "downloads"
    user = data / "user"
    user.mkdir(parents=True)
    downloads.mkdir()
    ledger = user / "telecharges.json"
    ledger.write_text(json.dumps({"abc": {"fichier": str(downloads / "missing.mp4")}}), encoding="utf-8")
    journal = user / "pending_transaction.json"
    journal.write_text("{}", encoding="utf-8")
    orphan = downloads / "orphan.mp4"
    orphan.write_bytes(b"media")
    before = ledger.read_bytes(), journal.read_bytes()
    findings = reconcile_state(data, downloads)
    assert {item["kind"] for item in findings} >= {"missing_media", "pending_transaction", "orphan_media"}
    assert before == (ledger.read_bytes(), journal.read_bytes())


def test_reset_plan_preserves_downloads(tmp_path):
    paths = AppPaths.from_root(tmp_path)
    paths.data.mkdir()
    paths.logs.mkdir()
    paths.temp.mkdir()
    paths.downloads.mkdir()
    media = paths.downloads / "keep.mp4"
    media.write_bytes(b"media")
    (paths.logs / "app.log").write_text("log", encoding="utf-8")
    plan = reset_plan(paths)
    assert str(media) not in plan
    assert media.read_bytes() == b"media"
