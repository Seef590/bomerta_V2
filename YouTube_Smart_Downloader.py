import json
import hashlib
import os
import re
import shutil
import sys
import traceback
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from app.dependencies import resolve_binary
from app.downloader import JobWorkspace, commit_media, unique_destination
from app.config import AppPaths
from app.auth import validate_browser_auth
from app.exceptions import AppError, StateCorruption, classify_downloader_error
from app.gallery_client import GalleryDlClient
from app.logging_utils import configure_logging, get_logger, redact_text
from app.media import validate_media
from app.models import BatchDownloadResult, BrowserAuthConfig, DownloadItemResult, DownloadStatus, FormatPolicy, Platform
from app.process_runner import ProcessRunner
from app.storage import JsonRepository, user_transaction
from app.url_parser import parse_platform_url as parse_url
from app.ytdlp_client import YtDlpClient


# ============================================================
# Configuration
# ============================================================
def detect_root():
    """Support running from project root or from scripts/."""
    here = Path(__file__).resolve()
    candidates = [here.parent, here.parent.parent]
    for candidate in candidates:
        if (candidate / "yt-dlp.exe").exists() or (candidate / "donnees").exists():
            return candidate
    return here.parent


ROOT = detect_root()
APP_PATHS = AppPaths.from_root(ROOT)
DOSSIER_DONNEES = APP_PATHS.data
DOSSIER_TELECHARGEMENTS = APP_PATHS.downloads
DOSSIER_LOGS = APP_PATHS.logs
DOSSIER_TEMP = APP_PATHS.temp
CONFIG_COOKIES = DOSSIER_DONNEES / "cookies_config.json"
CONFIG_APPLICATION = DOSSIER_DONNEES / "application_config.json"
PLATEFORMES = ("youtube", "instagram", "tiktok")
YOUTUBE_SCAN_LIMIT = 3000
YOUTUBE_CONTENT_CHOICES = ("videos", "shorts", "both")

COOKIE_OPTIONS = []
COOKIE_OPTIONS_PAR_PLATEFORME = {}
DELAI_ENTRE_TELECHARGEMENTS = 0
FORMAT_POLICY = FormatPolicy.MP4_COMPATIBLE
PROCESS_RUNNER = ProcessRunner()
LOGGER = get_logger("smart_downloader")
YT_DLP = None
FFMPEG = None
FFMPEG_OK = False
NODE_JS = None
GALLERY_DL = None
YT_DLP_CLIENT = None
GALLERY_DL_CLIENT = None


def initialiser_application():
    global LOGGER, YT_DLP, FFMPEG, FFMPEG_OK, NODE_JS, GALLERY_DL, YT_DLP_CLIENT, GALLERY_DL_CLIENT
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    for dossier in [DOSSIER_DONNEES, DOSSIER_TELECHARGEMENTS, DOSSIER_LOGS, DOSSIER_TEMP]:
        dossier.mkdir(parents=True, exist_ok=True)
    for plateforme in PLATEFORMES:
        (DOSSIER_TELECHARGEMENTS / plateforme).mkdir(parents=True, exist_ok=True)
    LOGGER = configure_logging(DOSSIER_LOGS)
    YT_DLP_CLIENT = YtDlpClient(ROOT, runner=PROCESS_RUNNER)
    YT_DLP = list(YT_DLP_CLIENT.spec.command)
    try:
        GALLERY_DL_CLIENT = GalleryDlClient(ROOT, runner=PROCESS_RUNNER)
        GALLERY_DL = list(GALLERY_DL_CLIENT.spec.command)
    except AppError as error:
        LOGGER.warning("gallery-dl indisponible: %s", error)
        GALLERY_DL = None
        GALLERY_DL_CLIENT = None
    ffmpeg_spec = resolve_binary(ROOT, "ffmpeg")
    FFMPEG = ffmpeg_spec.command[0] if ffmpeg_spec else None
    FFMPEG_OK = bool(FFMPEG)
    node_spec = resolve_binary(ROOT, "node")
    NODE_JS = node_spec.command[0] if node_spec else None


# ============================================================
# Basic helpers
# ============================================================
def effacer_ecran():
    os.system("cls" if os.name == "nt" else "clear")


def pause():
    input("\nAppuyez sur Entree pour continuer...")


def afficher_titre(titre, sous_titre=None):
    effacer_ecran()
    print("=" * 64)
    print(titre.center(64))
    print("=" * 64)
    if sous_titre:
        print(sous_titre)
        print("-" * 64)


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_username(value):
    """Keep existing usernames readable while removing Windows-invalid chars."""
    original = str(value or "").strip().lstrip("@")
    value = original
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", value)
    value = re.sub(r"\s+", "_", value)
    value = value.strip("._ ")
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(f"COM{index}" for index in range(1, 10))
    reserved_names.update(f"LPT{index}" for index in range(1, 10))
    if value.upper() in reserved_names:
        value = f"_{value}"
    if len(value) > 80:
        digest = hashlib.sha256(original.encode("utf-8", errors="replace")).hexdigest()[:8]
        value = f"{value[:71]}_{digest}"
    return value


def nom_affiche(utilisateur):
    return f"@{utilisateur}"


def lire_json(path, default):
    data = JsonRepository(path).read(default=default)
    if not isinstance(data, type(default)):
        raise StateCorruption(f"Type JSON inattendu: {path}")
    return data


def ecrire_json(path, data):
    JsonRepository(path).write(data)


def demander_entier(message, minimum=0, maximum=None):
    while True:
        raw = input(message).strip()
        try:
            value = int(raw)
        except ValueError:
            print("Entrez un nombre valide.")
            continue
        if value < minimum:
            print(f"Minimum: {minimum}")
            continue
        if maximum is not None and value > maximum:
            print(f"Maximum: {maximum}")
            continue
        return value


def executer_commande(cmd, timeout=300):
    try:
        result = PROCESS_RUNNER.run(cmd, timeout=timeout, cwd=ROOT)
        if result.timed_out:
            return -1, result.stdout, "Timeout: la commande a pris trop de temps."
        return result.returncode, result.stdout, result.stderr
    except Exception as exc:
        return -1, "", str(exc)


