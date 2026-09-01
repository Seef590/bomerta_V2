from .downloader import JobWorkspace
from .models import DownloadJobStatus


class DownloadService:
    def __init__(self, temp_root):
        self.temp_root = temp_root

    def execute(self, job, validate_source, scan, download, validate_outputs, commit):
        workspace = JobWorkspace(self.temp_root, job.job_id)
        job.temp_directory = workspace.path
        try:
            with workspace.managed():
                validate_source(job.source)
                job.status = DownloadJobStatus.VALIDATED
                job.status = DownloadJobStatus.SCANNING
                items = scan(job)
                job.status = DownloadJobStatus.READY
                job.status = DownloadJobStatus.DOWNLOADING
                outputs = download(job, items)
                job.status = DownloadJobStatus.VALIDATING
                validated = validate_outputs(job, outputs)
                job.status = DownloadJobStatus.COMMITTING
                result = commit(job, validated)
                job.status = DownloadJobStatus.COMPLETED
                return result
        except KeyboardInterrupt:
            job.status = DownloadJobStatus.INTERRUPTED
            raise
        except Exception as error:
            job.status = DownloadJobStatus.FAILED_RETRYABLE if getattr(error, "retryable", False) else DownloadJobStatus.FAILED_FINAL
            raise
