import importlib
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import load_config
from .dependencies import command_version, resolve_binary, resolve_gallery_dl, resolve_yt_dlp
from .storage import reconcile_state


@dataclass(frozen=True)
class HealthItem:
    name: str
    status: str
    detail: str


def _check_command(name, resolver, root, required):
    try:
        spec = resolver(root)
        version = command_version(spec)
        return HealthItem(name, "OK", f"{version} ({spec.source})")
    except Exception as error:
        return HealthItem(name, "ERROR" if required else "WARNING", str(error))


def _check_binary(name, root, required=False):
    try:
        spec = resolve_binary(root, name, required=required)
        if not spec:
            return HealthItem(name, "WARNING", "Non detecte; certaines fonctions seront limitees.")
        return HealthItem(name, "OK", f"{command_version(spec)} ({spec.source})")
    except Exception as error:
        return HealthItem(name, "ERROR" if required else "WARNING", str(error))


def _long_paths_status():
    if os.name != "nt":
        return HealthItem("Windows LongPaths", "OK", "Non applicable.")
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
            value, _ = winreg.QueryValueEx(key, "LongPathsEnabled")
        if value == 1:
            return HealthItem("Windows LongPaths", "OK", "Active.")
        return HealthItem("Windows LongPaths", "WARNING", "Desactive; les chemins tres longs peuvent echouer.")
    except OSError:
        return HealthItem("Windows LongPaths", "WARNING", "Etat non lisible.")


def _auth_configuration(paths):
    config_path = paths.data / "cookies_config.json"
    if not config_path.exists():
        return HealthItem("Authentification locale", "WARNING", "Non configuree; mode public seulement.")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return HealthItem("Authentification locale", "WARNING", "Configuration illisible.")
    if raw.get("type") == "browser_profile" and raw.get("browser") and raw.get("profile"):
        return HealthItem("Authentification locale", "OK", "Profil navigateur explicite configure; aucun secret lu.")
    if raw.get("type") in {"auto_files", "platform_files", "file", "browser"}:
        return HealthItem("Authentification locale", "WARNING", "Configuration historique detectee; reconfigurez un profil explicite.")
    return HealthItem("Authentification locale", "WARNING", "Mode public configure.")


def run_health_check(paths):
    results = []
    python_ok = sys.version_info >= (3, 10)
    results.append(HealthItem("Python", "OK" if python_ok else "ERROR", sys.version.split()[0]))
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    results.append(HealthItem("Environnement virtuel", "OK" if in_venv else "WARNING", sys.prefix))
    try:
        for module in ("app.config", "app.storage", "app.ytdlp_client", "app.url_parser"):
            importlib.import_module(module)
        results.append(HealthItem("Imports projet", "OK", "Modules essentiels importables."))
    except Exception as error:
        results.append(HealthItem("Imports projet", "ERROR", str(error)))
    try:
        load_config(paths.data / "application_config.json")
        results.append(HealthItem("Configuration", "OK", "Configuration valide ou valeurs par defaut."))
    except Exception as error:
        results.append(HealthItem("Configuration", "ERROR", str(error)))
    results.extend([
        _check_command("yt-dlp", resolve_yt_dlp, paths.root, True),
        _check_command("gallery-dl", resolve_gallery_dl, paths.root, False),
        _check_binary("ffmpeg", paths.root),
        _check_binary("ffprobe", paths.root),
        _check_binary("node", paths.root),
    ])
    for name, directory in (("Sortie", paths.downloads), ("Temporaire", paths.temp)):
        parent = directory if directory.exists() else directory.parent
        writable = parent.exists() and os.access(parent, os.W_OK)
        results.append(HealthItem(name, "OK" if writable else "ERROR", f"{directory} ({'accessible' if writable else 'non inscriptible'})"))
    free = shutil.disk_usage(paths.root).free
    results.append(HealthItem("Espace disque", "OK" if free >= 1024 ** 3 else "WARNING", f"{free / (1024 ** 3):.1f} Gio libres"))
    results.append(_long_paths_status())
    findings = reconcile_state(paths.data, paths.downloads)
    errors = sum(item["severity"] == "ERROR" for item in findings)
    results.append(HealthItem("Etat local", "ERROR" if errors else ("WARNING" if findings else "OK"), f"{len(findings)} anomalie(s), dont {errors} erreur(s)."))
    results.append(_auth_configuration(paths))
    results.append(HealthItem("Reseau", "WARNING", "Non teste par securite; aucun appel externe effectue."))
    return results


def health_exit_code(results):
    return 1 if any(item.status == "ERROR" for item in results) else 0