def executer_commande_live(cmd, timeout=None):
    try:
        result = PROCESS_RUNNER.run_stream(cmd, timeout=timeout, cwd=ROOT, on_line=print)
        if result.timed_out:
            return -1, result.stdout, f"{result.stderr}\nTimeout: la commande a pris trop de temps."
        return result.returncode, result.stdout, result.stderr
    except Exception as exc:
        return -1, "", str(exc)


# ============================================================
# Logs
# ============================================================
def log_erreur_global(message):
    LOGGER.error("%s", redact_text(message))


def log_erreur_utilisateur(utilisateur, plateforme, message):
    LOGGER.error("user=%s platform=%s operation=download message=%s", utilisateur, plateforme, redact_text(message))


def message_erreur_plateforme(plateforme, stderr):
    error = classify_downloader_error(stderr)
    actions = {
        "authentication_required": "Selectionnez explicitement un profil autorise, puis reessayez.",
        "authentication_failed": "Verifiez le profil choisi; aucun repli public automatique n'a ete fait.",
        "rate_limited": "Attendez avant de reessayer; les tentatives sont bornees.",
        "network_error": "Verifiez la connexion, le proxy et le certificat TLS.",
        "video_unavailable": "Le contenu est supprime, prive ou indisponible.",
        "platform_blocked": "La plateforme bloque actuellement cette operation.",
        "unsupported_platform": "Verifiez le type et le domaine de l'URL.",
    }
    action = actions.get(error.code, "Consultez logs/application.log pour le diagnostic expurge.")
    return f"{plateforme.capitalize()} [{error.code}] : {error} {action}"


# ============================================================
# Cookies
# ============================================================
def charger_config_cookies():
    global COOKIE_OPTIONS, COOKIE_OPTIONS_PAR_PLATEFORME
    data = lire_json(CONFIG_COOKIES, {"type": "none", "value": None})
    COOKIE_OPTIONS_PAR_PLATEFORME = {}

    if data.get("type") in {"auto_files", "platform_files"}:
        COOKIE_OPTIONS = []
        LOGGER.warning("Configuration cookies historique inactive: selectionnez explicitement un profil ou fichier.")
        return

    if data.get("type") == "browser_profile" and data.get("browser") and data.get("profile"):
        COOKIE_OPTIONS = ["--cookies-from-browser", f"{data['browser']}:{data['profile']}"]
    elif data.get("type") == "browser":
        COOKIE_OPTIONS = []
        LOGGER.warning("Ancienne configuration navigateur inactive: choisissez explicitement un profil.")
    elif data.get("type") == "file" and data.get("value"):
        cookie_file = Path(data["value"])
        COOKIE_OPTIONS = ["--cookies", str(cookie_file)] if cookie_file.exists() else []
    else:
        COOKIE_OPTIONS = []


def charger_config_application():
    global DELAI_ENTRE_TELECHARGEMENTS, FORMAT_POLICY
    data = lire_json(CONFIG_APPLICATION, {"delai_entre_telechargements": 0})
    try:
        delay = int(data.get("delai_entre_telechargements", 0))
    except (TypeError, ValueError):
        delay = 0
    DELAI_ENTRE_TELECHARGEMENTS = min(max(delay, 0), 3600)
    try:
        FORMAT_POLICY = FormatPolicy(data.get("format_policy", FormatPolicy.MP4_COMPATIBLE.value))
    except ValueError:
        FORMAT_POLICY = FormatPolicy.MP4_COMPATIBLE


def sauvegarder_config_application():
    ecrire_json(CONFIG_APPLICATION, {
        "delai_entre_telechargements": DELAI_ENTRE_TELECHARGEMENTS,
        "format_policy": FORMAT_POLICY.value,
    })


def sauvegarder_config_cookies(kind, value=None):
    ecrire_json(CONFIG_COOKIES, {"type": kind, "value": value})
    charger_config_cookies()


def sauvegarder_profil_navigateur(browser, profile):
    validated = validate_browser_auth(BrowserAuthConfig(browser, profile))
    ecrire_json(CONFIG_COOKIES, {"type": "browser_profile", "browser": validated.browser, "profile": validated.profile})
    charger_config_cookies()


def options_cookies(plateforme=None):
    if plateforme and plateforme in COOKIE_OPTIONS_PAR_PLATEFORME:
        return COOKIE_OPTIONS_PAR_PLATEFORME[plateforme]
    return COOKIE_OPTIONS


def description_cookies(plateforme=None):
    data = lire_json(CONFIG_COOKIES, {"type": "none", "value": None})
    if data.get("type") == "browser_profile":
        return f"profil {data.get('browser', 'inconnu')}:{data.get('profile', 'inconnu')}"
    if plateforme:
        return "configuration locale active" if options_cookies(plateforme) else "mode public"
    if COOKIE_OPTIONS_PAR_PLATEFORME:
        return "fichiers locaux historiques par plateforme"
    return "fichier local historique" if COOKIE_OPTIONS else "mode public"


def cookies_actifs(plateforme=None):
    return bool(options_cookies(plateforme))


def ajouter_cookies(cmd, plateforme=None):
    cookie_options = options_cookies(plateforme)
    if cookie_options:
        cmd.extend(cookie_options)
    return cmd


def executer_ytdlp(cmd, timeout=300, retry=False):
    arguments = list(cmd[len(YT_DLP):])
    try:
        result = YT_DLP_CLIENT.run(arguments, timeout=timeout, retry=retry)
        return result.returncode, result.stdout, result.stderr
    except AppError as error:
        return -1, "", f"{error.code}: {error}"


def executer_ytdlp_live(cmd, timeout=1800):
    arguments = list(cmd[len(YT_DLP):])
    try:
        result = YT_DLP_CLIENT.run_stream(arguments, timeout=timeout, on_line=print)
        return result.returncode, result.stdout, result.stderr
    except AppError as error:
        return -1, "", f"{error.code}: {error}"


def executer_gallery_dl(cmd, timeout=300):
    arguments = list(cmd[len(GALLERY_DL):])
    try:
        result = GALLERY_DL_CLIENT.run(arguments, timeout=timeout)
        return result.returncode, result.stdout, result.stderr
    except AppError as error:
        return -1, "", f"{error.code}: {error}"


