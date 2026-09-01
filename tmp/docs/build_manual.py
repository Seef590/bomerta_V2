from pathlib import Path
import html
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[2]
DOCX_PATH = ROOT / "output" / "documents" / "Cours_Complet_Smart_Downloader.docx"
PDF_PATH = ROOT / "output" / "pdf" / "Cours_Complet_Smart_Downloader.pdf"

NAVY = "203748"
BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
GOLD = "9A6A00"
MUTED = "5B6573"
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
PALE_GOLD = "FFF7DD"
PALE_RED = "FCE8E6"
GREEN = "2E6B4F"
WHITE = "FFFFFF"
BLACK = "111111"


def B(kind, *args):
    return (kind, *args)


def blocks():
    data = []
    data += [
        B("cover"),
        B("h1", "Plan du cours"),
        B("p", "Ce manuel est un cours pratique et technique consacré à <b>Smart Downloader 2.0</b>. Il explique ce que fait l'application, comment Python et l'environnement virtuel fonctionnent, pourquoi chaque dépendance est nécessaire, comment les modules coopèrent et comment tester ou maintenir le projet sur Windows."),
        B("callout", "Objectif pédagogique", "À la fin du cours, vous saurez installer le projet, lire son architecture, suivre un téléchargement de bout en bout, distinguer les erreurs, utiliser une session navigateur locale sans exposer les cookies, diagnostiquer l'environnement et étendre le code sans casser les données.", "info"),
        B("numbered", [
            "Comprendre le rôle de Python, du venv et de pip.",
            "Comprendre yt-dlp, gallery-dl, FFmpeg, FFprobe et Node.js.",
            "Lire l'architecture et les principaux modules du projet.",
            "Suivre les flux de scan, SmartMix, téléchargement, validation et stockage.",
            "Utiliser les modes public et authentifié en respectant la sécurité.",
            "Exécuter les tests, le health check, la réconciliation et les opérations dry-run.",
            "Diagnostiquer les pannes fréquentes et développer une nouvelle fonctionnalité proprement.",
        ]),
        B("h2", "Sommaire"),
        B("bullets", [
            "Chapitre 1 - Vue générale et limites d'utilisation",
            "Chapitre 2 - Python, PowerShell, venv et pip",
            "Chapitre 3 - Dépendances et outils externes",
            "Chapitre 4 - Architecture du projet",
            "Chapitre 5 - Configuration, données et fichiers",
            "Chapitre 6 - URLs, plateformes et authentification",
            "Chapitre 7 - Moteur de scan et SmartMix",
            "Chapitre 8 - Pipeline de téléchargement",
            "Chapitre 9 - Fiabilité, sécurité et récupération",
            "Chapitre 10 - CLI, installation et utilisation quotidienne",
            "Chapitre 11 - Tests et validation",
            "Chapitre 12 - Référence des modules et fonctions",
            "Chapitre 13 - Dépannage",
            "Chapitre 14 - Maintenance et développement futur",
            "Annexes - Commandes, statuts et glossaire",
        ]),
    ]

    data += [
        B("h1", "1. Vue générale et limites d'utilisation"),
        B("h2", "1.1 Finalité de l'application"),
        B("p", "Smart Downloader est une application locale Windows qui aide un utilisateur à analyser une URL YouTube, Instagram ou TikTok, sélectionner des éléments, télécharger les médias accessibles, valider les fichiers produits et mémoriser l'historique pour éviter les doublons. L'interface principale reste une interface texte afin de conserver le flux de travail historique."),
        B("p", "Le projet n'est pas un service distant. Les commandes sont exécutées sur la machine du développeur, les médias restent dans le dossier de sortie choisi et l'authentification éventuelle utilise uniquement les mécanismes supportés par les téléchargeurs."),
        B("h2", "1.2 Ce que le script ne doit jamais faire"),
        B("bullets", [
            "Il ne doit pas extraire, déchiffrer, imprimer ou envoyer des cookies bruts.",
            "Il ne doit pas contourner un contrôle d'accès, un chiffrement ou une protection de plateforme.",
            "Il ne doit pas considérer qu'un fichier présent est forcément un média valide.",
            "Il ne doit pas supprimer automatiquement les profils, téléchargements ou états historiques.",
            "Il ne doit pas utiliser <code>shell=True</code> ni construire des commandes à partir d'une chaîne non contrôlée.",
            "Il ne doit pas retenter indéfiniment une opération qui échoue.",
        ]),
        B("callout", "Responsabilité", "Utilisez uniquement des URLs et des contenus auxquels vous avez légalement accès. Respectez les droits d'auteur, la vie privée et les conditions des plateformes.", "warning"),
        B("h2", "1.3 Flux général"),
        B("code", "DÉMARRAGE\n  -> détection du projet et de l'environnement\n  -> validation des dépendances\n  -> chargement de la configuration locale\n  -> sélection du mode public ou authentifié\n  -> validation et classification de l'URL\n  -> scan de la plateforme\n  -> sélection SmartMix\n  -> création d'un job UUID\n  -> téléchargement dans temp/jobs/<uuid>\n  -> validation média et FFprobe si disponible\n  -> déplacement final non destructif\n  -> mise à jour atomique de l'état\n  -> résumé structuré et nettoyage"),
        B("h2", "1.4 Résultat attendu"),
        B("p", "Une exécution réussie produit un ou plusieurs fichiers média dans <code>telechargements/&lt;plateforme&gt;/&lt;utilisateur&gt;</code>, un résultat structuré indiquant les succès et échecs, et une mise à jour cohérente des JSON de l'utilisateur. En cas d'échec, le média incomplet ne devient pas un succès et l'erreur est classée avec une action recommandée."),
    ]

    data += [
        B("h1", "2. Python, PowerShell, venv et pip"),
        B("h2", "2.1 Le rôle de Python"),
        B("p", "Python est l'interpréteur qui lit les fichiers <code>.py</code> et exécute les instructions. Le projet demande Python 3.10 ou plus récent. Le fichier <code>main.py</code> est l'entrée moderne; <code>YouTube_Smart_Downloader.py</code> contient l'interface et le métier historique maintenu pour compatibilité."),
        B("h2", "2.2 Pourquoi PowerShell exige .\\"),
        B("p", "PowerShell ne cherche pas automatiquement les programmes dans le dossier courant. Une commande locale doit commencer par <code>.\\</code>. C'est pourquoi <code>INSTALLER_DEPENDANCES.bat</code> seul est refusé alors que <code>.\\INSTALLER_DEPENDANCES.bat</code> fonctionne."),
        B("code", "cd C:\\Users\\seef7\\OneDrive\\Desktop\\yout\n.\\INSTALLER_DEPENDANCES.bat\n.\\LANCER.bat"),
        B("h2", "2.3 L'environnement virtuel venv"),
        B("p", "Un environnement virtuel est une installation Python isolée dans le dossier <code>venv</code>. Elle possède son propre interpréteur et ses propres paquets. Cette isolation empêche qu'une mise à jour globale de Python ou d'un paquet d'un autre projet casse Smart Downloader."),
        B("table", ["Élément", "Rôle"], [
            ["venv\\Scripts\\python.exe", "Interpréteur Python du projet"],
            ["venv\\Scripts\\pip.exe", "Gestionnaire de paquets attaché au venv"],
            ["venv\\Lib\\site-packages", "Bibliothèques installées pour ce projet"],
            ["Activate.ps1", "Ajoute temporairement le venv au PATH de la session PowerShell"],
        ], [1.9, 4.6]),
        B("p", "L'activation est pratique mais non obligatoire. Les commandes du manuel utilisent souvent le chemin complet <code>.\\venv\\Scripts\\python.exe</code>, ce qui garantit que le bon Python est utilisé."),
        B("h2", "2.4 pip et les fichiers de dépendances"),
        B("p", "<code>pip</code> télécharge et installe les paquets Python. Le projet sépare les dépendances directes, les outils de développement et le verrouillage reproductible."),
        B("table", ["Fichier", "Contenu et usage"], [
            ["requirements.txt", "Dépendances directes de l'application: gallery-dl et yt-dlp"],
            ["requirements-dev.txt", "Dépendances d'application plus pytest pour les tests"],
            ["requirements.lock.txt", "Versions exactes des dépendances directes et transitives"],
            ["pyproject.toml", "Métadonnées du projet, Python minimal et configuration pytest"],
        ], [1.9, 4.6]),
        B("h2", "2.5 Fonctionnement de l'installateur"),
        B("numbered", [
            "Vérifier que la commande Python existe.",
            "Vérifier que la version est au moins Python 3.10.",
            "Demander l'autorisation avant de télécharger des paquets.",
            "Créer le venv uniquement s'il n'existe pas.",
            "Mettre pip à jour, puis installer <code>requirements.lock.txt</code>.",
            "Exécuter automatiquement le health check.",
        ]),
        B("callout", "Correction importante", "Le batch a été corrigé pour ne plus confondre le code de réponse O du programme choice avec une erreur de création du venv. L'installateur a ensuite été exécuté avec succès.", "success"),
    ]

    data += [
        B("h1", "3. Dépendances et outils externes"),
        B("h2", "3.1 Vue d'ensemble"),
        B("table", ["Outil", "Nécessité", "Pourquoi il est utilisé"], [
            ["yt-dlp 2026.07.04", "Obligatoire", "Extraction, scan et téléchargement principal"],
            ["gallery-dl 1.32.9", "Recommandé", "Moteur complémentaire Instagram/TikTok"],
            ["FFmpeg 8.0.1", "Recommandé", "Fusion audio/vidéo, métadonnées et conteneurs"],
            ["FFprobe 8.0.1", "Recommandé", "Validation forte d'un média final"],
            ["Node.js 24.13.0", "Recommandé", "Runtime JavaScript moderne pour certains extracteurs YouTube"],
            ["pytest 9.1.1", "Développement", "Exécution des tests automatiques"],
        ], [1.55, 1.2, 3.75]),
        B("h2", "3.2 yt-dlp"),
        B("p", "yt-dlp est le moteur principal. Il connaît les extracteurs des plateformes, découvre les formats, télécharge les fragments et lance FFmpeg lorsque des flux doivent être fusionnés. Le projet préfère <code>sys.executable -m yt_dlp</code>: le même interpréteur Python exécute le paquet installé dans le venv. Le fichier local <code>yt-dlp.exe</code> n'est qu'un secours de compatibilité."),
        B("p", "La classe <code>YtDlpClient</code> centralise la résolution de la commande, les arguments, le répertoire de travail, les timeouts, le streaming, la classification des erreurs et les retries transitoires. Cette frontière évite que cinq zones du programme exécutent yt-dlp de façon différente."),
        B("h3", "Options importantes utilisées"),
        B("table", ["Option", "Effet"], [
            ["--ignore-config", "Ignore une configuration globale imprévisible de l'utilisateur"],
            ["--batch-file", "Lit une liste d'URLs isolée dans le job"],
            ["--print-to-file after_move", "Enregistre le chemin réellement produit après traitement"],
            ["--windows-filenames", "Évite les caractères interdits par Windows"],
            ["--trim-filenames 140", "Réduit le risque de chemin trop long"],
            ["--socket-timeout 30", "Empêche une attente réseau illimitée"],
            ["--retries 3", "Limite les nouvelles tentatives"],
            ["--cookies-from-browser", "Utilise une session locale explicitement choisie"],
        ], [2.25, 4.25]),
        B("h2", "3.3 gallery-dl"),
        B("p", "gallery-dl sert de moteur de scan complémentaire pour Instagram et TikTok. Le client <code>GalleryDlClient</code> l'isole du reste de l'application et convertit ses échecs vers la même hiérarchie d'erreurs que yt-dlp. Il produit des lignes JSON que le script transforme en objets vidéo normalisés."),
        B("h2", "3.4 FFmpeg et FFprobe"),
        B("p", "Une vidéo haute qualité et sa piste audio peuvent être fournies séparément par une plateforme. FFmpeg assemble ces flux dans un conteneur final. Il peut également intégrer des métadonnées. FFprobe inspecte le fichier final sans le modifier et confirme qu'il contient un format lisible. Sans FFmpeg, le projet utilise un format unique disponible, souvent de qualité moindre. Sans FFprobe, la validation reste limitée à l'existence, la taille et l'extension."),
        B("callout", "Conteneur et codec", "Un fichier .mp4 est un conteneur; il ne garantit pas à lui seul que la vidéo est H.264 ou que l'audio est AAC. La politique mp4_compatible recherche surtout une compatibilité pratique, pas une preuve absolue de codec.", "info"),
        B("h2", "3.5 Node.js"),
        B("p", "Certaines pages YouTube utilisent du JavaScript récent pour calculer des informations nécessaires à l'extraction. Le script ajoute <code>--js-runtimes node</code> lorsque Node est disponible. Node n'est pas utilisé pour l'interface Python; il sert uniquement de runtime auxiliaire à l'extracteur."),
        B("h2", "3.6 Bibliothèque standard Python"),
        B("bullets", [
            "<code>pathlib</code>: chemins Windows sûrs et lisibles.",
            "<code>subprocess</code>: lancement sans shell des outils externes.",
            "<code>json</code>: configuration et état persistant.",
            "<code>logging</code>: journaux avec rotation et expurgation.",
            "<code>threading</code> et <code>queue</code>: lecture non bloquante de la sortie d'un processus.",
            "<code>uuid</code>: identifiant unique par job et fichier temporaire.",
            "<code>hashlib</code>: clés stables et résolution des collisions de noms.",
            "<code>shutil</code> et <code>os.replace</code>: copies, archives et commits atomiques.",
        ]),
    ]

    data += [
        B("h1", "4. Architecture du projet"),
        B("h2", "4.1 Arborescence active"),
        B("code", "main.py                         Entrée CLI et maintenance\napp/\n  auth.py                      Profil navigateur explicite\n  config.py                    Configuration et chemins\n  dependencies.py              Résolution des outils\n  downloader.py                Jobs temporaires et commit média\n  exceptions.py                Erreurs métier typées\n  gallery_client.py            Client gallery-dl\n  healthcheck.py               Diagnostic lecture seule\n  logging_utils.py             Logs rotatifs et expurgés\n  media.py                     Validation des fichiers\n  models.py                    Enums et dataclasses\n  process_runner.py            Processus, timeouts et arbre Windows\n  retry.py                     Backoff borné\n  service.py                   Cycle de vie d'un DownloadJob\n  storage.py                   JSON, schéma, migration, réconciliation\n  url_parser.py                Classification stricte des URLs\n  ytdlp_client.py              Client yt-dlp central\nYouTube_Smart_Downloader.py     Interface et métier historique\ntests/                          Suite pytest\ndonnees/                        États utilisateur\ntelechargements/                Médias finaux\nlogs/                           Logs expurgés\ntemp/                           Jobs temporaires"),
        B("h2", "4.2 Séparation en couches"),
        B("table", ["Couche", "Responsabilité", "Exemples"], [
            ["Entrée", "Analyser la commande et démarrer l'opération", "main.py, LANCER.bat"],
            ["Interface", "Questions, menus et affichage", "YouTube_Smart_Downloader.py"],
            ["Services", "Orchestrer une opération métier", "service.py, downloader.py"],
            ["Clients", "Parler aux outils externes", "ytdlp_client.py, gallery_client.py"],
            ["Domaine", "Modèles, statuts et erreurs", "models.py, exceptions.py"],
            ["Infrastructure", "Processus, fichiers, logs, dépendances", "storage.py, process_runner.py"],
        ], [1.05, 2.55, 2.9]),
        B("h2", "4.3 Pourquoi conserver le script historique"),
        B("p", "Le fichier historique contient des workflows déjà utilisés: création d'utilisateurs, scan, SmartMix, menus et regroupement YouTube vidéos/shorts. Le réécrire complètement aurait augmenté le risque de régression. La stratégie choisie extrait les responsabilités dangereuses ou réutilisables vers <code>app/</code> tout en conservant l'interface familière."),
        B("h2", "4.4 Import sans effet de bord"),
        B("p", "Importer un module pour le tester ne doit pas créer de dossier, exécuter yt-dlp, lancer une migration ou contacter Internet. L'initialisation se trouve maintenant dans <code>initialiser_application()</code> et n'est appelée que lorsque l'application démarre réellement."),
        B("code", "# Ceci doit être sûr et silencieux\nimport YouTube_Smart_Downloader\n\n# Le démarrage réel passe par main.py\npython main.py"),
    ]

    data += [
        B("h1", "5. Configuration, données et fichiers"),
        B("h2", "5.1 AppPaths et destination configurable"),
        B("p", "<code>AppPaths.from_root()</code> calcule les dossiers du projet. Par défaut, les médias vont dans <code>telechargements</code>. La variable d'environnement <code>SMART_DOWNLOADER_DOWNLOAD_DIR</code> permet de placer les gros fichiers sur un autre disque ou hors de OneDrive."),
        B("code", "$env:SMART_DOWNLOADER_DOWNLOAD_DIR = 'D:\\Videos\\SmartDownloader'\n.\\venv\\Scripts\\python.exe .\\main.py"),
        B("h2", "5.2 Configuration d'application"),
        B("p", "Le fichier local <code>donnees/application_config.json</code> contient uniquement des préférences non secrètes. Il est ignoré par Git car chaque machine peut avoir ses propres choix."),
        B("code", "{\n  \"delai_entre_telechargements\": 3,\n  \"format_policy\": \"mp4_compatible\"\n}"),
        B("table", ["Politique", "Comportement"], [
            ["mp4_compatible", "Comportement historique: jusqu'à 1080p, fusion MP4 si possible"],
            ["best_quality", "Meilleurs flux disponibles, fusion MKV si FFmpeg est disponible"],
            ["audio_only", "Prévu dans le modèle pour une extension audio dédiée"],
        ], [1.7, 4.8]),
        B("h2", "5.3 État utilisateur"),
        B("p", "Chaque utilisateur possède des fichiers <code>etat_youtube.json</code>, <code>etat_instagram.json</code>, <code>etat_tiktok.json</code> et <code>telecharges.json</code>. Le schéma v2 mémorise les URLs téléchargées, les URLs sources, les positions SmartMix et les dates de dernière activité."),
        B("code", "{\n  \"schema_version\": 2,\n  \"derniere_url\": null,\n  \"source_urls\": [],\n  \"urls_telechargees\": [],\n  \"smartmix_positions\": {},\n  \"date_dernier\": null\n}"),
        B("h2", "5.4 Écriture atomique"),
        B("p", "<code>JsonRepository.write()</code> écrit d'abord un fichier temporaire unique, vide les buffers avec <code>flush</code>, demande au système de synchroniser avec <code>fsync</code>, crée une sauvegarde si nécessaire, puis remplace la cible avec <code>os.replace</code>. Un crash avant le remplacement ne transforme donc pas le JSON final en fichier à moitié écrit."),
        B("h2", "5.5 Transactions et réconciliation"),
        B("p", "L'enregistrement d'un téléchargement touche le registre global de l'utilisateur et l'état de la plateforme. Un journal <code>pending_transaction.json</code> signale une interruption entre ces commits. La commande de réconciliation détecte JSON corrompus, médias manquants, médias orphelins, fichiers partiels, anciens schémas et transactions incomplètes sans rien supprimer."),
        B("code", ".\\venv\\Scripts\\python.exe .\\main.py --reconcile-state"),
        B("callout", "État actuel de cette machine", "Le dernier diagnostic a signalé 59 états d'ancien schéma et 91 références historiques vers des médias absents, soit 150 avertissements et aucune erreur JSON. Ces avertissements ne doivent pas être corrigés automatiquement.", "warning"),
    ]

    data += [
        B("h1", "6. URLs, plateformes et authentification"),
        B("h2", "6.1 Validation stricte des URLs"),
        B("p", "Le parseur accepte uniquement <code>http://</code> et <code>https://</code>. Il vérifie le véritable nom d'hôte au lieu de chercher un mot dans la chaîne. Ainsi, <code>youtube.com.evil.test</code> est rejeté. Une URL sans schéma est également rejetée afin d'éviter les interprétations ambiguës."),
        B("table", ["Plateforme", "Types reconnus"], [
            ["YouTube", "watch, youtu.be, shorts, live, embed, playlist, @handle, channel, c, user"],
            ["Instagram", "reel/reels, publication p/tv, story, profil"],
            ["TikTok", "@profil/video/id, profil, redirections vm.tiktok.com et vt.tiktok.com"],
        ], [1.35, 5.15]),
        B("h2", "6.2 ParsedURL"),
        B("p", "Le résultat du parseur est un objet <code>ParsedURL</code> contenant l'URL originale, l'URL canonique, la plateforme, le type et l'identifiant. Les fonctions suivantes n'ont donc plus besoin de refaire une détection fragile."),
        B("h2", "6.3 Modes d'authentification"),
        B("table", ["Mode", "Sens"], [
            ["PUBLIC", "Aucune session navigateur utilisée"],
            ["AUTHENTICATED", "Profil navigateur explicitement sélectionné"],
            ["AUTH_REQUIRED", "Le contenu demande une authentification"],
            ["AUTH_FAILED", "Le profil local n'a pas pu être utilisé"],
            ["PLATFORM_BLOCKED", "La plateforme bloque ou demande un contrôle"],
            ["RATE_LIMITED", "Trop de requêtes; attente nécessaire"],
        ], [1.7, 4.8]),
        B("h2", "6.4 BrowserAuthConfig"),
        B("p", "La configuration contient seulement le navigateur et le nom du profil, par exemple <code>BrowserAuthConfig(browser='chrome', profile='Profile 1')</code>. Le script transmet <code>--cookies-from-browser chrome:Profile 1</code> au téléchargeur. Il ne copie pas la base de cookies, ne déchiffre pas les secrets et ne journalise pas leur contenu."),
        B("bullets", [
            "Chrome, Edge, Brave, Firefox, Chromium, Opera et Vivaldi sont validés par le module.",
            "Le profil doit être renseigné explicitement; aucun profil alternatif n'est deviné.",
            "Les caractères de chemin et le caractère deux-points sont refusés dans le nom du profil.",
            "Un échec authentifié ne provoque jamais un nouvel essai public silencieux.",
            "Les anciens fichiers cookies.txt restent une compatibilité avancée, mais ne doivent jamais être placés dans OneDrive ou Git.",
        ]),
        B("h3", "Trouver le nom d'un profil"),
        B("p", "Pour Chrome, Edge et Brave, les noms fréquents sont <code>Default</code>, <code>Profile 1</code>, <code>Profile 2</code>. Pour Firefox, ouvrez <code>about:profiles</code> et utilisez le nom du profil, sans copier de cookie ni de mot de passe."),
    ]

    data += [
        B("h1", "7. Moteur de scan et SmartMix"),
        B("h2", "7.1 Scan YouTube"),
        B("p", "Pour une URL de chaîne, <code>youtube_scan_targets()</code> produit explicitement les cibles <code>/videos</code> et/ou <code>/shorts</code>. Pour une vidéo individuelle, un live, un embed ou une playlist, aucune section n'est ajoutée. Le scan utilise <code>--flat-playlist</code> et une impression JSON légère afin de récupérer titre et URL sans télécharger le média."),
        B("h2", "7.2 Scan Instagram et TikTok"),
        B("p", "Le programme tente d'abord yt-dlp. Si les données ne sont pas suffisantes et que gallery-dl est disponible, <code>scanner_gallery_dl()</code> lit les lignes JSON de gallery-dl et normalise les champs <code>titre</code>, <code>url</code>, <code>download_url</code> et <code>source_url</code>. La session locale choisie est transmise de manière cohérente."),
        B("h2", "7.3 Normalisation et déduplication"),
        B("p", "Les extracteurs peuvent retourner un identifiant, une URL relative ou une URL média directe. <code>normaliser_url_scan()</code> reconstruit une URL de contenu lorsque c'est nécessaire. Un ensemble <code>seen</code> évite qu'un même élément apparaisse plusieurs fois dans la sélection."),
        B("h2", "7.4 SmartMix"),
        B("p", "SmartMix choisit les prochains éléments non téléchargés en tenant compte de la source et du type de contenu. Les positions sont mémorisées séparément pour les vidéos longues et les shorts afin qu'une reprise ne recommence pas toujours au début du fil."),
        B("code", "source URL + type de contenu\n  -> clé SmartMix stable\n  -> dernière position connue\n  -> filtrage des URLs déjà téléchargées\n  -> sélection de N éléments\n  -> mise à jour de la position seulement après succès confirmé"),
        B("callout", "Principe important", "Une URL n'entre dans l'historique des succès qu'après création et validation du média final. Un résultat de scan ou un fichier .part ne suffit jamais.", "success"),
    ]

    data += [
        B("h1", "8. Pipeline de téléchargement"),
        B("h2", "8.1 DownloadJob et cycle de vie"),
        B("p", "Un <code>DownloadJob</code> porte un identifiant UUID, l'utilisateur, la plateforme, la source, le mode d'authentification, le dossier temporaire, la date et le statut. <code>DownloadService</code> fait évoluer ce statut de manière explicite."),
        B("code", "CREATED -> VALIDATED -> SCANNING -> READY\n        -> DOWNLOADING -> VALIDATING -> COMMITTING -> COMPLETED\n\nÉchecs: FAILED_RETRYABLE | FAILED_FINAL | INTERRUPTED"),
        B("h2", "8.2 Isolation temporaire"),
        B("p", "Chaque groupe de téléchargement crée <code>temp/jobs/&lt;uuid&gt;</code>. Le fichier d'URLs, le fichier de résultats et les médias intermédiaires appartiennent uniquement à ce job. Un bloc <code>try/finally</code> garantit le nettoyage après succès, exception ou interruption."),
        B("h2", "8.3 Construction de la commande"),
        B("p", "<code>build_download_cmd()</code> ajoute les options communes, la politique de format, FFmpeg, Node, le délai et l'authentification. Les arguments sont transmis comme une liste au processus; aucune chaîne n'est interprétée par un shell."),
        B("h2", "8.4 Politique de format"),
        B("p", "En mode <code>mp4_compatible</code>, YouTube demande une vidéo jusqu'à 1080p et une piste audio, puis FFmpeg fusionne en MP4. Sans FFmpeg, yt-dlp choisit un format unique. Les autres plateformes utilisent le meilleur format non-playlist. En mode <code>best_quality</code>, la fusion MKV permet de conserver davantage de combinaisons de codecs."),
        B("h2", "8.5 Validation média"),
        B("numbered", [
            "Vérifier que le chemin existe et représente un fichier.",
            "Refuser les suffixes <code>.part</code>, <code>.ytdl</code>, <code>.tmp</code> et <code>.temp</code>.",
            "Refuser une extension qui n'est pas une extension média attendue.",
            "Refuser une taille nulle.",
            "Si FFprobe est disponible, demander une durée lisible et un code retour nul.",
        ]),
        B("h2", "8.6 Commit final et collisions"),
        B("p", "<code>unique_destination()</code> conserve le nom normal lorsque la cible n'existe pas. En cas de collision, il ajoute un hash stable de l'URL puis, si nécessaire, un compteur. Aucun média existant n'est écrasé. <code>commit_media()</code> utilise un renommage sur le même disque ou une copie vers un temporaire suivie d'un remplacement atomique si la destination se trouve sur un autre volume."),
        B("h2", "8.7 Résultat structuré"),
        B("p", "Chaque élément retourne un <code>DownloadItemResult</code> avec URL, plateforme, statut, chemin, code d'erreur, message et nombre de retries. <code>BatchDownloadResult.summary()</code> calcule le nombre demandé, réussi, ignoré, échoué et nécessitant une authentification."),
    ]

    data += [
        B("h1", "9. Fiabilité, sécurité et récupération"),
        B("h2", "9.1 Hiérarchie d'erreurs"),
        B("code", "AppError\n  ConfigurationError\n  DependencyMissing\n  InvalidURL -> UnsupportedPlatform\n  DownloadError\n    AuthenticationRequired / AuthenticationFailed\n    VideoUnavailable / GeoRestricted / PlatformBlocked\n    RateLimited / NetworkError / DownloadFailed\n  FilesystemError\n    PermissionDenied / DiskFull / InvalidMedia / StateCorruption"),
        B("p", "<code>classify_downloader_error()</code> centralise l'analyse du message externe. Les codes 429, 5xx, timeout, DNS et SSL deviennent des erreurs réseau ou de limitation; les vidéos privées, supprimées, géobloquées ou les sessions invalides restent distinctes."),
        B("h2", "9.2 RetryPolicy"),
        B("p", "Seules les erreurs marquées <code>retryable=True</code> sont retentées. La politique par défaut autorise trois essais avec backoff exponentiel et jitter. Une URL invalide, une dépendance absente, une authentification requise ou une permission refusée échoue immédiatement."),
        B("code", "essai 1 -> délai environ 1 seconde\nessai 2 -> délai environ 2 secondes\nessai 3 -> erreur finale documentée"),
        B("h2", "9.3 ProcessRunner et enfants Windows"),
        B("p", "<code>ProcessRunner</code> démarre les commandes avec <code>CREATE_NEW_PROCESS_GROUP</code>. En cas de timeout, il envoie un signal de groupe puis utilise <code>taskkill /T /F</code> afin de supprimer l'arbre, y compris FFmpeg. Le test de régression vérifie qu'un processus enfant ne survit pas pour écrire un fichier après le timeout."),
        B("h2", "9.4 Logs sécurisés"),
        B("p", "<code>logging_utils.py</code> utilise <code>RotatingFileHandler</code>. Les requêtes d'URL, URLs signées de CDN, jetons, cookies, en-têtes Authorization et chemins de fichiers cookies sont expurgés avant écriture. Les logs utiles conservent l'opération, la plateforme, la classe d'erreur et le contexte non secret."),
        B("h2", "9.5 Migration et reset"),
        B("bullets", [
            "<code>--migrate-state</code> affiche le plan sans modifier les données.",
            "<code>--migrate-state --apply</code> exige le mot MIGRER et crée un backup horodaté.",
            "<code>reset --dry-run</code> montre seulement les logs et temporaires concernés.",
            "<code>reset --apply</code> exige le mot ARCHIVER et déplace les fichiers dans une archive.",
            "La suppression d'un utilisateur depuis le menu est remplacée par un archivage réversible.",
            "Les téléchargements utilisateur ne sont jamais supprimés par défaut.",
        ]),
        B("h2", "9.6 .gitignore"),
        B("p", "Le fichier <code>.gitignore</code> exclut venv, caches Python, logs, temp, téléchargements, archives, backups de données, configuration locale et fichiers cookies. Il réduit le risque d'envoyer accidentellement des secrets ou plusieurs gigaoctets de médias dans Git."),
    ]

    data += [
        B("h1", "10. CLI, installation et utilisation quotidienne"),
        B("h2", "10.1 Première installation"),
        B("code", "cd C:\\Users\\seef7\\OneDrive\\Desktop\\yout\n.\\INSTALLER_DEPENDANCES.bat"),
        B("p", "Répondez <code>O</code>. L'installateur crée ou réutilise le venv, installe les versions verrouillées et affiche le health check. Si PowerShell bloque un script <code>.ps1</code>, l'activation du venv n'est pas nécessaire pour utiliser les commandes avec chemin complet."),
        B("h2", "10.2 Health check"),
        B("code", ".\\venv\\Scripts\\python.exe .\\main.py --health-check"),
        B("p", "Les lignes <code>[OK]</code> confirment Python, venv, imports, configuration, outils, permissions, disque et LongPaths. Les lignes <code>[WARNING]</code> décrivent une limitation non fatale. Une ligne <code>[ERROR]</code> doit être corrigée avant un téléchargement."),
        B("h2", "10.3 Lancement"),
        B("code", ".\\LANCER.bat\n# ou\n.\\venv\\Scripts\\python.exe .\\main.py"),
        B("h2", "10.4 Test public manuel"),
        B("numbered", [
            "Dans Connexion / cookies, choisir Mode public.",
            "Choisir Scanner une nouvelle URL.",
            "Créer ou sélectionner un utilisateur.",
            "Coller une URL publique autorisée avec https://.",
            "Pour YouTube, choisir vidéos, shorts ou les deux.",
            "Télécharger un seul élément pour le premier test.",
            "Vérifier le résumé et le fichier non vide dans telechargements.",
        ]),
        B("h2", "10.5 Test authentifié manuel"),
        B("numbered", [
            "Se connecter normalement à la plateforme dans le navigateur local.",
            "Choisir Connexion / cookies puis le navigateur exact.",
            "Saisir le profil exact, par exemple Default ou Profile 1.",
            "Fermer le navigateur si sa base locale est verrouillée.",
            "Relancer une URL à laquelle ce compte est autorisé à accéder.",
            "Vérifier qu'un échec d'authentification ne déclenche pas un téléchargement public automatique.",
        ]),
        B("h2", "10.6 Commandes de maintenance"),
        B("code", ".\\venv\\Scripts\\python.exe .\\main.py --reconcile-state\n.\\venv\\Scripts\\python.exe .\\main.py --migrate-state\n.\\venv\\Scripts\\python.exe .\\main.py reset --dry-run\nGet-Content .\\logs\\application.log -Tail 50"),
    ]

    data += [
        B("h1", "11. Tests et validation"),
        B("h2", "11.1 Pourquoi les tests sont indispensables"),
        B("p", "Le projet combine réseau, processus, fichiers, Unicode, Windows et données persistantes. Un changement apparemment simple peut laisser un processus FFmpeg, écraser un état ou accepter une fausse URL. Les tests reproduisent ces situations sans compte réel et sans téléchargement Internet."),
        B("h2", "11.2 Exécution"),
        B("code", ".\\venv\\Scripts\\python.exe -m pytest"),
        B("callout", "Résultat réellement exécuté", "50 tests ont réussi, 0 test a échoué et 0 test a été ignoré lors de la validation finale du projet.", "success"),
        B("h2", "11.3 Couverture"),
        B("table", ["Fichier de test", "Ce qu'il protège"], [
            ["test_url_parser.py", "Tous les types d'URL et les domaines usurpés"],
            ["test_auth_logging.py", "Profil explicite et suppression des secrets dans les logs"],
            ["test_retry_exceptions.py", "Classification et retries bornés"],
            ["test_storage.py", "Atomicité, concurrence, corruption, migration, réconciliation"],
            ["test_media_jobs.py", "Média vide/partiel, jobs UUID, cleanup et collisions"],
            ["test_process_runner.py", "Timeout et suppression de l'arbre enfant"],
            ["test_import_and_cli.py", "Import sans effet et commandes dry-run"],
            ["test_dependencies_client.py", "Dépendances absentes et client yt-dlp"],
            ["test_config_health.py", "Configuration invalide et health check lecture seule"],
            ["test_service.py", "Cycle de vie complet et échec retryable"],
        ], [2.1, 4.4]),
        B("h2", "11.4 Ce que les tests ne remplacent pas"),
        B("p", "Les extracteurs des plateformes peuvent changer. Il faut donc effectuer volontairement un smoke test avec une URL légale après une mise à jour importante de yt-dlp. Les tests automatiques ne doivent jamais utiliser un vrai compte, de vrais cookies ou des URLs privées."),
    ]

    data += [
        B("h1", "12. Référence des modules et fonctions"),
        B("h2", "12.1 Modules app"),
        B("table", ["Module", "API principale", "Responsabilité"], [
            ["auth.py", "validate_browser_auth, authentication_options", "Valider navigateur/profil et construire les options locales"],
            ["config.py", "AppPaths, AppConfig, load_config", "Chemins, préférences et validation"],
            ["dependencies.py", "resolve_yt_dlp, resolve_gallery_dl, resolve_binary", "Trouver et tester les exécutables"],
            ["downloader.py", "JobWorkspace, unique_destination, commit_media", "Cycle temporaire et commit final"],
            ["exceptions.py", "AppError, classify_downloader_error", "Erreurs typées et classification"],
            ["gallery_client.py", "GalleryDlClient", "Exécution isolée de gallery-dl"],
            ["healthcheck.py", "run_health_check, health_exit_code", "Diagnostic local lecture seule"],
            ["logging_utils.py", "configure_logging, redact_text", "Rotation et expurgation"],
            ["media.py", "validate_media", "Validation faible ou FFprobe"],
            ["models.py", "Enums et dataclasses", "Contrats de données"],
            ["process_runner.py", "ProcessRunner, ProcessResult", "Sous-processus et timeouts"],
            ["retry.py", "RetryPolicy, run_with_retry", "Backoff borné"],
            ["service.py", "DownloadService.execute", "Orchestration du job"],
            ["storage.py", "JsonRepository, reconcile_state, migration_plan", "Persistance, schéma et récupération"],
            ["url_parser.py", "parse_platform_url, youtube_scan_targets", "URL typée et canonique"],
            ["ytdlp_client.py", "YtDlpClient", "Exécution centralisée de yt-dlp"],
        ], [1.3, 2.65, 2.55]),
        B("h2", "12.2 Fonctions historiques: démarrage et utilitaires"),
        B("table", ["Fonction", "Rôle"], [
            ["detect_root", "Trouver la racine même depuis scripts/"],
            ["initialiser_application", "Créer les dossiers et résoudre les outils au démarrage"],
            ["safe_username", "Nettoyer un nom Windows et ajouter un hash si trop long"],
            ["lire_json / ecrire_json", "Façades vers JsonRepository"],
            ["executer_commande / executer_commande_live", "Façades ProcessRunner pour maintenance"],
            ["log_erreur_global / log_erreur_utilisateur", "Écrire un contexte expurgé"],
            ["message_erreur_plateforme", "Transformer l'erreur classée en conseil utilisateur"],
        ], [2.6, 3.9]),
        B("h2", "12.3 Authentification, utilisateurs et état"),
        B("table", ["Groupe", "Fonctions principales"], [
            ["Cookies/session", "charger_config_cookies, sauvegarder_profil_navigateur, options_cookies, menu_cookies"],
            ["Plateformes", "detecter_plateforme, verifier_cookies_plateforme, extraire_handle_tiktok"],
            ["Utilisateurs", "creer_utilisateur, lister_utilisateurs, choisir_ou_creer_utilisateur, supprimer_utilisateur"],
            ["État", "charger_etat, sauvegarder_etat, enregistrer_url_source, charger_telecharges"],
            ["Historique", "est_deja_telecharge, enregistrer_position_smartmix, enregistrer_telechargement"],
        ], [1.4, 5.1]),
        B("h2", "12.4 Scan, SmartMix et téléchargement"),
        B("table", ["Groupe", "Fonctions principales"], [
            ["URLs scan", "normaliser_url_scan, type_youtube_depuis_url, sections_youtube_a_scanner"],
            ["Options", "options_scan_plateforme, url_gallery_dl, decoder_json_lines"],
            ["Scanners", "scanner_gallery_dl, scanner_yt_dlp, scanner_youtube, scanner_plateforme"],
            ["Sélection", "smartmix, afficher_resume_videos, demander_url_source"],
            ["Commande", "build_download_cmd, dossier_sortie_selection"],
            ["Téléchargement", "telecharger_selection_groupe, telecharger_selection"],
            ["Interface", "nouvelle_url, reprendre_telechargement, menu_principal, run_application"],
        ], [1.4, 5.1]),
    ]

    data += [
        B("h1", "13. Dépannage"),
        B("table", ["Symptôme", "Cause probable", "Action"], [
            ["Le .bat n'est pas reconnu", "PowerShell n'exécute pas le dossier courant", "Utiliser .\\INSTALLER_DEPENDANCES.bat"],
            ["ECHEC juste après O", "Ancienne version du batch ou copie non mise à jour", "Utiliser le batch corrigé et relancer"],
            ["yt-dlp manque", "venv absent ou installation incomplète", "Relancer l'installateur puis le health check"],
            ["FFmpeg WARNING", "FFmpeg absent du PATH", "Installer FFmpeg ou accepter une qualité/fusion limitée"],
            ["AUTHENTICATION FAILED", "Profil incorrect ou base verrouillée", "Vérifier le nom, fermer le navigateur, réessayer"],
            ["AUTH_REQUIRED", "Contenu non public", "Choisir explicitement un profil autorisé"],
            ["RATE_LIMITED", "Trop de requêtes", "Attendre, augmenter le délai, ne pas boucler"],
            ["VIDEO_UNAVAILABLE", "Vidéo supprimée ou privée", "Ne pas retenter indéfiniment"],
            ["GEO_RESTRICTED", "Restriction régionale", "Respecter la restriction; pas de contournement"],
            ["Permission denied", "Dossier protégé ou antivirus", "Changer la destination et vérifier les droits"],
            ["Disk full", "Espace disque insuffisant", "Libérer de l'espace avant de reprendre"],
            ["Chemin trop long", "Titre et racine OneDrive trop longs", "Utiliser SMART_DOWNLOADER_DOWNLOAD_DIR sur un chemin court"],
            ["JSON corrompu", "Arrêt ou ancien fichier invalide", "Conserver le fichier, consulter le backup, ne pas remplacer par {}"],
            ["150 warnings état", "Historique ancien et médias absents", "Analyser --reconcile-state; ne rien supprimer automatiquement"],
        ], [1.7, 2.1, 2.7]),
        B("h2", "13.1 Diagnostic minimal à copier"),
        B("code", ".\\venv\\Scripts\\python.exe --version\n.\\venv\\Scripts\\python.exe -m pip check\n.\\venv\\Scripts\\python.exe .\\main.py --health-check\n.\\venv\\Scripts\\python.exe -m pytest\nGet-Content .\\logs\\application.log -Tail 50"),
        B("h2", "13.2 Avant de demander de l'aide"),
        B("bullets", [
            "Indiquer la commande exacte exécutée.",
            "Indiquer la plateforme et le type d'URL sans partager un lien privé.",
            "Copier le code d'erreur, pas les cookies ni les en-têtes d'authentification.",
            "Joindre la sortie du health check.",
            "Dire si le mode était public ou authentifié et donner seulement le nom du navigateur/profil.",
            "Ne jamais envoyer <code>cookies_config.json</code>, un cookies.txt ou une base de navigateur.",
        ]),
    ]

    data += [
        B("h1", "14. Maintenance et développement futur"),
        B("h2", "14.1 Mise à jour de yt-dlp"),
        B("p", "Le menu de mise à jour demande une confirmation puis exécute pip dans l'environnement actif. Après une mise à jour, exécutez le health check et les tests. Pour une version reproductible distribuée à un ami, mettez ensuite à jour les versions déclarées et le lock au lieu de dépendre d'un état local non documenté."),
        B("h2", "14.2 Ajouter une fonctionnalité"),
        B("numbered", [
            "Définir le comportement et les erreurs attendues.",
            "Ajouter ou modifier un modèle typé dans models.py si nécessaire.",
            "Placer l'interaction externe dans un client, jamais directement dans le menu.",
            "Utiliser ProcessRunner, timeouts et erreurs typées.",
            "Utiliser JobWorkspace pour tout temporaire.",
            "Valider la sortie avant de mettre à jour l'état.",
            "Écrire les tests hors réseau puis exécuter toute la suite.",
            "Mettre à jour README et ce manuel." ,
        ]),
        B("h2", "14.3 Ajouter une plateforme"),
        B("p", "Ajoutez la plateforme dans <code>Platform</code>, complétez le parseur avec des hôtes exacts, créez un client ou adapteur dédié, mappez les erreurs vers <code>AppError</code>, normalisez les objets de scan et ajoutez des tests pour URL, auth, échecs et fichiers. Ne mélangez pas la logique spécifique de la plateforme dans le stockage ou les menus."),
        B("h2", "14.4 Règles de revue de code"),
        B("checklist", [
            "Aucun shell=True, eval, exec ou pickle non sûr.",
            "Aucun secret dans le code, la configuration ou les logs.",
            "Chaque appel externe possède un timeout.",
            "Chaque retry est borné et réservé aux erreurs transitoires.",
            "Chaque écriture importante est atomique ou récupérable.",
            "Chaque migration possède un dry-run, un backup et une confirmation.",
            "Chaque média est validé avant le statut SUCCESS.",
            "Les tests n'utilisent ni compte réel ni données utilisateur réelles.",
            "Le health check reste en lecture seule.",
        ]),
        B("h2", "14.5 Limites architecturales restantes"),
        B("p", "L'interface historique reste un fichier volumineux. C'est un compromis de compatibilité. Une prochaine phase peut extraire progressivement les menus et le SmartMix dans des services plus petits, à condition de conserver les 50 tests et d'ajouter des tests pour chaque déplacement."),
    ]

    data += [
        B("h1", "Annexe A - Aide-mémoire PowerShell"),
        B("code", "# Installer\n.\\INSTALLER_DEPENDANCES.bat\n\n# Lancer\n.\\LANCER.bat\n\n# Diagnostic\n.\\venv\\Scripts\\python.exe .\\main.py --health-check\n\n# Tests\n.\\venv\\Scripts\\python.exe -m pytest\n\n# Réconciliation lecture seule\n.\\venv\\Scripts\\python.exe .\\main.py --reconcile-state\n\n# Migration lecture seule\n.\\venv\\Scripts\\python.exe .\\main.py --migrate-state\n\n# Reset lecture seule\n.\\venv\\Scripts\\python.exe .\\main.py reset --dry-run\n\n# Hash d'une archive\nGet-FileHash .\\SmartDownloader-v2.0.0-Windows-clean-fixed.zip -Algorithm SHA256"),
        B("h1", "Annexe B - Statuts de téléchargement"),
        B("table", ["Statut", "Interprétation"], [
            ["SUCCESS", "Média final validé et état enregistré"],
            ["SKIPPED", "Élément volontairement ignoré, par exemple déjà traité"],
            ["AUTH_REQUIRED", "Une session autorisée est nécessaire"],
            ["FAILED_RETRYABLE", "Échec transitoire pouvant être retenté plus tard"],
            ["FAILED_FINAL", "Échec non transitoire ou tentatives épuisées"],
            ["INTERRUPTED", "Arrêt demandé par l'utilisateur"],
        ], [2.0, 4.5]),
        B("h1", "Annexe C - Glossaire"),
        B("definitions", [
            ("API", "Interface utilisée par un programme pour communiquer avec un autre composant."),
            ("Backoff", "Délai qui augmente entre les tentatives afin de ne pas aggraver une panne."),
            ("CLI", "Interface en ligne de commande."),
            ("Codec", "Méthode d'encodage de l'audio ou de la vidéo."),
            ("Conteneur", "Fichier comme MP4 ou MKV qui regroupe des flux et métadonnées."),
            ("Dry-run", "Simulation en lecture seule qui montre ce qui serait fait."),
            ("FFmpeg", "Outil de traitement et fusion audio/vidéo."),
            ("FFprobe", "Outil d'inspection des médias."),
            ("Job", "Unité de travail isolée possédant un UUID et un dossier temporaire."),
            ("JSON", "Format texte structuré utilisé pour l'état et la configuration."),
            ("PATH", "Liste de dossiers dans lesquels Windows cherche les exécutables."),
            ("Profil navigateur", "Ensemble local de préférences et sessions d'un utilisateur du navigateur."),
            ("Retry", "Nouvelle tentative d'une opération transitoirement échouée."),
            ("Schéma", "Structure et version attendues d'un fichier de données."),
            ("Sous-processus", "Programme externe lancé par Python."),
            ("Venv", "Environnement Python isolé pour un projet."),
        ]),
        B("h1", "Conclusion"),
        B("p", "Smart Downloader est désormais organisé autour de frontières explicites: validation des entrées, dépendances reproductibles, clients externes centralisés, jobs isolés, médias validés, état récupérable, logs expurgés et tests automatiques. La règle essentielle est simple: une opération externe peut échouer, mais elle doit échouer de façon prévisible, diagnostiquable et sans détruire les données."),
        B("callout", "Prochaine action recommandée", "Exécutez le health check, choisissez le mode public et téléchargez un seul contenu public autorisé. Ensuite seulement, testez un profil navigateur explicite et vérifiez les logs expurgés.", "success"),
    ]
    return data


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_inches):
    widths_dxa = [int(width * 1440) for width in widths_inches]
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths_dxa)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        grid_col = OxmlElement("w:gridCol")
        grid_col.set(qn("w:w"), str(width))
        grid.append(grid_col)
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            cell.width = Inches(widths_inches[index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_w = cell._tc.get_or_add_tcPr().find(qn("w:tcW"))
            tc_w.set(qn("w:w"), str(widths_dxa[index]))
            tc_w.set(qn("w:type"), "dxa")
            set_cell_margins(cell)


def repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def add_page_field(paragraph):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, end])


