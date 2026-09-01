import pytest

from app.exceptions import AuthenticationFailed, AuthenticationRequired, GeoRestricted, NetworkError, RateLimited, VideoUnavailable, classify_downloader_error
from app.retry import RetryPolicy, run_with_retry


def test_error_classification_distinguishes_failures():
    assert isinstance(classify_downloader_error("HTTP Error 429"), RateLimited)
    assert isinstance(classify_downloader_error("Private video, login required"), AuthenticationRequired)
    assert isinstance(classify_downloader_error("Video unavailable"), VideoUnavailable)
    assert isinstance(classify_downloader_error("Connection reset"), NetworkError)
    assert isinstance(classify_downloader_error("HTTP Error 401"), AuthenticationRequired)
    assert isinstance(classify_downloader_error("Could not copy Chrome cookie database"), AuthenticationFailed)
    assert isinstance(classify_downloader_error("not available in your country"), GeoRestricted)
    assert isinstance(classify_downloader_error("HTTP Error 503"), NetworkError)
    assert isinstance(classify_downloader_error("SSL error"), NetworkError)


def test_retry_is_bounded_for_retryable_errors():
    attempts = []
    delays = []

    def operation(attempt):
        attempts.append(attempt)
        if attempt < 3:
            raise NetworkError("temporary")
        return "ok"

    result = run_with_retry(
        operation,
        RetryPolicy(max_attempts=3, base_delay=1, jitter=0),
        sleeper=delays.append,
    )
    assert result == "ok"
    assert attempts == [1, 2, 3]
    assert delays == [1, 2]


def test_non_retryable_error_stops_immediately():
    attempts = []

    def operation(attempt):
        attempts.append(attempt)
        raise VideoUnavailable("gone")

    with pytest.raises(VideoUnavailable):
        run_with_retry(operation, RetryPolicy(max_attempts=3), sleeper=lambda _: None)
    assert attempts == [1]