def menu_cookies():
    afficher_titre("CONNEXION / COOKIES", f"Configuration actuelle: {description_cookies()}")
    print("Connectez-vous d'abord dans le navigateur choisi.")
    print("Les identifiants restent locaux et ne sont ni exportes ni journalises.")
    print()
    print("1. Brave")
    print("2. Chrome")
    print("3. Edge")
    print("4. Firefox")
    print("5. Mode public")
    print("6. Fichier cookies.txt existant (compatibilite avancee)")
    print("7. Retour")

    choix = input("\nVotre choix: ").strip()
    browsers = {"1": "brave", "2": "chrome", "3": "edge", "4": "firefox"}

    if choix in browsers:
        profile = input("Nom exact du profil (ex: Default, Profile 1): ").strip()
        try:
            sauvegarder_profil_navigateur(browsers[choix], profile)
        except AppError as error:
            print("Profil invalide; configuration inchangee.")
            print(error)
            pause()
            return
        print(f"Profil local explicite configure: {browsers[choix]}:{profile}.")
        print("Fermez le navigateur si yt-dlp indique que la base cookies est verrouillee.")
    elif choix == "5":
        sauvegarder_config_cookies("none", None)
        print("Mode public active.")
    elif choix == "6":
        cookie_file = Path(input("Chemin complet du cookies.txt: ").strip().strip('"'))
        if cookie_file.exists():
            sauvegarder_config_cookies("file", str(cookie_file))
            print("Fichier local configure. Son chemin ne sera pas journalise.")
            if "onedrive" in str(cookie_file).casefold():
                print("AVERTISSEMENT: deplacez ce fichier hors de OneDrive.")
        else:
            print("Fichier introuvable.")
    elif choix == "7":
        return
    else:
        print("Choix invalide.")
    pause()


# ============================================================
# Platform and users
# ============================================================
def detecter_plateforme(url):
    try:
        return parse_url(url).platform.value
    except AppError:
        return None


def plateforme_a_besoin_cookies(plateforme):
    return plateforme in {"instagram", "tiktok"}


def verifier_cookies_plateforme(plateforme):
    if not plateforme_a_besoin_cookies(plateforme) or cookies_actifs(plateforme):
        return True

    print()
    print(f"{plateforme.capitalize()} fonctionne rarement sans connexion/cookies.")
    print("Vous pouvez continuer, mais le scan risque d'echouer.")
    choix = input("Configurer les cookies maintenant? (o/n): ").strip().lower()
    if choix == "o":
        menu_cookies()
    return True


def extraire_handle_tiktok(url_source):
    parsed = urlparse(url_source)
    parts = [part for part in parsed.path.split("/") if part]
    for part in parts:
        if part.startswith("@"):
            return part
    return None


def normaliser_utilisateur(nom):
    return safe_username(nom)


def dossier_utilisateur(utilisateur):
    return DOSSIER_DONNEES / utilisateur


def fichier_etat(utilisateur, plateforme):
    return dossier_utilisateur(utilisateur) / f"etat_{plateforme}.json"


def fichier_telecharges(utilisateur):
    return dossier_utilisateur(utilisateur) / "telecharges.json"


def etat_initial():
    return {
        "schema_version": 2,
        "derniere_url": None,
        "source_urls": [],
        "urls_telechargees": [],
        "smartmix_positions": {},
        "date_dernier": None,
    }


def creer_utilisateur(nom):
    utilisateur = normaliser_utilisateur(nom)
    if not utilisateur:
        print("Nom utilisateur invalide.")
        return None

    user_dir = dossier_utilisateur(utilisateur)
    user_dir.mkdir(parents=True, exist_ok=True)
    for plateforme in PLATEFORMES:
        path = fichier_etat(utilisateur, plateforme)
        if not path.exists():
            ecrire_json(path, etat_initial())
    telecharges = fichier_telecharges(utilisateur)
    if not telecharges.exists():
        ecrire_json(telecharges, {})
    (DOSSIER_LOGS / utilisateur).mkdir(parents=True, exist_ok=True)
    return utilisateur


def utilisateur_existe(utilisateur):
    return dossier_utilisateur(utilisateur).is_dir()


def lister_utilisateurs():
    users = []
    for item in DOSSIER_DONNEES.iterdir():
        if not item.is_dir():
            continue
        if item.name in PLATEFORMES:
            continue
        users.append(item.name)
    return sorted(users)


def choisir_ou_creer_utilisateur():
    users = lister_utilisateurs()
    if users:
        print("Utilisateurs existants:")
        for idx, user in enumerate(users, 1):
            print(f"  {idx}. {nom_affiche(user)}")
        print(f"  {len(users) + 1}. Nouvel utilisateur")
        choix = demander_entier("\nChoisir: ", 1, len(users) + 1)
        if choix <= len(users):
            utilisateur = users[choix - 1]
            creer_utilisateur(utilisateur)
            return utilisateur

    nom = input("Nom utilisateur unique (@johndoe ou johndoe): ").strip()
    return creer_utilisateur(nom)


def supprimer_utilisateur():
    users = lister_utilisateurs()
    if not users:
        print("Aucun utilisateur.")
        pause()
        return
    for idx, user in enumerate(users, 1):
        print(f"  {idx}. {nom_affiche(user)}")
    print(f"  {len(users) + 1}. Retour")
    choix = demander_entier("\nSupprimer: ", 1, len(users) + 1)
    if choix == len(users) + 1:
        return
    user = users[choix - 1]
    if input(f"Tapez exactement {user} pour archiver ce profil: ").strip() != user:
        print("Confirmation incorrecte; operation annulee.")
        return
    archive = DOSSIER_DONNEES / "archive" / "users" / f"{datetime.now().strftime('%Y%m%dT%H%M%S%f')}-{user}"
    archive.mkdir(parents=True, exist_ok=False)
    state_directory = dossier_utilisateur(user)
    if state_directory.exists():
        shutil.move(str(state_directory), str(archive / "state"))
    for plateforme in PLATEFORMES:
        downloads = DOSSIER_TELECHARGEMENTS / plateforme / user
        if downloads.exists():
            destination = archive / "downloads" / plateforme
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(downloads), str(destination))
    print(f"Utilisateur archive de facon reversible dans: {archive}")
    pause()


