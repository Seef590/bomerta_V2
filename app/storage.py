import json
import os
import shutil
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .exceptions import DiskFull, PermissionDenied, StateCorruption


_LOCKS = {}
_LOCKS_GUARD = threading.Lock()
CURRENT_SCHEMA_VERSION = 2
MEDIA_SUFFIXES = {".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3", ".opus", ".aac", ".ogg"}


def _path_lock(path):
    key = str(Path(path).resolve()).casefold()
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


class JsonRepository:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = _path_lock(self.path)

    def read(self, default=None, required=False):
        with self.lock:
            if not self.path.exists():
                if required:
                    raise StateCorruption(f"Fichier d'etat absent: {self.path}")
                return default
            try:
                with self.path.open("r", encoding="utf-8-sig") as handle:
                    return json.load(handle)
            except json.JSONDecodeError as error:
                raise StateCorruption(f"JSON corrompu: {self.path} ({error})") from error
            except PermissionError as error:
                raise PermissionDenied(f"Lecture refusee: {self.path}") from error

    def write(self, value, backup=True):
        with self.lock:
            temporary = self.path.with_name(f".{self.path.name}.{uuid4().hex}.tmp")
            backup_path = self.path.with_suffix(self.path.suffix + ".bak")
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with temporary.open("x", encoding="utf-8", newline="\n") as handle:
                    json.dump(value, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                if backup and self.path.exists():
                    shutil.copy2(self.path, backup_path)
                os.replace(temporary, self.path)
            except PermissionError as error:
                raise PermissionDenied(f"Ecriture refusee: {self.path}") from error
            except OSError as error:
                if getattr(error, "winerror", None) == 112 or getattr(error, "errno", None) == 28:
                    raise DiskFull(f"Espace disque insuffisant: {self.path}") from error
                raise
            finally:
                temporary.unlink(missing_ok=True)


@contextmanager
def user_transaction(user_directory):
    lock = _path_lock(Path(user_directory) / ".transaction")
    with lock:
        yield


def iter_state_files(data_root):
    root = Path(data_root)
    if not root.exists():
        return []
    return [
        path
        for path in root.rglob("*.json")
        if "archive" not in path.parts and not path.name.endswith(".bak")
    ]


def reconcile_state(data_root, downloads_root):
    findings = []
    referenced_media = set()
    for path in iter_state_files(data_root):
        try:
            value = JsonRepository(path).read(required=True)
            if path.name.startswith("etat") and isinstance(value, dict):
                version = value.get("schema_version", 1)
                if version != CURRENT_SCHEMA_VERSION:
                    findings.append({"severity": "WARNING", "kind": "old_schema", "path": str(path), "message": f"Schema {version}; cible {CURRENT_SCHEMA_VERSION}."})
            if path.name == "telecharges.json" and isinstance(value, dict):
                for key, record in value.items():
                    if not isinstance(record, dict):
                        findings.append({"severity": "ERROR", "kind": "invalid_ledger_record", "path": str(path), "message": f"Entree invalide: {key}"})
                        continue
                    media = record.get("fichier")
                    if media:
                        media_path = Path(media)
                        referenced_media.add(str(media_path.resolve()).casefold())
                        if not media_path.exists():
                            findings.append({"severity": "WARNING", "kind": "missing_media", "path": str(path), "message": f"Media reference absent pour {key}."})
        except StateCorruption as error:
            findings.append({"severity": "ERROR", "kind": "corrupt_json", "path": str(path), "message": str(error)})
    if Path(data_root).exists():
        for journal in Path(data_root).rglob("pending_transaction.json"):
            findings.append({"severity": "WARNING", "kind": "pending_transaction", "path": str(journal), "message": "Transaction interrompue a examiner; aucune correction automatique."})
    download_root = Path(downloads_root)
    if download_root.exists():
        for path in (path for path in download_root.rglob("*") if path.is_file()):
            if path.suffix.lower() in {".part", ".ytdl", ".tmp"}:
                findings.append({"severity": "WARNING", "kind": "partial_download", "path": str(path), "message": "Fichier partiel conserve; aucune suppression automatique."})
            elif path.suffix.lower() in MEDIA_SUFFIXES and str(path.resolve()).casefold() not in referenced_media:
                findings.append({"severity": "WARNING", "kind": "orphan_media", "path": str(path), "message": "Media sans entree de registre; aucune suppression automatique."})
    return findings


def migration_plan(data_root):
    root = Path(data_root)
    actions = []
    if not root.exists():
        return actions
    excluded = {"archive", "backups", "youtube", "instagram", "tiktok"}
    for user_directory in sorted(path for path in root.iterdir() if path.is_dir() and path.name.casefold() not in excluded):
        legacy = user_directory / "etat.json"
        target = user_directory / "etat_youtube.json"
        if legacy.exists() and not target.exists():
            actions.append({"action": "copy", "source": str(legacy), "target": str(target)})
        for state_path in sorted(user_directory.glob("etat*.json")):
            try:
                value = JsonRepository(state_path).read(required=True)
            except StateCorruption:
                continue
            if isinstance(value, dict):
                try:
                    version = int(value.get("schema_version", 1))
                except (TypeError, ValueError) as error:
                    raise StateCorruption(f"Version de schema invalide: {state_path}") from error
                if version < CURRENT_SCHEMA_VERSION:
                    upgrade_target = target if state_path == legacy and not target.exists() else state_path
                    actions.append({"action": "upgrade_schema", "source": str(state_path), "target": str(upgrade_target), "from": version, "to": CURRENT_SCHEMA_VERSION})
    return actions


def migrate_v1_to_v2(value):
    migrated = dict(value)
    migrated.setdefault("urls_telechargees", [])
    migrated.setdefault("source_urls", [])
    migrated.setdefault("smartmix_positions", {})
    migrated["schema_version"] = CURRENT_SCHEMA_VERSION
    return migrated


def apply_migration(data_root):
    actions = migration_plan(data_root)
    applied = []
    backup_root = Path(data_root) / "backups" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    for action in actions:
        source = Path(action["source"])
        target = Path(action["target"])
        relative = source.relative_to(data_root)
        backup = backup_root / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, backup)
        if action["action"] == "copy":
            shutil.copy2(source, target)
        elif action["action"] == "upgrade_schema":
            current = JsonRepository(source).read(required=True)
            JsonRepository(target).write(migrate_v1_to_v2(current), backup=False)
        applied.append({**action, "backup": str(backup)})
    return applied


def reset_plan(paths):
    candidates = []
    for directory in (paths.logs, paths.temp):
        if directory.exists():
            candidates.extend(path for path in directory.rglob("*") if path.is_file())
    return sorted(str(path) for path in candidates)


def archive_runtime_state(paths):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    archive_root = paths.data / "archive" / f"reset-{stamp}"
    moved = []
    for directory in (paths.logs, paths.temp):
        if not directory.exists():
            continue
        destination = archive_root / directory.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(directory), str(destination))
        moved.append({"source": str(directory), "archive": str(destination)})
    return moved
