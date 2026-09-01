# Audit implementation tracker

| ID | Priorité | Statut | Preuve principale |
|---|---:|---|---|
| AUD-001 | P1 | CORRIGÉ | Authentification par profil explicite, aucun export automatique |
| AUD-002 | P1 | CORRIGÉ | Avertissement OneDrive et `.gitignore` renforcé |
| AUD-003 | P1 | CORRIGÉ | Logs rotatifs centralisés et expurgés |
| AUD-004 | P1 | CORRIGÉ | Espaces temporaires UUID par job |
| AUD-005 | P1 | CORRIGÉ | Arrêt borné de l’arbre de processus |
| AUD-006 | P1 | CORRIGÉ | Parseur URL strict par plateforme et type |
| AUD-007 | P1 | CORRIGÉ | Validation faible/forte des médias avant état |
| AUD-008 | P1 | CORRIGÉ | Écritures JSON atomiques, sauvegardes et verrouillage |
| AUD-009 | P1 | CORRIGÉ | Réconciliation en lecture seule et journaux de transaction |
| AUD-010 | P1 | CORRIGÉ | Migration dry-run, sauvegarde, `--apply` explicite |
| AUD-011 | P1 | CORRIGÉ | Reset dry-run et archivage sans suppression utilisateur |
| AUD-012 | P1 | CORRIGÉ | Suppression profil remplacée par archivage réversible |
| AUD-013 | P1 | CORRIGÉ | Import du module historique sans initialisation ni réseau |
| AUD-014 | P1 | CORRIGÉ | Hiérarchie d’exceptions typées et classification |
| AUD-015 | P2 | CORRIGÉ | Gestion centralisée `yt-dlp` via paquet Python prioritaire |
| AUD-016 | P2 | CORRIGÉ | Dépendances directes et lock exacts |
| AUD-017 | P2 | CORRIGÉ | 50 tests pytest locaux sans secrets ni réseau |
| AUD-018 | P2 | CORRIGÉ | Health check local et non intrusif |
| AUD-019 | P2 | CORRIGÉ | Retry borné, backoff exponentiel et jitter |
| AUD-020 | P2 | CORRIGÉ | Timeouts réseau/processus définis |
| AUD-021 | P2 | CORRIGÉ | Validation stricte des schémas HTTP(S) |
| AUD-022 | P2 | CORRIGÉ | `pathlib`, noms Windows sûrs et diagnostic LongPaths |
| AUD-023 | P2 | CORRIGÉ | Résultats de batch structurés |
| AUD-024 | P2 | CORRIGÉ | Politique de format explicite et documentée |
| AUD-025 | P2 | CORRIGÉ | Échec auth distinct, aucun fallback silencieux |
| AUD-026 | P3 | ATTÉNUÉ | Façade `app/` modulaire conservant la compatibilité historique |
| AUD-027 | P3 | CORRIGÉ | Scripts Windows relatifs au projet, sans chemin codé en dur |
| AUD-028 | P4 | ATTÉNUÉ | Lanceurs obsolètes transformés en wrappers sûrs |

Les fichiers utilisateur existants n’ont pas été migrés ni supprimés pendant la maintenance. Toute mutation de maintenance reste opt-in.
