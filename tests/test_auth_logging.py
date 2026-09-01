import logging

import pytest

from app.auth import authentication_options, validate_browser_auth
from app.exceptions import ConfigurationError
from app.logging_utils import RedactingFormatter, redact_text
from app.models import AuthenticationMode, BrowserAuthConfig


def test_browser_profile_must_be_explicit():
    with pytest.raises(ConfigurationError):
        validate_browser_auth(BrowserAuthConfig("chrome", ""))
    with pytest.raises(ConfigurationError):
        validate_browser_auth(BrowserAuthConfig("chrome", "C:\\profile"))
    assert authentication_options(
        AuthenticationMode.AUTHENTICATED,
        BrowserAuthConfig("Chrome", "Profile 1"),
    ) == ["--cookies-from-browser", "chrome:Profile 1"]


def test_public_mode_has_no_auth_arguments():
    assert authentication_options(AuthenticationMode.PUBLIC) == []


def test_log_redaction_removes_sensitive_material():
    raw = "Authorization: Bearer-secret token=abc https://cdn.example/video?id=4&sig=secret C:\\private\\cookies.txt"
    sanitized = redact_text(raw)
    assert "Bearer-secret" not in sanitized
    assert "sig=secret" not in sanitized
    assert "cookies.txt" not in sanitized
    assert "<redacted>" in sanitized or "redacted" in sanitized


def test_formatter_redacts_exception_message():
    record = logging.LogRecord("test", logging.ERROR, __file__, 1, "cookie=secret", (), None)
    assert "secret" not in RedactingFormatter("%(message)s").format(record)