def add_numbering(doc, fmt, text):
    part = doc.part.numbering_part
    root = part.element
    abstract_ids = [int(node.get(qn("w:abstractNumId"))) for node in root.findall(qn("w:abstractNum"))]
    num_ids = [int(node.get(qn("w:numId"))) for node in root.findall(qn("w:num"))]
    abstract_id = max(abstract_ids, default=0) + 1
    num_id = max(num_ids, default=0) + 1
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), str(abstract_id))
    multi = OxmlElement("w:multiLevelType")
    multi.set(qn("w:val"), "singleLevel")
    abstract.append(multi)
    level = OxmlElement("w:lvl")
    level.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:start")
    start.set(qn("w:val"), "1")
    level.append(start)
    num_fmt = OxmlElement("w:numFmt")
    num_fmt.set(qn("w:val"), fmt)
    level.append(num_fmt)
    lvl_text = OxmlElement("w:lvlText")
    lvl_text.set(qn("w:val"), text)
    level.append(lvl_text)
    suffix = OxmlElement("w:suff")
    suffix.set(qn("w:val"), "tab")
    level.append(suffix)
    p_pr = OxmlElement("w:pPr")
    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "num")
    tab.set(qn("w:pos"), "540")
    tabs.append(tab)
    p_pr.append(tabs)
    indent = OxmlElement("w:ind")
    indent.set(qn("w:left"), "540")
    indent.set(qn("w:hanging"), "270")
    p_pr.append(indent)
    level.append(p_pr)
    abstract.append(level)
    root.append(abstract)
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(num_id))
    abstract_ref = OxmlElement("w:abstractNumId")
    abstract_ref.set(qn("w:val"), str(abstract_id))
    num.append(abstract_ref)
    root.append(num)
    return num_id


