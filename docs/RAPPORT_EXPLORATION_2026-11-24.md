# Rapport d'exploration — Jarvis (24 novembre 2026)

## 1. Périmètre et méthode

- Dépôt cloné dans `/content/jarvis` depuis `https://github.com/ANDEMIrayhane/jarvis.git`.
- Dépôt **privé** (`gh api` : `"private": true`, `"visibility": "private"`). L'accès Git passe par `gh auth git-credential` configuré dans l'environnement ; un appel HTTP anonyme à GitHub renvoie 404, ce qui est normal ici.
- Branche `main`, HEAD `a2b9950`, synchronisée avec `origin/main`, arbre de travail propre.
- Lecture de `README.md`, `CONTEXTE.md`, `pyproject.toml`, `docs/ui-research.md`, des 18 modules Python, des 4 fichiers de tests, de `ui/src/main.tsx` et de la configuration Vite.
- Vérifications exécutées localement (Linux, Python 3.13.18, Node 22.23.4 / npm 10.8.2).

Aucune modification du code applicatif n'a été faite dans le cadre de ce rapport.

## 2. État du dépôt

| Élément | Valeur observée |
|---|---|
|Commits | 14, tous datés du 23–24 novembre 2026 |
|Auteur unique | `ANDEMIrayhane` |
|Licence | MIT, copyright 2026 ANDEMIrayhane |
|Version du paquet | `jarvis-assistant` 0.4.0, Python ≥ 3.11 |
|Volume | ~938 lignes Python (`src/` + `tests/`), 5 fichiers source UI, ~32 Ko de TSX/CSS très denses |
|CI | **Aucune** (pas de dossier `.github/`) |

Historique récent : `a2b9950` (contexte + guide Windows), `839141f` (interface orbitale), `282a46e` (gestionnaire de modules + console React), `584d13c` (routeur fournisseurs, mémoire, planification), `d2700fb` (bot Telegram).

## 3. Architecture

### Backend Python (`src/jarvis/`)

- `desktop.py` : `DesktopApi` expose 12 méthodes à pywebview et `main()` ouvre la fenêtre (`1280×820`, fond `#09070b`).
- `assistant.py` : moteur conversationnel, commandes, confirmations, planification, réponses, métriques ; fuseau `Africa/Porto-Novo`.
- `providers.py` : routeur Ollama / OpenRouter / Anthropic / Gemini. Les fournisseurs distants exigent `online=True` **et** une clé ; Ollama reste local. `urllib` standard, pas de dépendance HTTP.
- `credentials.py` : clés stockées dans le coffre système via `keyring`, jamais dans `memory.json`.
- `memory.py` : JSON local avec verrou, écriture atomique (`.tmp` puis `replace`), 100 faits max, chemin configurable par `JARVIS_MEMORY_FILE`.
- `planner.py` : heuristique simple/mission (marqueurs + > 14 mots) ; une mission renvoie un plan mais n'exécute rien.
- `actions.py` : allowlist de 6 actions Windows, aucune commande construite depuis du texte libre.
- `audio.py` / `voice.py` : micro 5 s, faster-whisper chargé paresseusement, erreur structurée `module_missing` si absent.
- `speech.py` : Piper via sous-processus + `winsound`, `speak_async` en thread daemon.
- `monitor.py` / `vision.py` / `apps.py` : télémétrie locale, OCR opt-in en thread, inventaire des raccourcis (sans lancement).
- `module_manager.py` : 9 profils, détection des imports/binaires, installation explicitement confirmée via `sys.executable -m pip install -e`, timeout 15 min, re-vérification après installation.
- `commands.py`, `config.py`, `telegram_bot.py`, `metrics.py` : surface de commandes explicite, configuration Telegram avec allowlist d'IDs, compteurs.

### Frontend (`ui/`)

React + TypeScript + Vite + Motion, build vers `src/jarvis/web` (`emptyOutDir: true`, `base: './'`). Cockpit sombre/carmin : globe SVG 2.5D facetté (76 losanges), satellites interactifs, cinq états, filaments, PIP OCR, panneau de télémétrie, gestionnaire de modules en modale. Le frontend n'appelle que `window.pywebview.api`, jamais un fournisseur IA.

