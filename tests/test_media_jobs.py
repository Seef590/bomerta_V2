from app.downloader import JobWorkspace, unique_destination
from app.media import validate_media


def test_media_validation_rejects_partial_and_empty(tmp_path):
    partial = tmp_path / "video.part"
    partial.write_bytes(b"data")
    empty = tmp_path / "video.mp4"
    empty.touch()
    assert not validate_media(partial).valid
    assert not validate_media(empty).valid


def test_media_validation_accepts_nonempty_expected_extension(tmp_path):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"not-a-real-container-but-nonempty")
    assert validate_media(media).valid


def test_job_workspaces_are_unique_and_cleaned(tmp_path):
    first = JobWorkspace(tmp_path)
    second = JobWorkspace(tmp_path)
    assert first.path != second.path
    with first.managed() as workspace:
        (workspace.path / "work.txt").write_text("x", encoding="utf-8")
        assert workspace.path.exists()
    assert not first.path.exists()


def test_job_workspace_cleans_after_interruption(tmp_path):
    workspace = JobWorkspace(tmp_path)
    try:
        with workspace.managed():
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    assert not workspace.path.exists()


def test_duplicate_filename_gets_stable_non_destructive_suffix(tmp_path):
    existing = tmp_path / "video.mp4"
    existing.write_bytes(b"original")
    first = unique_destination(tmp_path, existing.name, "https://example/video")
    first.write_bytes(b"duplicate")
    second = unique_destination(tmp_path, existing.name, "https://example/video")
    assert first.name.startswith("video_")
    assert second != first
    assert existing.read_bytes() == b"original"