# ============================================================
# State and downloads
# ============================================================
def charger_etat(utilisateur, plateforme):
    creer_utilisateur(utilisateur)
    state = lire_json(fichier_etat(utilisateur, plateforme), etat_initial())
    if not isinstance(state.get("urls_telechargees"), list):
        state["urls_telechargees"] = []
    if not isinstance(state.get("source_urls"), list):
        state["source_urls"] = []
    if not isinstance(state.get("smartmix_positions"), dict):
        state["smartmix_positions"] = {}
    state.setdefault("derniere_url", None)
    state.setdefault("date_dernier", None)
    return state


def sauvegarder_etat(utilisateur, plateforme, state):
    state["schema_version"] = 2
    state["urls_telechargees"] = list(dict.fromkeys(state.get("urls_telechargees", [])))
    state["source_urls"] = list(dict.fromkeys(state.get("source_urls", [])))
    if not isinstance(state.get("smartmix_positions"), dict):
        state["smartmix_positions"] = {}
    ecrire_json(fichier_etat(utilisateur, plateforme), state)


def enregistrer_url_source(utilisateur, plateforme, url):
    if not url:
        return
    state = charger_etat(utilisateur, plateforme)
    source_urls = state.get("source_urls", [])
    if url in source_urls:
        source_urls.remove(url)
    source_urls.insert(0, url)
    state["source_urls"] = source_urls[:20]
    sauvegarder_etat(utilisateur, plateforme, state)


def urls_source_enregistrees(utilisateur, plateforme):
    state = charger_etat(utilisateur, plateforme)
    return state.get("source_urls", [])


def charger_telecharges(utilisateur):
    creer_utilisateur(utilisateur)
    return lire_json(fichier_telecharges(utilisateur), {})


def sauvegarder_telecharges(utilisateur, data):
    ecrire_json(fichier_telecharges(utilisateur), data)


def cle_url(url):
    return hashlib.sha256(str(url).strip().encode("utf-8", errors="replace")).hexdigest()


def est_deja_telecharge(utilisateur, plateforme, url):
    state = charger_etat(utilisateur, plateforme)
    return url in set(state["urls_telechargees"])


def cle_position_smartmix(source_url, content_type="standard"):
    return f"{content_type}:{source_url or 'source_inconnue'}"


def enregistrer_position_smartmix(utilisateur, plateforme, item):
    source_url = item.get("source_url")
    content_type = item.get("smartmix_type") or item.get("content_type") or "standard"
    if not source_url:
        return

    state = charger_etat(utilisateur, plateforme)
    state["smartmix_positions"][cle_position_smartmix(source_url, content_type)] = {
        "url": item["url"],
        "titre": item.get("titre"),
        "date": maintenant(),
    }
    sauvegarder_etat(utilisateur, plateforme, state)


def enregistrer_telechargement(utilisateur, plateforme, url, filepath):
    path = Path(filepath)
    ffprobe_spec = resolve_binary(ROOT, "ffprobe")
    validation = validate_media(path, ffprobe=ffprobe_spec.command[0] if ffprobe_spec else None, strong=bool(ffprobe_spec))
    if not validation.valid:
        log_erreur_utilisateur(utilisateur, plateforme, f"Validation media echouee: {validation.reason}")
        return False
    with user_transaction(dossier_utilisateur(utilisateur)):
        journal = dossier_utilisateur(utilisateur) / "pending_transaction.json"
        JsonRepository(journal).write(
            {"operation": "record_download", "platform": plateforme, "url_hash": cle_url(url), "file": str(path)},
            backup=False,
        )
        telecharges = charger_telecharges(utilisateur)
        telecharges[cle_url(url)] = {
            "url": url,
            "plateforme": plateforme,
            "fichier": str(path),
            "date": maintenant(),
        }
        state = charger_etat(utilisateur, plateforme)
        if url not in state["urls_telechargees"]:
            state["urls_telechargees"].append(url)
        state["derniere_url"] = url
        state["date_dernier"] = maintenant()
        sauvegarder_telecharges(utilisateur, telecharges)
        sauvegarder_etat(utilisateur, plateforme, state)
        journal.unlink(missing_ok=True)
    return True


# ============================================================
# Scan and SmartMix
# ============================================================
def normaliser_url_scan(lien, url_source, plateforme):
    lien = (lien or "").strip()
    if lien.startswith(("https://", "http://")):
        return lien
    if lien.startswith("/"):
        parsed = urlparse(url_source)
        host = parsed.netloc
        if host:
            return f"{parsed.scheme or 'https'}://{host}{lien}"
    if plateforme == "youtube" and re.fullmatch(r"[A-Za-z0-9_-]{6,}", lien):
        if "/shorts" in url_source:
            return f"https://www.youtube.com/shorts/{lien}"
        return f"https://www.youtube.com/watch?v={lien}"
    if plateforme == "instagram" and re.fullmatch(r"[A-Za-z0-9_-]{5,}", lien):
        return f"https://www.instagram.com/reel/{lien}/"
    if plateforme == "tiktok" and re.fullmatch(r"\d{8,}", lien):
        handle = extraire_handle_tiktok(url_source)
        if handle:
            return f"https://www.tiktok.com/{handle}/video/{lien}"
    return url_source


def type_youtube_depuis_url(url):
    return "shorts" if "/shorts/" in (url or "").lower() or "/shorts" in (url or "").lower() else "videos"


def url_youtube_section(url, section):
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    if not path:
        return url
    lowered = path.lower()
    if any(marker in lowered for marker in ["/watch", "/shorts/", "/playlist"]):
        return url
    if lowered.endswith("/videos") or lowered.endswith("/shorts") or lowered.endswith("/streams"):
        base = path.rsplit("/", 1)[0]
    else:
        base = path
    return f"{parsed.scheme or 'https'}://{parsed.netloc}{base}/{section}"


def sections_youtube_a_scanner(url, type_contenu="both"):
    lowered = (url or "").lower()
    if "/watch" in lowered or "/playlist" in lowered:
        return [("videos", url)]
    if "/shorts/" in lowered or lowered.rstrip("/").endswith("/shorts"):
        return [("shorts", url)]
    if lowered.rstrip("/").endswith("/videos"):
        return [("videos", url)]
    sections = []
    if type_contenu in {"videos", "both"}:
        sections.append(("videos", url_youtube_section(url, "videos")))
    if type_contenu in {"shorts", "both"}:
        sections.append(("shorts", url_youtube_section(url, "shorts")))
    return sections