### Contrat Python ↔ JavaScript

`send_message`, `stop_speaking`, `listen`, `get_dashboard`, `get_actions`, `get_installed_apps`, `save_api_key`, `configure_provider`, `start_vision`, `stop_vision`, `get_modules`, `verify_module`, `install_module`. Les retours sont du JSON sérialisé avec `ensure_ascii=False` ; les erreurs de module sont structurées (`ok`, `code`, `module`, `message`, `action`) et ne laissent pas remonter de traceback.

## 4. Vérifications exécutées

| Commande | Résultat |
|---|---|
|`python3 -m pytest -q` | **12 passed** (0,68 s) |
|`python3 -m compileall -q src` | **OK** |
|`npm ci --no-audit --no-fund` | 28 paquets installés |
|`npm run build` | **OK** — 444 modules, 371,29 Ko JS / 14,16 Ko CSS, fichiers générés identiques à ceux versionnés |
|`git status --short` après build | **propre** (reproductibilité du build confirmée) |

Les affirmations de `README.md` (« 12 tests passed », « main == origin/main ») sont donc exactes à ce jour.

## 5. Conformité aux règles de sécurité documentées

| Règle (`CONTEXTE.md` §6) | Constat |
|---|---|
|Aucune commande shell dictée par le langage naturel | **Respecté** — allowlist + test dédié (`test_unknown_shell_text_is_not_executed`) |
|Confirmation explicite sur action sensible | **Respecté** — `pending_action` + `/confirm` / `/cancel`, testé |
|Aucune clé dans Git, logs, frontend ou `memory.json` | **Respecté** — `keyring`, `.gitignore` (`.env`, `*.keyring`, `memory.json`), aucun secret trouvé |
|Mode hors ligne = aucun appel distant | **Respecté** dans `ProviderRouter.ask()` (garde `if not self.config.online: return None`) |
|OCR désactivé par défaut et local | **Respecté** — `VisionState(enabled=False)`, capture uniquement dans `_loop()` après `start()` |
|Monitoring réseau limité au local | **Respecté** — `psutil.net_io_counters()` / `net_connections()` locales uniquement |
|Automatisation souris/clavier contrôlée | **Respecté** — profil déclaré mais non installé automatiquement, aucune implémentation d'exécution |
|Pas de fonctionnalité majeure sans test | **Partiel** — voir §6 (UI et pont pywebview non couverts) |

## 6. Écarts et points d'attention (priorisés)

### P1 — Commandes d'installation Windows inutilisables en copier-coller

`README.md` lignes 31, 32, 52, 58, 65 et `CONTEXTE.md` lignes 115, 121, 124, 130, 169 écrivent `\.venv\Scripts\python.exe` (antislash initial) au lieu de `.\.venv\Scripts\python.exe`. La ligne 30 du README utilise la forme correcte pour `Activate.ps1`, ce qui rend l'incohérence d'autant plus trompeuse. Sur PowerShell, la forme `\.venv\...` est un chemin relatif à la racine de lecteur et échouera. C'est le premier réflexe d'un utilisateur non technique : à corriger en priorité.

### P2 — Incohérences entre déclarations de modules et dépendances

1. **`all` incomplet** : `pyproject.toml` déclare `llm = ["ollama…"]` mais l'extra `all` n'inclut pas `ollama`. Le README affirme pourtant « installer toutes les fonctions optionnelles » avec `.[all,dev]`. Le profil `local_ai` restera détecté comme manquant.
2. **`online_ai` toujours « missing »** : `module_manager.py` vérifie le module `httpx`, qui n'est déclaré nulle part dans `pyproject.toml`, alors que `providers.py` utilise `urllib` (stdlib). Le profil annonce donc un manque pour une fonctionnalité opérationnelle.
3. **`requirement` mort** (`module_manager.py:88`) : variable calculée puis utilisée seulement dans le message de timeout ; la commande réelle est reconstruite à la ligne 89. Sans impact fonctionnel, mais source de divergence future.

