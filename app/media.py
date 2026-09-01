from pathlib import Path

from .models import MediaValidationResult
from .process_runner import ProcessRunner


PARTIAL_SUFFIXES = {".part", ".ytdl", ".tmp", ".temp"}
EXPECTED_MEDIA_SUFFIXES = {".mp4", ".mkv", ".webm", ".mov", ".m4a", ".mp3", ".opus", ".aac", ".ogg"}


def validate_media(path, ffprobe=None, strong=False, runner=None):
    media_path = Path(path)
    if not media_path.exists() or not media_path.is_file():
        return MediaValidationResult(False, media_path, "Fichier final absent.")
    if media_path.suffix.lower() in PARTIAL_SUFFIXES:
        return MediaValidationResult(False, media_path, "Fichier partiel.")
    if media_path.suffix.lower() not in EXPECTED_MEDIA_SUFFIXES:
        return MediaValidationResult(False, media_path, "Extension media inattendue.")
    try:
        size = media_path.stat().st_size
    except OSError as exc:
        return MediaValidationResult(False, media_path, f"Lecture impossible: {exc}")
    if size <= 0:
        return MediaValidationResult(False, media_path, "Fichier vide.", size)
    if strong and ffprobe:
        process_runner = runner or ProcessRunner()
        result = process_runner.run([
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ], timeout=30)
        if result.returncode != 0 or not result.stdout.strip():
            return MediaValidationResult(False, media_path, "FFprobe n'a pas valide le media.", size)
    return MediaValidationResult(True, media_path, size=size)