def apply_num(paragraph, num_id):
    p_pr = paragraph._p.get_or_add_pPr()
    num_pr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    num = OxmlElement("w:numId")
    num.set(qn("w:val"), str(num_id))
    num_pr.extend([ilvl, num])
    p_pr.append(num_pr)


TAG_PATTERN = re.compile(r"(<b>|</b>|<i>|</i>|<code>|</code>)")


def add_rich_text(paragraph, text, base_size=11, color=BLACK):
    bold = False
    italic = False
    code = False
    for token in TAG_PATTERN.split(text):
        if token == "<b>":
            bold = True
        elif token == "</b>":
            bold = False
        elif token == "<i>":
            italic = True
        elif token == "</i>":
            italic = False
        elif token == "<code>":
            code = True
        elif token == "</code>":
            code = False
        elif token:
            run = paragraph.add_run(token.replace("&lt;", "<").replace("&gt;", ">"))
            font_name = "Courier New" if code else "Calibri"
            run.font.name = font_name
            run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), font_name)
            run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), font_name)
            run.font.size = Pt(9.5 if code else base_size)
            run.font.color.rgb = RGBColor.from_string(color)
            run.bold = bold or code
            run.italic = italic


def configure_docx(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(BLACK)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for name, size, color, before, after in (
        ("Heading 1", 16, BLUE, 18, 10),
        ("Heading 2", 13, BLUE, 14, 7),
        ("Heading 3", 12, DARK_BLUE, 10, 5),
    ):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
    doc.styles["Heading 1"].paragraph_format.page_break_before = True

    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("SMART DOWNLOADER 2.0  |  MANUEL TECHNIQUE")
    r.font.name = "Calibri"
    r.font.size = Pt(8.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(MUTED)

    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run("Page ")
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    add_page_field(p)

    doc.core_properties.title = "Cours complet Smart Downloader 2.0"
    doc.core_properties.subject = "Architecture, dépendances, utilisation, sécurité et maintenance"
    doc.core_properties.author = ""
    doc.core_properties.keywords = "Python, yt-dlp, gallery-dl, FFmpeg, Windows, cours"


def add_docx_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for index, value in enumerate(headers):
        cell = table.rows[0].cells[index]
        set_cell_shading(cell, LIGHT_BLUE)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        add_rich_text(p, f"<b>{value}</b>", base_size=9.5, color=NAVY)
    repeat_table_header(table.rows[0])
    for row_data in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row_data):
            p = cells[index].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            add_rich_text(p, str(value), base_size=9.2)
    set_table_geometry(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_docx_callout(doc, title, text, kind):
    fill = {"info": LIGHT_BLUE, "warning": PALE_GOLD, "success": "E7F3EC", "danger": PALE_RED}.get(kind, LIGHT_GRAY)
    accent = {"info": BLUE, "warning": GOLD, "success": GREEN, "danger": "9B1C1C"}.get(kind, BLUE)
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    add_rich_text(p, f"<b>{title}</b>", base_size=10.5, color=accent)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.15
    add_rich_text(p2, text, base_size=10)
    set_table_geometry(table, [6.5])
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def build_docx(content):
    doc = Document()
    configure_docx(doc)
    bullet_id = add_numbering(doc, "bullet", "•")
    decimal_id = add_numbering(doc, "decimal", "%1.")
    checklist_id = add_numbering(doc, "bullet", "[ ]")
    first_h1 = True

    for item in content:
        kind = item[0]
        if kind == "cover":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(120)
            p.paragraph_format.space_after = Pt(16)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run("COURS TECHNIQUE COMPLET")
            r.font.name = "Calibri"
            r.font.size = Pt(11)
            r.font.bold = True
            r.font.color.rgb = RGBColor.from_string(GOLD)
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(10)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run("Smart Downloader 2.0")
            r.font.name = "Calibri"
            r.font.size = Pt(30)
            r.font.bold = True
            r.font.color.rgb = RGBColor.from_string(NAVY)
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(34)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run("Python, yt-dlp, gallery-dl, FFmpeg, sécurité, tests et maintenance Windows")
            r.font.name = "Calibri"
            r.font.size = Pt(14)
            r.font.color.rgb = RGBColor.from_string(DARK_BLUE)
            add_docx_callout(doc, "Version étudiée", "Application 2.0.0 - dépendances validées le 7 août 2026 - manuel fondé sur le code local audité et testé.", "info")
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(75)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run("Guide de formation et référence développeur")
            r.font.name = "Calibri"
            r.font.size = Pt(11)
            r.font.italic = True
            r.font.color.rgb = RGBColor.from_string(MUTED)
            doc.add_page_break()
        elif kind == "h1":
            p = doc.add_paragraph(item[1], style="Heading 1")
            if first_h1:
                p.paragraph_format.page_break_before = False
                first_h1 = False
        elif kind == "h2":
            doc.add_paragraph(item[1], style="Heading 2")
        elif kind == "h3":
            doc.add_paragraph(item[1], style="Heading 3")
        elif kind == "p":
            p = doc.add_paragraph()
            add_rich_text(p, item[1])
        elif kind in {"bullets", "numbered", "checklist"}:
            num_id = bullet_id if kind == "bullets" else decimal_id if kind == "numbered" else checklist_id
            for value in item[1]:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.line_spacing = 1.25
                apply_num(p, num_id)
                add_rich_text(p, value)
        elif kind == "code":
            table = doc.add_table(rows=1, cols=1)
            table.style = "Table Grid"
            cell = table.cell(0, 0)
            set_cell_shading(cell, LIGHT_GRAY)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            run = p.add_run(item[1])
            run.font.name = "Courier New"
            run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Courier New")
            run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Courier New")
            run.font.size = Pt(8.7)
            run.font.color.rgb = RGBColor.from_string(NAVY)
            set_table_geometry(table, [6.5])
            doc.add_paragraph().paragraph_format.space_after = Pt(0)
        elif kind == "callout":
            add_docx_callout(doc, item[1], item[2], item[3])
        elif kind == "table":
            add_docx_table(doc, item[1], item[2], item[3])
        elif kind == "definitions":
            for term, definition in item[1]:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(4)
                add_rich_text(p, f"<b>{term}.</b> {definition}")

    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)


def pdf_rich(text):
    escaped = html.escape(text)
    escaped = escaped.replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    escaped = escaped.replace("&lt;i&gt;", "<i>").replace("&lt;/i&gt;", "</i>")
    escaped = escaped.replace("&lt;code&gt;", '<font name="Courier-Bold" size="9">').replace("&lt;/code&gt;", "</font>")
    return escaped


class ManualPdf(BaseDocTemplate):
    def __init__(self, filename, **kwargs):
        super().__init__(filename, pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=inch, bottomMargin=inch, **kwargs)
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="normal")
        self.addPageTemplates(PageTemplate(id="course", frames=frame, onPage=self.decorate))

    def decorate(self, canvas, doc):
        canvas.saveState()
        if doc.page > 1:
            canvas.setFont("Helvetica-Bold", 8)
            canvas.setFillColor(colors.HexColor("#5B6573"))
            canvas.drawString(inch, letter[1] - 0.55 * inch, "SMART DOWNLOADER 2.0  |  MANUEL TECHNIQUE")
            canvas.setFont("Helvetica", 9)
            canvas.drawRightString(letter[0] - inch, 0.55 * inch, f"Page {doc.page}")
        canvas.restoreState()


