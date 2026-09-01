from .exceptions import ConfigurationError
from .models import AuthenticationMode, BrowserAuthConfig


SUPPORTED_BROWSERS = {"brave", "chrome", "chromium", "edge", "firefox", "opera", "vivaldi"}


def validate_browser_auth(config):
    if not isinstance(config, BrowserAuthConfig):
        raise ConfigurationError("Configuration navigateur invalide.")
    browser = config.browser.strip().lower()
    profile = config.profile.strip()
    if browser not in SUPPORTED_BROWSERS:
        raise ConfigurationError(f"Navigateur non supporte: {browser}")
    if not profile:
        raise ConfigurationError("Le profil navigateur doit etre explicite.")
    if any(character in profile for character in ("\n", "\r", "\x00", ":", "/", "\\")):
        raise ConfigurationError("Nom de profil navigateur invalide.")
    return BrowserAuthConfig(browser=browser, profile=profile)


def authentication_options(mode, browser_config=None):
    if mode == AuthenticationMode.PUBLIC:
        return []
    if mode != AuthenticationMode.AUTHENTICATED:
        raise ConfigurationError(f"Mode d'authentification non executable: {mode.value}")
    validated = validate_browser_auth(browser_config)
    return ["--cookies-from-browser", f"{validated.browser}:{validated.profile}"]
