class AppError(Exception):
    code = "app_error"
    retryable = False


class ConfigurationError(AppError):
    code = "configuration_error"


class DependencyMissing(AppError):
    code = "dependency_missing"


class InvalidURL(AppError):
    code = "invalid_url"


class UnsupportedPlatform(InvalidURL):
    code = "unsupported_platform"


class DownloadError(AppError):
    code = "download_error"


class AuthenticationRequired(DownloadError):
    code = "authentication_required"


class AuthenticationFailed(DownloadError):
    code = "authentication_failed"


class VideoUnavailable(DownloadError):
    code = "video_unavailable"


class GeoRestricted(DownloadError):
    code = "geo_restricted"


class PlatformBlocked(DownloadError):
    code = "platform_blocked"


class RateLimited(DownloadError):
    code = "rate_limited"
    retryable = True


class NetworkError(DownloadError):
    code = "network_error"
    retryable = True


class DownloadFailed(DownloadError):
    code = "download_failed"


class FilesystemError(AppError):
    code = "filesystem_error"


class PermissionDenied(FilesystemError):
    code = "permission_denied"


class DiskFull(FilesystemError):
    code = "disk_full"


class InvalidMedia(FilesystemError):
    code = "invalid_media"


class StateCorruption(FilesystemError):
    code = "state_corruption"


def classify_downloader_error(message):
    details = (message or "").lower()
    if any(token in details for token in ("http error 429", "too many requests", "rate limit", "rate_limited")):
        return RateLimited("La plateforme limite temporairement les requetes.")
    if any(token in details for token in ("geo-restricted", "not available in your country", "geo restricted")):
        return GeoRestricted("Ce contenu est indisponible dans cette region.")
    if any(token in details for token in ("private video", "login required", "sign in to confirm", "authentication required", "authentication_required", "http error 401")):
        return AuthenticationRequired("Une authentification est requise.")
    if any(token in details for token in ("invalid cookies", "cookies are no longer valid", "failed to decrypt", "could not copy chrome cookie database", "could not copy edge cookie database", "could not copy brave cookie database", "could not copy firefox cookie database", "authentication_failed")):
        return AuthenticationFailed("L'authentification locale a echoue.")
    if any(token in details for token in ("video unavailable", "has been removed", "http error 404", "http error 410")):
        return VideoUnavailable("Le contenu est indisponible ou supprime.")
    if any(token in details for token in ("captcha", "blocked by", "precondition check failed")):
        return PlatformBlocked("La plateforme a bloque la requete.")
    if any(token in details for token in ("timed out", "timeout", "temporary failure", "name resolution", "connection reset", "ssl error")):
        return NetworkError("Erreur reseau temporaire.")
    if any(token in details for token in ("http error 500", "http error 502", "http error 503", "http error 504")):
        return NetworkError("Le service distant est temporairement indisponible.")
    if "unsupported url" in details:
        return UnsupportedPlatform("URL non supportee par le moteur de telechargement.")
    if "permission denied" in details or "access is denied" in details:
        return PermissionDenied("Permission refusee pendant le telechargement.")
    if "no space left" in details or "disk full" in details:
        return DiskFull("Espace disque insuffisant.")
    return DownloadFailed("Le telechargement a echoue.")
