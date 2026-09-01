import hashlib
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .models import BatchDownloadResult, DownloadJob, DownloadJobStatus


class JobWorkspace:
    def __init__(self, temp_root, job_id=None):
        self.job_id = job_id or str(uuid4())
        self.path = Path(temp_root) / "jobs" / self.job_id

    def create(self):
        self.path.mkdir(parents=True, exist_ok=False)
        return self.path

    def cleanup(self):
        if self.path.exists():
            shutil.rmtree(self.path)

    @contextmanager
    def managed(self):
        self.create()
        try:
            yield self
        finally:
            self.cleanup()


def summarize_results(items):
    return BatchDownloadResult(list(items)).summary()


def unique_destination(output_directory, filename, stable_key):
    output = Path(output_directory)
    candidate = output / Path(filename).name
    if not candidate.exists():
        return candidate
    suffix = candidate.suffix
    stem = candidate.stem
    digest = hashlib.sha256(str(stable_key).encode("utf-8", errors="replace")).hexdigest()[:8]
    candidate = output / f"{stem}_{digest}{suffix}"
    counter = 2
    while candidate.exists():
        candidate = output / f"{stem}_{digest}_{counter}{suffix}"
        counter += 1
    return candidate


def commit_media(source_path, destination_path):
    source = Path(source_path)
    destination = Path(destination_path)
    try:
        source.rename(destination)
        return destination
    except OSError as error:
        if getattr(error, "errno", None) != 18 and getattr(error, "winerror", None) != 17:
            raise
    temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
        source.unlink()
        return destination
    finally:
        temporary.unlink(missing_ok=True)