### P2 — États de l'interface simulés, non pilotés par le backend

Dans `ui/src/main.tsx`, l'état du globe est déduit de variables locales (`listening`, `speaking`, `input`) et `send()` force `setSpeaking(false)` après `setTimeout(…, 1800)`. Or `PiperSpeaker.on_state` existe mais n'est jamais câblé à `DesktopApi`, et `speak_async()` ne remonte aucun événement. Les états « ÉCOUTE / RÉFLEXION / TRANSMISSION » annoncés dans la documentation sont donc théâtraux, pas observés. De même, le PIP OCR affiche « BUFFER INACTIF » en dur et ne consomme pas `get_dashboard().vision.text`.

### P2 — Interruption Piper incomplète

`PiperSpeaker.speak()` utilise `subprocess.run()` (bloquant) et n'assigne jamais `self._process`. `stop()` ne peut donc pas terminer le sous-processus Piper ; il ne purge que `winsound.PlaySound(..., SND_PURGE)`. Le bouton `■` interrompt la lecture audio sur Windows mais pas la génération en cours, contrairement à la promesse du README.

### P3 — Couverture de tests et CI

- Les 12 tests ne couvrent que le backend. Aucun test de contrat pour les 13 méthodes de `DesktopApi`, aucun test UI, aucun test des réponses d'erreur structurées (`module_missing`) côté dashboard. C'est exactement la priorité 5 de `CONTEXTE.md`, encore ouverte.
- Aucun CI : le README dit que le build et le packaging sont « vérifiés », mais cela n'a été fait que manuellement (et reproduit avec succès ici). Rien ne l'automatise sur `main`.
- `ui/package.json` utilise `"latest"` pour toutes les dépendances. Le lockfile rend `npm ci` reproductible aujourd'hui, mais une future régénération peut faire glisser Vite/React sans contrôle.

### P3 — Valeurs factices visibles et validation de `/mode`

- UI : « 024 ACTIONS VALIDÉES », « Bonsoir, Rayhane », « ADMIN ACCESS », « CORE TEMP 48.6° », « LINK 100% » sont codés en dur. Le premier (`system`) est bien remplacé par `get_dashboard()` au montage, mais les autres restent des décors de prototype.
- `assistant.py` accepte `/mode <n'importe quoi>` et traite toute valeur autre que `online` comme `offline`, sans message d'erreur ni validation.

## 7. Recommandations (sans modification appliquée)

1. Corriger les 10 occurrences de `\.venv\` en `.\.venv\` dans `README.md` et `CONTEXTE.md` (P1).
2. Ajouter `ollama` à l'extra `all` ; aligner le profil `online_ai` sur `urllib` (supprimer le faux contrôle `httpx`) ; supprimer `requirement` mort (P2).
3. Câbler `PiperSpeaker.on_state` jusqu'à `DesktopApi` et remplacer le `setTimeout` de l'UI par un état réel ; rendre `stop()` capable d'interrompre le sous-processus (P2).
4. Alimenter le PIP OCR depuis `vision.text` et remplacer les compteurs factices par `metrics.snapshot()` (P3).
5. Ajouter des tests de contrat sur `DesktopApi` (chaque méthode, chaque erreur structurée) et un workflow GitHub Actions `pytest + compileall + npm ci + npm run build` (P3).
6. Épingler les versions du frontend au lieu de `latest` ; valider les valeurs de `/mode` (P3).

## 8. Suggestion de séquencement

Rester sur la roadmap du README : **Phase 0** (contrat produit : `docs/COMMANDS.md`, `docs/SECURITY.md`) puis **Phase 1** (cœur texte). Les correctifs P1/P2 ci-dessus sont de petites tailles et peuvent être traités avant, car ils sont purement documentaires/déclaratifs. Le câblage des états et l'interruption Piper relèvent de la Phase 3 (audio) et ne doivent pas précéder la stabilisation du texte.

---
*Rapport produit sans commit. Prochaine action suggérée : validation de l'un des correctifs P1/P2 par le porteur du projet.*