def options_scan_plateforme(plateforme):
    options = [
        "--extractor-retries",
        "3",
        "--socket-timeout",
        "20",
    ]
    if plateforme == "youtube" and NODE_JS:
        options.extend(["--js-runtimes", "node"])
    return options


def url_gallery_dl(url, plateforme):
    if plateforme != "instagram":
        return url
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) == 1 and not parts[0] in {"p", "reel", "tv", "stories"}:
        return f"https://www.instagram.com/{parts[0]}/posts/"
    return url


def decoder_json_lines(output):
    output = (output or "").strip()
    if not output:
        return []

    try:
        value = json.loads(output)
        if isinstance(value, list) and value and all(isinstance(entry, list) for entry in value):
            return value
        return [value]
    except json.JSONDecodeError:
        values = []
        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                values.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return values


def scanner_gallery_dl(url, utilisateur, plateforme, limite=200):
    if plateforme not in {"instagram", "tiktok"} or not GALLERY_DL:
        return []

    cookie_options = options_cookies(plateforme)
    cmd = [
        *GALLERY_DL,
        "-j",
        "--range",
        f"1-{limite}",
    ]
    if cookie_options:
        cmd.extend(cookie_options)
    cmd.append(url_gallery_dl(url, plateforme))

    print(f"Fallback gallery-dl pour {plateforme}...")
    code, stdout, stderr = executer_gallery_dl(cmd, timeout=300)
    if code != 0 or not stdout.strip():
        log_erreur_utilisateur(utilisateur, plateforme, f"gallery-dl echoue: {url} | {stderr}")
        return []

    payload = decoder_json_lines(stdout)
    if not payload:
        log_erreur_utilisateur(utilisateur, plateforme, "gallery-dl JSON Lines invalide ou vide")
        return []

    videos = []
    seen = set()
    for entry in payload:
        if not isinstance(entry, list) or not entry:
            continue
        meta = entry[-1] if isinstance(entry[-1], dict) else {}
        media_url = meta.get("video_url") or meta.get("video")
        if not media_url and len(entry) >= 3 and entry[0] == 2 and isinstance(entry[1], str):
            candidate = entry[1]
            if candidate.startswith(("ytdl:", "https://", "http://")):
                media_url = candidate.removeprefix("ytdl:")
        if not media_url:
            continue

        post_url = meta.get("post_url") or meta.get("url") or media_url
        if post_url in seen:
            continue
        seen.add(post_url)

        title = meta.get("description") or meta.get("title") or meta.get("shortcode") or "Video Instagram/TikTok"
        title = " ".join(str(title).split())
        videos.append({
            "titre": title[:120] or "Video Instagram/TikTok",
            "url": post_url,
            "download_url": media_url,
            "source_url": url,
            "smartmix_type": "standard",
        })

    return videos


def scanner_yt_dlp(url, utilisateur, plateforme, limite):
    cmd = [
        *YT_DLP,
        "--ignore-config",
        "--flat-playlist",
        "--playlist-end",
        str(limite),
        "--print",
        "%(.{title,url,webpage_url})j",
        "--no-warnings",
        "--ignore-errors",
        *options_scan_plateforme(plateforme),
        url,
    ]
    ajouter_cookies(cmd, plateforme)
    code, stdout, stderr = executer_ytdlp(cmd, timeout=600, retry=True)

    if code != 0 or not stdout.strip():
        direct = [
            *YT_DLP,
            "--ignore-config",
            "--print",
            "%(.{title,url,webpage_url})j",
            "--no-warnings",
            "--ignore-errors",
            *options_scan_plateforme(plateforme),
            url,
        ]
        ajouter_cookies(direct, plateforme)
        code, stdout, stderr = executer_ytdlp(direct, timeout=600, retry=True)

    if code != 0:
        return code, [], stderr

    videos = []
    seen = set()
    for line in stdout.splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        link = item.get("webpage_url") or item.get("url")
        link = normaliser_url_scan(link, url, plateforme)
        if link in seen:
            continue
        seen.add(link)
        videos.append({
            "titre": str(title or "").strip() or "Sans titre",
            "url": link,
            "source_url": url,
            "smartmix_type": "standard",
        })
    return code, videos, stderr


def scanner_youtube(url, utilisateur, limite, type_contenu="both"):
    videos = []
    seen = set()
    last_stderr = ""

    for content_type, section_url in sections_youtube_a_scanner(url, type_contenu):
        print(f"  - Scan YouTube {content_type}: {section_url}")
        code, section_videos, stderr = scanner_yt_dlp(section_url, utilisateur, "youtube", limite)
        last_stderr = stderr
        if code != 0:
            continue
        for video in section_videos:
            key = video["url"]
            if key in seen:
                continue
            seen.add(key)
            video["content_type"] = content_type
            video["smartmix_type"] = content_type
            video["source_url"] = url
            videos.append(video)

    if not videos and last_stderr:
        message = message_erreur_plateforme("youtube", last_stderr)
        print(message)
        log_erreur_utilisateur(utilisateur, "youtube", f"Scan echoue: {url} | {last_stderr}")

    return videos


def scanner_plateforme(url, utilisateur, limite=None, type_contenu_youtube="both"):
    plateforme = detecter_plateforme(url)
    if not plateforme:
        print("Plateforme non reconnue.")
        return None, []

    if limite is None:
        limite = YOUTUBE_SCAN_LIMIT if plateforme == "youtube" else 200

    if plateforme == "youtube":
        return plateforme, scanner_youtube(url, utilisateur, limite, type_contenu_youtube)

    code, videos, stderr = scanner_yt_dlp(url, utilisateur, plateforme, limite)
    if code != 0:
        fallback_videos = scanner_gallery_dl(url, utilisateur, plateforme, limite=limite)
        if fallback_videos:
            return plateforme, fallback_videos

        message = message_erreur_plateforme(plateforme, stderr)
        print(message)
        log_erreur_utilisateur(utilisateur, plateforme, f"Scan echoue: {url} | {stderr}")
        return plateforme, []

    if not videos:
        fallback_videos = scanner_gallery_dl(url, utilisateur, plateforme, limite=limite)
        videos = fallback_videos
    return plateforme, videos


