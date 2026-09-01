# Smart Downloader local

Application Windows locale pour analyser et télécharger des contenus YouTube, Instagram et TikTok avec `yt-dlp` et `gallery-dl`.

## Installation Windows

1. Installez Python 3.10 ou plus récent.
2. Lancez `INSTALLER_DEPENDANCES.bat` et confirmez le téléchargement des dépendances.
3. Installez `FFmpeg` et `ffprobe` dans le `PATH` pour la fusion et la validation forte des médias.
4. Lancez `LANCER.bat`.

La destination peut être déplacée hors de OneDrive avec la variable `SMART_DOWNLOADER_DOWNLOAD_DIR`.

Installation PowerShell équivalente :

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.lock.txt
venv\Scripts\python.exe main.py --health-check
venv\Scripts\python.exe main.py
```

## Authentification locale

- Le mode public est le comportement sûr par défaut.
- Pour un contenu autorisé nécessitant une session, sélectionnez explicitement le navigateur **et le nom exact du profil** dans le menu `Connexion / cookies`.
- L’application transmet seulement `--cookies-from-browser navigateur:profil` à `yt-dlp`; elle ne lit, n’exporte, n’affiche et ne journalise jamais les cookies bruts.
- Aucun repli silencieux vers le mode public n’est effectué si l’authentification échoue.
- Les anciens fichiers `cookies.txt` restent acceptés uniquement pour compatibilité avancée. Ne les placez pas dans OneDrive et ne les commitez jamais.

Utilisez uniquement des contenus auxquels vous avez légalement accès et respectez les conditions des plateformes.

## Diagnostics et maintenance

```powershell
venv\Scripts\python.exe main.py --health-check
venv\Scripts\python.exe main.py --reconcile-state
venv\Scripts\python.exe main.py --migrate-state
venv\Scripts\python.exe main.py --migrate-state --apply
venv\Scripts\python.exe main.py reset --dry-run
venv\Scripts\python.exe main.py reset --apply
```

- Le health check est en lecture seule et ne contacte pas les plateformes.
- Migration et reset sont en dry-run par défaut; `--apply` exige une confirmation textuelle.
- Le reset archive seulement les journaux et fichiers temporaires. Les profils et médias ne sont jamais supprimés.
- Une suppression de profil depuis l’interface archive l’état et les médias sous `donnees/archive/users/`.

## Politique média

La valeur par défaut `mp4_compatible` conserve le comportement historique : vidéo jusqu’à 1080p, fusion MP4 si FFmpeg est disponible. `best_quality` peut être choisi dans `donnees/application_config.json` et utilise le meilleur flux avec conteneur MKV. Tout téléchargement passe par `temp/jobs/<uuid>`, est validé, puis déplacé vers sa destination finale.

## Données et logs

- État : `donnees/<utilisateur>/`
- Médias : `telechargements/<plateforme>/<utilisateur>/`
- Logs rotatifs et expurgés : `logs/application.log`
- Temporaires isolés : `temp/jobs/<uuid>/`

Les URLs signées, paramètres sensibles, jetons, cookies et chemins de fichiers cookies sont masqués dans les logs.

## Tests

```powershell
venv\Scripts\python.exe -m pytest
```

Les tests n’utilisent ni compte réel, ni cookies réels, ni téléchargement réseau.
