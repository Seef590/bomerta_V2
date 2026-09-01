import importlib.util
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .exceptions import DependencyMissing
from .process_runner import ProcessRunner


@dataclass(frozen=True)
class CommandSpec:
    name: str
    command: tuple[str, ...]
    source: str

    def build(self, *arguments):
        return [*self.command, *(str(argument) for argument in arguments)]


def _local_executable(root, name):
    suffix = ".exe" if sys.platform == "win32" else ""
    candidates = [
        Path(root) / f"{name}{suffix}",
        Path(root) / "venv" / ("Scripts" if sys.platform == "win32" else "bin") / f"{name}{suffix}",
        Path(root) / ".venv" / ("Scripts" if sys.platform == "win32" else "bin") / f"{name}{suffix}",
    ]
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def resolve_yt_dlp(root):
    if importlib.util.find_spec("yt_dlp") is not None:
        return CommandSpec("yt-dlp", (sys.executable, "-m", "yt_dlp"), "python-package")
    local = _local_executable(root, "yt-dlp")
    if local:
        return CommandSpec("yt-dlp", (str(local),), "local-executable")
    discovered = shutil.which("yt-dlp")
    if discovered:
        return CommandSpec("yt-dlp", (discovered,), "PATH")
    raise DependencyMissing("yt-dlp manque. Lancez INSTALLER_DEPENDANCES.bat.")


def resolve_gallery_dl(root):
    if importlib.util.find_spec("gallery_dl") is not None:
        return CommandSpec("gallery-dl", (sys.executable, "-m", "gallery_dl"), "python-package")
    local = _local_executable(root, "gallery-dl")
    if local:
        return CommandSpec("gallery-dl", (str(local),), "local-executable")
    discovered = shutil.which("gallery-dl")
    if discovered:
        return CommandSpec("gallery-dl", (discovered,), "PATH")
    raise DependencyMissing("gallery-dl manque. Lancez INSTALLER_DEPENDANCES.bat.")


def resolve_binary(root, name, required=False):
    local = _local_executable(root, name)
    discovered = str(local) if local else shutil.which(name)
    if discovered:
        return CommandSpec(name, (discovered,), "local-executable" if local else "PATH")
    if required:
        raise DependencyMissing(f"{name} manque ou n'est pas accessible.")
    return None


def command_version(spec, timeout=20, runner=None):
    process_runner = runner or ProcessRunner()
    version_argument = "-version" if spec.name in {"ffmpeg", "ffprobe"} else "--version"
    result = process_runner.run(spec.build(version_argument), timeout=timeout)
    if result.timed_out or result.returncode != 0:
        details = (result.stderr.strip() or result.stdout.strip() or "erreur inconnue").splitlines()[0]
        raise DependencyMissing(f"{spec.name} est present mais inutilisable: {details}")
    output = result.stdout.strip() or result.stderr.strip()
    return output.splitlines()[0] if output else "version inconnue"