def choisir_type_contenu_youtube():
    print("\nType de contenu YouTube a scanner/telecharger:")
    print("  1. Videos longues uniquement")
    print("  2. Shorts / reels uniquement")
    print("  3. Les deux")
    choix = demander_entier("\nVotre choix: ", 1, 3)
    return YOUTUBE_CONTENT_CHOICES[choix - 1]


def libelle_type_contenu_youtube(type_contenu):
    labels = {
        "videos": "videos longues",
        "shorts": "shorts/reels",
        "both": "videos + shorts/reels",
    }
    return labels.get(type_contenu, labels["both"])


def smartmix(utilisateur, plateforme, videos, nombre, source_url=None, content_type=None):
    if nombre <= 0:
        return []

    if plateforme == "youtube" and content_type is None:
        content_types = list(dict.fromkeys(
            video.get("smartmix_type") or video.get("content_type") or "videos"
            for video in videos
        ))
        if len(content_types) > 1:
            selection = []
            for current_type in content_types:
                group = [
                    video for video in videos
                    if (video.get("smartmix_type") or video.get("content_type") or "videos") == current_type
                ]
                selection.extend(smartmix(
                    utilisateur,
                    plateforme,
                    group,
                    nombre - len(selection),
                    source_url=source_url,
                    content_type=current_type,
                ))
                if len(selection) >= nombre:
                    break
            return selection

    state = charger_etat(utilisateur, plateforme)
    done = set(state["urls_telechargees"])
    source_url = source_url or (videos[0].get("source_url") if videos else None)
    content_type = content_type or (videos[0].get("smartmix_type") or videos[0].get("content_type") if videos else "standard")
    position = state.get("smartmix_positions", {}).get(cle_position_smartmix(source_url, content_type), {})
    cursor_url = position.get("url")

    start_index = 0
    if cursor_url:
        for index, video in enumerate(videos):
            if video["url"] == cursor_url:
                start_index = index + 1
                print(f"SmartMix reprend apres: {video.get('titre', cursor_url)[:80]}")
                break

    nouvelles_avant_marqueur = []
    if cursor_url and start_index > 0:
        nouvelles_avant_marqueur = [video for video in videos[:start_index - 1] if video["url"] not in done]
        if nouvelles_avant_marqueur:
            print(f"SmartMix a detecte {len(nouvelles_avant_marqueur)} nouveaute(s) avant le dernier arret.")

    suite_apres_marqueur = [video for video in videos[start_index:] if video["url"] not in done]
    selection_pool = nouvelles_avant_marqueur + suite_apres_marqueur
    if not selection_pool and start_index > 0:
        print("Fin du fil atteinte pour cette source. Reprise depuis le debut avec les elements non telecharges.")
        selection_pool = [video for video in videos if video["url"] not in done]
    return selection_pool[:nombre]


def afficher_resume_videos(plateforme, videos):
    if plateforme == "youtube":
        total_videos = sum(1 for video in videos if video.get("content_type") == "videos")
        total_shorts = sum(1 for video in videos if video.get("content_type") == "shorts")
        print(f"Elements scannes: {len(videos)} (videos: {total_videos}, shorts/reels: {total_shorts})")
    else:
        print(f"Elements scannes: {len(videos)}")


def demander_url_source(utilisateur, plateforme):
    urls = urls_source_enregistrees(utilisateur, plateforme)
    if urls:
        print()
        print(f"URLs {plateforme} enregistrees pour {nom_affiche(utilisateur)}:")
        for idx, saved_url in enumerate(urls[:10], 1):
            print(f"  {idx}. {saved_url}")
        print(f"  {len(urls[:10]) + 1}. Nouvelle URL")
        choix = demander_entier("\nChoisir URL: ", 1, len(urls[:10]) + 1)
        if choix <= len(urls[:10]):
            return urls[choix - 1]

    return input(f"URL source {plateforme}: ").strip()


# ============================================================
# Download
# ============================================================
def build_download_cmd(plateforme, urls_file, output_dir, result_file):
    template = str(output_dir / "%(title).80s_%(id).40s.%(ext)s")
    cmd = [
        *YT_DLP,
        "--ignore-config",
        "--batch-file",
        str(urls_file),
        "--output",
        template,
        "--print-to-file",
        "after_move:%(original_url)s|||%(filepath)s",
        str(result_file),
        "--newline",
        "--no-warnings",
        "--ignore-errors",
        "--continue",
        "--no-overwrites",
        "--trim-filenames",
        "140",
        "--retries",
        "3",
        "--fragment-retries",
        "3",
        "--extractor-retries",
        "3",
        "--file-access-retries",
        "3",
        "--retry-sleep",
        "exp=1:20",
        "--socket-timeout",
        "30",
    ]

    if os.name == "nt":
        cmd.append("--windows-filenames")
    if FFMPEG:
        cmd.extend(["--ffmpeg-location", FFMPEG, "--embed-metadata"])

    if plateforme == "youtube":
        if NODE_JS:
            cmd.extend(["--js-runtimes", "node"])
        if FFMPEG_OK and FORMAT_POLICY == FormatPolicy.BEST_QUALITY:
            cmd.extend(["--format", "bv*+ba/b", "--merge-output-format", "mkv", "--concurrent-fragments", "8"])
        elif FFMPEG_OK:
            cmd.extend([
                "--format",
                "bv*[height<=1080]+ba/b[height<=1080]/b",
                "--merge-output-format",
                "mp4",
                "--concurrent-fragments",
                "8",
            ])
        else:
            cmd.extend(["--format", "best[height<=1080]/best"])
    else:
        cmd.extend(["--format", "best", "--no-playlist"])

    if DELAI_ENTRE_TELECHARGEMENTS > 0:
        cmd.extend([
            "--sleep-interval",
            str(DELAI_ENTRE_TELECHARGEMENTS),
            "--max-sleep-interval",
            str(DELAI_ENTRE_TELECHARGEMENTS),
        ])

    ajouter_cookies(cmd, plateforme)
    return cmd


def dossier_sortie_selection(utilisateur, plateforme, selection):
    if plateforme == "youtube":
        content_type = selection[0].get("content_type", "videos") if selection else "videos"
        return DOSSIER_TELECHARGEMENTS / plateforme / utilisateur / content_type
    return DOSSIER_TELECHARGEMENTS / plateforme / utilisateur


