import os
import queue
import signal
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    stdout: str
    stderr: str
    duration: float
    timed_out: bool = False
    interrupted: bool = False


class ProcessRunner:
    def __init__(self, max_output_lines=2000):
        self.max_output_lines = max_output_lines

    def _creation_flags(self):
        if os.name == "nt":
            return subprocess.CREATE_NEW_PROCESS_GROUP
        return 0

    def terminate_tree(self, process, grace_seconds=0.5):
        if process.poll() is not None:
            return
        if os.name == "nt":
            try:
                process.send_signal(signal.CTRL_BREAK_EVENT)
                time.sleep(min(grace_seconds, 0.1))
            except OSError:
                pass
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=False,
                timeout=5,
            )
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=grace_seconds)
                return
            except (OSError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    process.kill()
        try:
            process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            pass

    def run(self, command, timeout=300, cwd=None):
        started = time.monotonic()
        process = subprocess.Popen(
            [str(part) for part in command],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            cwd=cwd,
            creationflags=self._creation_flags(),
            start_new_session=os.name != "nt",
        )
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            return ProcessResult(process.returncode, stdout, stderr, time.monotonic() - started)
        except subprocess.TimeoutExpired:
            self.terminate_tree(process)
            stdout, stderr = process.communicate()
            return ProcessResult(-1, stdout, stderr, time.monotonic() - started, timed_out=True)
        except KeyboardInterrupt:
            self.terminate_tree(process)
            raise

    def run_stream(self, command, timeout=None, cwd=None, on_line=None):
        started = time.monotonic()
        process = subprocess.Popen(
            [str(part) for part in command],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            cwd=cwd,
            bufsize=1,
            creationflags=self._creation_flags(),
            start_new_session=os.name != "nt",
        )
        output_queue = queue.Queue()
        lines = deque(maxlen=self.max_output_lines)

        def read_output():
            if process.stdout:
                for line in process.stdout:
                    output_queue.put(line.rstrip())
            output_queue.put(None)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        finished = False
        try:
            while not finished or process.poll() is None:
                try:
                    line = output_queue.get(timeout=0.1)
                except queue.Empty:
                    line = ""
                if line is None:
                    finished = True
                elif line:
                    lines.append(line)
                    if on_line:
                        on_line(line)
                if timeout is not None and time.monotonic() - started > timeout:
                    self.terminate_tree(process)
                    reader.join(timeout=2)
                    output = "\n".join(lines)
                    return ProcessResult(-1, output, output, time.monotonic() - started, timed_out=True)
            reader.join(timeout=2)
            output = "\n".join(lines)
            return ProcessResult(process.returncode, output, output, time.monotonic() - started)
        except KeyboardInterrupt:
            self.terminate_tree(process)
            raise
