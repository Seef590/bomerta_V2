import sys
import time

from app.process_runner import ProcessRunner


def test_timeout_terminates_child_process_tree(tmp_path):
    sentinel = tmp_path / "child-finished.txt"
    child = tmp_path / "child.py"
    child.write_text(
        "import pathlib, sys, time\ntime.sleep(1.5)\npathlib.Path(sys.argv[1]).write_text('finished')\n",
        encoding="utf-8",
    )
    parent = tmp_path / "parent.py"
    parent.write_text(
        "import subprocess, sys, time\nsubprocess.Popen([sys.executable, sys.argv[1], sys.argv[2]])\ntime.sleep(10)\n",
        encoding="utf-8",
    )
    result = ProcessRunner().run([sys.executable, str(parent), str(child), str(sentinel)], timeout=0.3)
    assert result.timed_out
    time.sleep(1.8)
    assert not sentinel.exists()


def test_runner_captures_output():
    result = ProcessRunner().run([sys.executable, "-c", "print('ok')"], timeout=5)
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"