def telecharger_selection_groupe(utilisateur, plateforme, selection):
    if not selection:
        print("Aucune selection.")
        return BatchDownloadResult()

    output_dir = dossier_sortie_selection(utilisateur, plateforme, selection)
    output_dir.mkdir(parents=True, exist_ok=True)
    item_results = []
    with JobWorkspace(DOSSIER_TEMP).managed() as workspace:
        media_directory = workspace.path / "media"
        media_directory.mkdir()
        urls_file = workspace.path / "urls.txt"
        result_file = workspace.path / "results.txt"
        download_urls = [item.get("download_url") or item["url"] for item in selection]
        url_to_original = {(item.get("download_url") or item["url"]): item["url"] for item in selection}
        urls_file.write_text("\n".join(download_urls) + "\n", encoding="utf-8")
        cmd = build_download_cmd(plateforme, urls_file, media_directory, result_file)
        print(f"\nTelechargement temporaire securise; destination finale: {output_dir}")
        print("Progression yt-dlp en direct:")
        code, stdout, stderr = executer_ytdlp_live(
            cmd,
            timeout=max(1200, len(selection) * 600),
        )
        if code != 0:
            message = message_erreur_plateforme(plateforme, stderr)
            print(message)
            log_erreur_utilisateur(utilisateur, plateforme, f"Telechargement echoue | {stderr}")

        downloaded = {}
        if result_file.exists():
            for line in result_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if "|||" not in line:
                    continue
                url, file_path = line.split("|||", 1)
                original_url = url_to_original.get(url.strip(), url.strip())
                downloaded[original_url] = Path(file_path.strip())

        for item in selection:
            source = downloaded.get(item["url"])
            if not source:
                classified = classify_downloader_error(stderr)
                status = DownloadStatus.AUTH_REQUIRED if classified.code == "authentication_required" else DownloadStatus.FAILED_FINAL
                item_results.append(DownloadItemResult(
                    item["url"], Platform(plateforme), status, error_code=classified.code, message=message_erreur_plateforme(plateforme, stderr)
                ))
                continue
            validation = validate_media(source)
            if not validation.valid:
                item_results.append(DownloadItemResult(
                    item["url"], Platform(plateforme), DownloadStatus.FAILED_FINAL, error_code="invalid_media", message=validation.reason
                ))
                continue
            destination = unique_destination(output_dir, source.name, item["url"])
            commit_media(source, destination)
            if enregistrer_telechargement(utilisateur, plateforme, item["url"], destination):
                enregistrer_position_smartmix(utilisateur, plateforme, item)
                item_results.append(DownloadItemResult(
                    item["url"], Platform(plateforme), DownloadStatus.SUCCESS, output_path=destination
                ))
            else:
                item_results.append(DownloadItemResult(
                    item["url"], Platform(plateforme), DownloadStatus.FAILED_FINAL, output_path=destination, error_code="state_update_failed", message="Media conserve; etat non confirme."
                ))

    batch = BatchDownloadResult(item_results)
    summary = batch.summary()
    print(f"Resultat: {summary['successful']} succes, {summary['failed']} echec(s), {summary['authentication_required']} authentification requise.")
    return batch


def telecharger_selection(utilisateur, plateforme, selection):
    if plateforme != "youtube":
        return telecharger_selection_groupe(utilisateur, plateforme, selection)

    groupes = {}
    for item in selection:
        groupes.setdefault(item.get("content_type", type_youtube_depuis_url(item["url"])), []).append(item)

    combined = BatchDownloadResult()
    for content_type in ["videos", "shorts"]:
        groupe = groupes.get(content_type, [])
        if not groupe:
            continue
        print(f"\n=== YouTube {content_type}: {len(groupe)} element(s) ===")
        combined.items.extend(telecharger_selection_groupe(utilisateur, plateforme, groupe).items)
    return combined


# ============================================================
# Menus
# ============================================================
def nouvelle_url():
    afficher_titre("NOUVELLE URL", "Collez une URL de chaine, profil, playlist, post, reel ou video.")
    utilisateur = choisir_ou_creer_utilisateur()
    if not utilisateur:
        pause()
        return

    url = input("URL YouTube / Instagram / TikTok: ").strip()
    plateforme = detecter_plateforme(url)
    if not plateforme:
        print("URL non reconnue.")
        pause()
        return

    verifier_cookies_plateforme(plateforme)
    type_contenu_youtube = choisir_type_contenu_youtube() if plateforme == "youtube" else "both"

    if plateforme == "youtube":
        print(f"\nScan {plateforme} en cours ({libelle_type_contenu_youtube(type_contenu_youtube)})...")
    else:
        print(f"\nScan {plateforme} en cours...")
    plateforme, videos = scanner_plateforme(url, utilisateur, type_contenu_youtube=type_contenu_youtube)
    if not plateforme:
        pause()
        return
    enregistrer_url_source(utilisateur, plateforme, url)

    print(f"\nUtilisateur: {nom_affiche(utilisateur)}")
    print(f"Plateforme: {plateforme}")
    afficher_resume_videos(plateforme, videos)
    for idx, video in enumerate(videos[:10], 1):
        prefix = f"[{video.get('content_type')}]" if plateforme == "youtube" else ""
        print(f"  {idx}. {prefix} {video['titre'][:90]}".strip())

    if not videos:
        pause()
        return

    qty = demander_entier(f"\nCombien telecharger? (0-{len(videos)}): ", 0, len(videos))
    selection = smartmix(utilisateur, plateforme, videos, qty)
    if not selection:
        pause()
        return

    if input("Telecharger maintenant? (o/n): ").strip().lower() == "o":
        telecharger_selection(utilisateur, plateforme, selection)
    pause()


def gerer_utilisateurs():
    while True:
        afficher_titre("GESTION UTILISATEURS")
        print("1. Lister")
        print("2. Ajouter")
        print("3. Supprimer")
        print("4. Retour")
        choix = input("\nVotre choix: ").strip()
        if choix == "1":
            users = lister_utilisateurs()
            if users:
                for user in users:
                    print(f"- {nom_affiche(user)}")
            else:
                print("Aucun utilisateur.")
            pause()
        elif choix == "2":
            nom = input("Nom utilisateur: ").strip()
            user = creer_utilisateur(nom)
            if user:
                print(f"Utilisateur {nom_affiche(user)} pret.")
            pause()
        elif choix == "3":
            supprimer_utilisateur()
        elif choix == "4":
            return
        else:
            print("Choix invalide.")
            pause()


