from .auth import authentication_options
from .dependencies import resolve_yt_dlp
from .exceptions import NetworkError, classify_downloader_error
from .process_runner import ProcessRunner
from .retry import RetryPolicy, run_with_retry


class YtDlpClient:
    def __init__(self, root, runner=None, retry_policy=None):
        self.root = root
        self.spec = resolve_yt_dlp(root)
        self.runner = runner or ProcessRunner()
        self.retry_policy = retry_policy or RetryPolicy()

    def command(self, arguments, authentication_mode=None, browser_config=None):
        options = []
        if authentication_mode is not None:
            options = authentication_options(authentication_mode, browser_config)
        return self.spec.build(*options, *arguments)

    def run(self, arguments, timeout=300, authentication_mode=None, browser_config=None, retry=False):
        def operation(_attempt):
            result = self.runner.run(
                self.command(arguments, authentication_mode, browser_config),
                timeout=timeout,
                cwd=self.root,
            )
            if result.timed_out:
                raise NetworkError("yt-dlp a depasse le delai autorise.")
            if result.returncode != 0:
                raise classify_downloader_error(result.stderr or result.stdout)
            return result

        if retry:
            return run_with_retry(operation, self.retry_policy)
        return operation(1)

    def run_stream(self, arguments, timeout=1800, authentication_mode=None, browser_config=None, on_line=None):
        result = self.runner.run_stream(
            self.command(arguments, authentication_mode, browser_config),
            timeout=timeout,
            cwd=self.root,
            on_line=on_line,
        )
        if result.timed_out:
            raise NetworkError("yt-dlp a depasse le delai autorise.")
        if result.returncode != 0:
            raise classify_downloader_error(result.stderr or result.stdout)
        return result
