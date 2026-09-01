import sys

import pytest

import app.dependencies as dependencies
from app.dependencies import resolve_binary, resolve_yt_dlp
from app.exceptions import AuthenticationRequired, DependencyMissing
from app.process_runner import ProcessResult
from app.ytdlp_client import YtDlpClient


class FakeRunner:
    def __init__(self, result):
        self.result = result
        self.commands = []

    def run(self, command, timeout=300, cwd=None):
        self.commands.append(command)
        return self.result


def test_python_package_is_preferred_for_ytdlp(tmp_path):
    spec = resolve_yt_dlp(tmp_path)
    assert spec.command == (sys.executable, "-m", "yt_dlp")
    assert spec.source == "python-package"


def test_ytdlp_client_returns_typed_auth_error(tmp_path):
    runner = FakeRunner(ProcessResult(1, "", "Private video, login required", 0.1))
    client = YtDlpClient(tmp_path, runner=runner)
    with pytest.raises(AuthenticationRequired):
        client.run(["--simulate", "https://www.youtube.com/watch?v=abc"])
    assert runner.commands[0][:3] == [sys.executable, "-m", "yt_dlp"]


def test_missing_ytdlp_is_actionable(tmp_path, monkeypatch):
    monkeypatch.setattr(dependencies.importlib.util, "find_spec", lambda _name: None)
    monkeypatch.setattr(dependencies, "_local_executable", lambda _root, _name: None)
    monkeypatch.setattr(dependencies.shutil, "which", lambda _name: None)
    with pytest.raises(DependencyMissing, match="INSTALLER_DEPENDANCES"):
        resolve_yt_dlp(tmp_path)


def test_missing_ffmpeg_can_be_warning_or_error(tmp_path, monkeypatch):
    monkeypatch.setattr(dependencies, "_local_executable", lambda _root, _name: None)
    monkeypatch.setattr(dependencies.shutil, "which", lambda _name: None)
    assert resolve_binary(tmp_path, "ffmpeg", required=False) is None
    with pytest.raises(DependencyMissing):
        resolve_binary(tmp_path, "ffmpeg", required=True)