def pdf_styles():
    base = getSampleStyleSheet()
    return {
        "body": ParagraphStyle("BodyCourse", parent=base["BodyText"], fontName="Helvetica", fontSize=10.5, leading=13.1, spaceAfter=6, textColor=colors.HexColor("#111111")),
        "h1": ParagraphStyle("H1Course", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=19, spaceBefore=0, spaceAfter=10, textColor=colors.HexColor("#2E74B5"), keepWithNext=True),
        "h2": ParagraphStyle("H2Course", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=14, spaceAfter=7, textColor=colors.HexColor("#2E74B5"), keepWithNext=True),
        "h3": ParagraphStyle("H3Course", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=11.5, leading=14, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor("#1F4D78"), keepWithNext=True),
        "list": ParagraphStyle("ListCourse", parent=base["BodyText"], fontName="Helvetica", fontSize=10.3, leading=12.8, spaceAfter=3, leftIndent=0),
        "code": ParagraphStyle("CodeCourse", parent=base["Code"], fontName="Courier", fontSize=8.2, leading=10, leftIndent=0, rightIndent=0, textColor=colors.HexColor("#203748")),
        "table": ParagraphStyle("TableCourse", parent=base["BodyText"], fontName="Helvetica", fontSize=8.5, leading=10.2, spaceAfter=0),
        "table_head": ParagraphStyle("TableHeadCourse", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=8.7, leading=10.4, textColor=colors.HexColor("#203748")),
        "callout_title": ParagraphStyle("CalloutTitle", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=10, leading=12, spaceAfter=3),
        "callout": ParagraphStyle("Callout", parent=base["BodyText"], fontName="Helvetica", fontSize=9.5, leading=11.5, spaceAfter=0),
    }


