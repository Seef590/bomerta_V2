# Bomerta v2 — Gestionnaire TikTok Multi-Comptes

Architecture MySQL + queue + rotation automatique de comptes.

---

## Structure du projet

```
bomerta_v2/
├── Bomerta.py                  ← Interface principale (point d'entrée)
├── requirements.txt
├── config/
│   └── settings.json           ← Configuration MySQL + seuils
├── infra/
│   ├── db_manager.py           ← Connexion MySQL + init tables
│   ├── account_manager.py      ← Gestion comptes, cooldown, rate-limit
│   ├── queue_manager.py        ← File d'attente (table queue)
│   └── logger.py               ← Logs fichiers + console
├── core/
│   ├── collector.py            ← Collecte feed TikTok (ex feed_builder.py)
│   ├── processor.py            ← SmartMix depuis DB (ex smartmix.py)
│   ├── downloader.py           ← Téléchargement parallèle (ex omerta_downloader.py)
│   └── scheduler.py            ← Boucle d'orchestration automatique
└── scripts/
    ├── update_all_feeds.py     ← Mise à jour batch de tous les feeds
    └── test_connection.py      ← Test de connexion par compte
```

---

## Installation

### 1. Prérequis
- Python 3.9+
- MySQL 8+ (serveur local ou distant)
- yt-dlp ([télécharger ici](https://github.com/yt-dlp/yt-dlp/releases))

### 2. Dépendances Python
```bash
pip install -r requirements.txt
```

### 3. Configurer MySQL
Éditez `config/settings.json` :
```json
{
    "mysql": {
        "host": "localhost",
        "user": "votre_user",
        "password": "votre_password",
        "database": "bomerta"
    },
    "downloads_dir": "downloads",
    "max_retries": 3,
    "max_workers": 3,
    "cooldown_minutes": 30,
    "scheduler_interval_minutes": 60
}
```

Créez la base de données MySQL :
```sql
CREATE DATABASE bomerta CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Placer yt-dlp
Mettez `yt-dlp.exe` (Windows) ou `yt-dlp` (Linux/Mac) à la racine du projet.

---

## Utilisation

### Lancer l'interface principale
```bash
python Bomerta.py
```

### Premier lancement
1. **Outils système → Initialiser la base** — crée les tables
2. **Outils système → Gérer les comptes** — ajoutez au moins un compte
3. **Sélectionner un utilisateur → Ajouter** — ajoutez un utilisateur TikTok
4. **Mettre à jour le feed** — collecte les vidéos
5. **SmartMix** — sélectionne et met en queue
6. **Télécharger** — lance les téléchargements

### Mode automatique
Le mode automatique boucle indéfiniment :
`Collecte → SmartMix → Téléchargement` toutes les N minutes.

### Scripts indépendants
```bash
# Mettre à jour tous les feeds
python scripts/update_all_feeds.py

# Tester la connexion de chaque compte
python scripts/test_connection.py
```

---

## Tables MySQL

| Table        | Rôle                                      |
|--------------|-------------------------------------------|
| `accounts`   | Comptes TikTok (proxy, cookies, statut)   |
| `videos`     | Vidéos collectées (url, titre, statut)    |
| `queue`      | File d'attente de téléchargement          |
| `event_logs` | Logs des événements importants            |

---

## Statuts des comptes

| Statut     | Signification                              |
|------------|--------------------------------------------|
| `active`   | Compte utilisable                          |
| `cooldown` | Temporairement bloqué (HTTP 429)           |
| `banned`   | Banni définitivement (HTTP 403)            |

---

## Conseils

- Utilisez **plusieurs comptes** avec des proxies différents pour maximiser la disponibilité.
- Le fichier `cookies.txt` s'exporte depuis votre navigateur (extension "Get cookies.txt").
- Les logs sont dans le dossier `logs/` avec rotation automatique (5 Mo × 3 fichiers).
