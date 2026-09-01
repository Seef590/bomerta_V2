import pytest

from app.exceptions import NetworkError
from app.models import AuthenticationMode, DownloadJob, DownloadJobStatus, Platform
from app.service import DownloadService


def make_job(tmp_path):
    return DownloadJob("user", Platform.YOUTUBE, "https://youtu.be/abc", AuthenticationMode.PUBLIC, tmp_path)


def test_download_service_completes_lifecycle_and_cleanup(tmp_path):
    job = make_job(tmp_path)
    result = DownloadService(tmp_path).execute(
        job,
        lambda source: source,
        lambda current: [current.source],
        lambda current, items: items,
        lambda current, outputs: outputs,
        lambda current, outputs: {"count": len(outputs)},
    )
    assert result == {"count": 1}
    assert job.status == DownloadJobStatus.COMPLETED
    assert not job.temp_directory.exists()


def test_download_service_marks_retryable_failure(tmp_path):
    job = make_job(tmp_path)

    def fail(_job, _items):
        raise NetworkError("offline")

    with pytest.raises(NetworkError):
        DownloadService(tmp_path).execute(job, lambda source: source, lambda current: [], fail, lambda current, outputs: outputs, lambda current, outputs: outputs)
    assert job.status == DownloadJobStatus.FAILED_RETRYABLE
    assert not job.temp_directory.exists()
