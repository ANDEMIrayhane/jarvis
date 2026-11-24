# Sécurité — Jarvis

Ce document décrit les invariants opposables. Un changement qui les affaiblit doit être refusé, même s’il améliore la commodité.

## 1. Modèle de menace

Jarvis tourne sur le poste de l’utilisateur avec ses droits. Les risques principaux sont : exécution involontaire d’une action système, fuite de secret, appel réseau non désiré, capture d’écran non consentie, message d’erreur révélant une stack trace ou un chemin sensible.

## 2. Invariants

### 2.1 Aucun shell arbitraire

Le texte libre ne construit jamais une commande. `actions.py` contient une allowlist de six actions associées à des tableaux d’arguments fixes. `subprocess.Popen` reçoit ces tableaux, jamais une chaîne issue de l’utilisateur. Un test vérifie qu’une phrase contenant `powershell Remove-Item` n’exécute rien.

### 2.2 Confirmation explicite

Toute action sensible crée un `pending_action`. La confirmation accepte `/confirm`, `confirmer`, `oui` ; l’annulation accepte `/cancel`, `annuler`, `non`. Le compteur d’actions n’est incrémenté qu’à l’exécution réelle. Une mission ne produit d'abord qu'un plan ; chaque étape demande ensuite sa propre confirmation via `/mission next` ou le bouton « Confirmer l'étape ».

### 2.3 Secrets

- Clés API : `keyring` sous le service `jarvis-assistant`, jamais dans `memory.json`, Git, les logs ou le frontend.
- `MemoryStore` refuse tout nom ou valeur contenant `api_key`, `token`, `password`, `secret`, `bearer`.
- `DesktopApi._call()` journalise uniquement le type d’exception, jamais le message.
- Le frontend n’a aucun endpoint distant et aucun champ de clé pré-rempli.
- `.gitignore` exclut `.env*`, `memory.json`, `*.keyring`, `models/`, `ui/node_modules/`.
- Un test parcourt le dépôt pour refuser les préfixes de clés connus et les affectations de tokens.

### 2.4 Hors ligne

`ProviderRouter.ask()` applique trois garde-fous :

1. fournisseur distant : refus immédiat si `online=False` ;
2. clé absente : refus, même en ligne ;
3. Ollama : refus si `base_url` n’est pas `localhost`, `127.x` ou `::1` tant que le mode en ligne est désactivé.

Aucun appel réseau n’est fait avant ces contrôles.

### 2.5 Vision et monitoring

- `ScreenVision` démarre désactivée, uniquement par action utilisateur.
- La capture passe par `mss`, l’OCR par Tesseract local. Aucune image n’est envoyée.
- Le thread s’arrête à la fermeture de la fenêtre.
- Le monitoring utilise `psutil` local. Aucune machine distante n’est scannée.
- Le buffer OCR est borné à 5000 caractères.

### 2.6 Installation de modules

Aucune installation au démarrage ni au clic sur une fonctionnalité manquante. Le gestionnaire affiche les dépendances manquantes, demande une confirmation dédiée, lance `sys.executable -m pip install -e .[extra]` sans shell, puis revérifie imports et binaires.

### 2.7 Interface

Toutes les méthodes du pont renvoient un JSON valide. Les erreurs sont structurées et sans traceback. Les états visuels proviennent du `EventBus`; aucune valeur de démonstration n’est affichée comme réelle. Le mode `APERÇU` est explicite quand le pont pywebview est absent.

### 2.8 Outils locaux et audit

- `tools.py` n'appelle aucun shell. Les écritures restent dans le dossier de données Jarvis.
- `search()` ne fait que lire, refuse les liens symboliques, les fichiers > 1 Mo et plafonne à 5000 fichiers.
- Chaque écriture renvoie un jeton d'annulation ; `undo()` ne touche qu'à l'écriture visée.
- `audit.py` enregistre propositions, confirmations, annulations et résultats. Les motifs de clés et tokens sont masqués avant écriture.
- Une mission n'utilise qu'une allowlist de quatre outils d'écriture (`note`, `task_add`, `reminder`, `calendar`).
- Le téléchargement d'un modèle Ollama exige `confirmed=True` ; une phrase seule ne déclenche rien.
- Le raccourci global est opt-in : sans activation explicite, aucun hook clavier n'est installé.

## 3. Tests de garde-fou

- `tests/test_assistant.py` : confirmations, annulation, shell refusé, mission sans exécution, événements.
- `tests/test_providers.py` : fournisseurs distants bloqués hors ligne, clé requise, Ollama distant refusé.
- `tests/test_bridge.py` : contrat JSON de chaque méthode, erreurs sans traceback, appel unique de sauvegarde de clé.
- `tests/test_core.py` : allowlist, mémoire sans secret, configuration Telegram.
- `tests/test_modules.py` : installation confirmée, profils cohérents avec `pyproject.toml`.
- `tests/test_architecture.py` : aucun endpoint IA dans le frontend, aucun secret versionné, build sans compteur factice.
- `tests/test_waves.py` : audit masqué, outils réversibles, mission confirmée étape par étape, VAD déterministe, streaming Ollama, raccourci opt-in, contrat JSON des nouvelles méthodes.

## 4. Limites actuelles

- Pas de chiffrement de `memory.json` : il contient uniquement des préférences et faits validés, jamais de secret.
- Pas de canal audio chiffré spécifique : la capture reste dans le processus local.
- Le bot Telegram est optionnel et exige `TELEGRAM_BOT_TOKEN` + `TELEGRAM_ALLOWED_USER_IDS`.
- L’automatisation souris/clavier autonome n’est pas implémentée.
- Les rappels ne déclenchent pas encore de notification Windows à l'heure dite.
- Le streaming n'est actif que pour Ollama ; les fournisseurs distants répondent en un bloc.
- Les tests d'interaction Playwright ne sont pas encore versionnés dans le dépôt.
- Le poste Windows cible doit encore être validé manuellement (WebView2, périphériques, coffre système, Tesseract).

## 5. En cas d’incident

1. Couper l’OCR et la parole depuis l’interface.
2. Fermer la fenêtre : `desktop.py` nettoie vision et parole.
3. Vérifier `git status` et ne jamais committer un fichier suspect.
4. Si une clé a été exposée, la révoquer chez le fournisseur puis la remplacer via le coffre système.
5. Ajouter un test reproduisant le cas avant de corriger.