def build_pdf(content):
    styles = pdf_styles()
    story = []
    first_h1 = True
    for item in content:
        kind = item[0]
        if kind == "cover":
            story += [Spacer(1, 1.45 * inch)]
            story.append(Paragraph("COURS TECHNIQUE COMPLET", ParagraphStyle("Kicker", fontName="Helvetica-Bold", fontSize=11, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#9A6A00"), spaceAfter=16)))
            story.append(Paragraph("Smart Downloader 2.0", ParagraphStyle("Cover", fontName="Helvetica-Bold", fontSize=30, leading=34, alignment=TA_CENTER, textColor=colors.HexColor("#203748"), spaceAfter=10)))
            story.append(Paragraph("Python, yt-dlp, gallery-dl, FFmpeg, sécurité, tests et maintenance Windows", ParagraphStyle("Subtitle", fontName="Helvetica", fontSize=14, leading=18, alignment=TA_CENTER, textColor=colors.HexColor("#1F4D78"), spaceAfter=30)))
            story.append(Table([[Paragraph("<b>Version étudiée</b><br/>Application 2.0.0 - dépendances validées le 7 août 2026 - manuel fondé sur le code local audité et testé.", styles["callout"]) ]], colWidths=[6.5 * inch], style=TableStyle([("BACKGROUND", (0,0),(-1,-1), colors.HexColor("#E8EEF5")), ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#9BB7D4")), ("LEFTPADDING",(0,0),(-1,-1),10), ("RIGHTPADDING",(0,0),(-1,-1),10), ("TOPPADDING",(0,0),(-1,-1),9), ("BOTTOMPADDING",(0,0),(-1,-1),9)])))
            story += [Spacer(1, 0.85 * inch), Paragraph("Guide de formation et référence développeur", ParagraphStyle("CoverFoot", fontName="Helvetica-Oblique", fontSize=11, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#5B6573"))), PageBreak()]
        elif kind == "h1":
            starts_continuously = item[1].startswith(("14. ", "Annexe A", "Conclusion"))
            if not first_h1 and not starts_continuously:
                story.append(PageBreak())
            first_h1 = False
            story.append(Paragraph(pdf_rich(item[1]), styles["h1"]))
        elif kind == "h2":
            story.append(Paragraph(pdf_rich(item[1]), styles["h2"]))
        elif kind == "h3":
            story.append(Paragraph(pdf_rich(item[1]), styles["h3"]))
        elif kind == "p":
            story.append(Paragraph(pdf_rich(item[1]), styles["body"]))
        elif kind in {"bullets", "numbered", "checklist"}:
            bullet_type = "bullet" if kind != "numbered" else "1"
            bullet_char = "[ ]" if kind == "checklist" else "•"
            items = [ListItem(Paragraph(pdf_rich(value), styles["list"]), leftIndent=12) for value in item[1]]
            story.append(ListFlowable(items, bulletType=bullet_type, start=bullet_char if kind != "numbered" else "1", leftIndent=22, bulletFontName="Helvetica", bulletFontSize=9, bulletOffsetY=1, spaceAfter=5))
        elif kind == "code":
            story.append(Table([[Preformatted(item[1], styles["code"])]], colWidths=[6.5 * inch], style=TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#F2F4F7")), ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#C7CDD4")), ("LEFTPADDING",(0,0),(-1,-1),8), ("RIGHTPADDING",(0,0),(-1,-1),8), ("TOPPADDING",(0,0),(-1,-1),7), ("BOTTOMPADDING",(0,0),(-1,-1),7)])))
            story.append(Spacer(1, 6))
        elif kind == "callout":
            fill = {"info":"#E8EEF5", "warning":"#FFF7DD", "success":"#E7F3EC", "danger":"#FCE8E6"}.get(item[3], "#F2F4F7")
            accent = {"info":"#2E74B5", "warning":"#9A6A00", "success":"#2E6B4F", "danger":"#9B1C1C"}.get(item[3], "#2E74B5")
            title_style = ParagraphStyle("CalloutDynamic", parent=styles["callout_title"], textColor=colors.HexColor(accent))
            content = [[Paragraph(pdf_rich(item[1]), title_style)], [Paragraph(pdf_rich(item[2]), styles["callout"])]]
            story.append(Table(content, colWidths=[6.5 * inch], style=TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor(fill)), ("BOX",(0,0),(-1,-1),0.5,colors.HexColor(accent)), ("LEFTPADDING",(0,0),(-1,-1),9), ("RIGHTPADDING",(0,0),(-1,-1),9), ("TOPPADDING",(0,0),(-1,-1),6), ("BOTTOMPADDING",(0,0),(-1,-1),6)])))
            story.append(Spacer(1, 6))
        elif kind == "table":
            matrix = [[Paragraph(pdf_rich(value), styles["table_head"]) for value in item[1]]]
            matrix += [[Paragraph(pdf_rich(str(value)), styles["table"]) for value in row] for row in item[2]]
            widths = [width * inch for width in item[3]]
            story.append(Table(matrix, colWidths=widths, repeatRows=1, splitByRow=True, style=TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E8EEF5")), ("GRID",(0,0),(-1,-1),0.4,colors.HexColor("#AAB4BF")), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("LEFTPADDING",(0,0),(-1,-1),5), ("RIGHTPADDING",(0,0),(-1,-1),5), ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4)])))
            story.append(Spacer(1, 6))
        elif kind == "definitions":
            for term, definition in item[1]:
                story.append(Paragraph(pdf_rich(f"<b>{term}.</b> {definition}"), styles["body"]))

    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    ManualPdf(str(PDF_PATH), title="Cours complet Smart Downloader 2.0", author="").build(story)


if __name__ == "__main__":
    content = blocks()
    build_docx(content)
    build_pdf(content)
    print(DOCX_PATH)
    print(PDF_PATH)
