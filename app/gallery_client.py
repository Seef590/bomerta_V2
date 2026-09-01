from .auth import authentication_options
from .dependencies import resolve_gallery_dl
from .exceptions import NetworkError, classify_downloader_error
from .process_runner import ProcessRunner


class GalleryDlClient:
    def __init__(self, root, runner=None):
        self.root = root
        self.spec = resolve_gallery_dl(root)
        self.runner = runner or ProcessRunner()

    def run(self, arguments, timeout=300, authentication_mode=None, browser_config=None):
        options = []
        if authentication_mode is not None:
            options = authentication_options(authentication_mode, browser_config)
        result = self.runner.run(self.spec.build(*options, *arguments), timeout=timeout, cwd=self.root)
        if result.timed_out:
            raise NetworkError("gallery-dl a depasse le delai autorise.")
        if result.returncode != 0:
            raise classify_downloader_error(result.stderr or result.stdout)
        return result