def reprendre_telechargement():
    afficher_titre("REPRISE SMARTMIX", "Choisissez un utilisateur, une plateforme, puis une URL source.")
    users = lister_utilisateurs()
    if not users:
        print("Aucun utilisateur.")
        pause()
        return

    for idx, user in enumerate(users, 1):
        print(f"  {idx}. {nom_affiche(user)}")
    user_idx = demander_entier("\nUtilisateur: ", 1, len(users))
    utilisateur = users[user_idx - 1]

    for idx, plateforme in enumerate(PLATEFORMES, 1):
        print(f"  {idx}. {plateforme}")
    platform_idx = demander_entier("\nPlateforme: ", 1, len(PLATEFORMES))
    plateforme_attendue = PLATEFORMES[platform_idx - 1]

    url = demander_url_source(utilisateur, plateforme_attendue)
    plateforme = detecter_plateforme(url)
    if plateforme != plateforme_attendue:
        print("L'URL ne correspond pas a la plateforme choisie.")
        pause()
        return
    enregistrer_url_source(utilisateur, plateforme, url)

    verifier_cookies_plateforme(plateforme)
    type_contenu_youtube = choisir_type_contenu_youtube() if plateforme == "youtube" else "both"
    if plateforme == "youtube":
        print(f"\nScan {plateforme} en cours ({libelle_type_contenu_youtube(type_contenu_youtube)})...")
    else:
        print(f"\nScan {plateforme} en cours...")
    plateforme, videos = scanner_plateforme(url, utilisateur, type_contenu_youtube=type_contenu_youtube)
    afficher_resume_videos(plateforme, videos)
    if not videos:
        pause()
        return
    qty = demander_entier(f"Combien telecharger? (0-{len(videos)}): ", 0, len(videos))
    selection = smartmix(utilisateur, plateforme, videos, qty)
    if selection:
        telecharger_selection(utilisateur, plateforme, selection)
    pause()


def voir_logs():
    afficher_titre("LOGS")
    global_log = DOSSIER_LOGS / "error.log"
    if global_log.exists():
        lignes = global_log.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
        print("\n".join(lignes) if lignes else "Log vide.")
    else:
        print("Aucun log global.")
    pause()


def configurer_delai():
    global DELAI_ENTRE_TELECHARGEMENTS
    DELAI_ENTRE_TELECHARGEMENTS = demander_entier("Delai en secondes entre telechargements: ", 0, 3600)
    sauvegarder_config_application()
    print(f"Delai configure: {DELAI_ENTRE_TELECHARGEMENTS}s")
    pause()


def mettre_a_jour_yt_dlp():
    afficher_titre("MISE A JOUR YT-DLP", "Mise a jour controlee du paquet dans l'environnement Python actif.")
    if input("Telecharger et installer la version recente de yt-dlp? (o/n): ").strip().lower() != "o":
        print("Mise a jour annulee.")
        pause()
        return
    code, stdout, stderr = executer_commande_live(
        [sys.executable, "-m", "pip", "install", "--upgrade", "--pre", "yt-dlp[default]"],
        timeout=600,
    )
    if code == 0:
        initialiser_application()
        version_code, version, version_error = executer_commande([*YT_DLP, "--version"], timeout=30)
        if version_code == 0:
            print(f"yt-dlp est pret: {version.strip()}")
        else:
            print("Mise a jour terminee, mais la version n'a pas pu etre relue.")
            log_erreur_global(f"Version yt-dlp illisible apres mise a jour: {version_error}")
    else:
        print("La mise a jour a echoue. Verifiez la connexion Internet et reessayez.")
        log_erreur_global(f"Mise a jour yt-dlp echouee: {stderr}")
    pause()


def menu_principal():
    initialiser_application()
    charger_config_application()
    charger_config_cookies()
    while True:
        afficher_titre("SMART DOWNLOADER", "YouTube / Instagram / TikTok")
        print(f"Projet : {ROOT}")
        print(f"yt-dlp : {' '.join(YT_DLP)}")
        print(f"gallery-dl: {' '.join(GALLERY_DL) if GALLERY_DL else 'non - fallback Instagram/TikTok desactive'}")
        print(f"FFmpeg : {FFMPEG or 'non - YouTube utilisera best sans fusion'}")
        print(f"JavaScript: {NODE_JS or 'non - support YouTube limite'}")
        print(f"Cookies: {description_cookies()}")
        print(f"Delai  : {DELAI_ENTRE_TELECHARGEMENTS}s")
        print(f"Formats: {FORMAT_POLICY.value} (configurable dans donnees/application_config.json)")
        print(f"Profils: {len(lister_utilisateurs())}")
        print()
        print("Actions")
        print("-" * 64)
        print("1. Scanner une nouvelle URL")
        print("2. Reprendre avec SmartMix")
        print("3. Gerer les utilisateurs")
        print("4. Connexion / cookies")
        print("5. Voir les logs")
        print("6. Delai entre telechargements")
        print("7. Mettre a jour yt-dlp nightly")
        print("8. Quitter")
        print()
        choix = input("\nVotre choix: ").strip()
        if choix == "1":
            nouvelle_url()
        elif choix == "2":
            reprendre_telechargement()
        elif choix == "3":
            gerer_utilisateurs()
        elif choix == "4":
            menu_cookies()
        elif choix == "5":
            voir_logs()
        elif choix == "6":
            configurer_delai()
        elif choix == "7":
            mettre_a_jour_yt_dlp()
        elif choix == "8":
            print("Au revoir.")
            break
        else:
            print("Choix invalide.")
            pause()


def run_application():
    try:
        menu_principal()
        return 0
    except KeyboardInterrupt:
        print("\nInterruption par l'utilisateur.")
        return 130
    except AppError as exc:
        print(f"Erreur attendue [{exc.code}]: {exc}")
        log_erreur_global(f"error_class={exc.__class__.__name__} code={exc.code} message={exc}")
        return 1
    except Exception as exc:
        message = f"Erreur inattendue: {exc}"
        print(message)
        log_erreur_global(f"{message}\n{traceback.format_exc()}")
        return 1


if __name__ == "__main__":
    sys.exit(run_application())


