# Sécurité — Jarvis

Ce document décrit les invariants opposables. Un changement qui les affaiblit doit être refusé, même s’il améliore la commodité.

## 1. Modèle de menace

Jarvis tourne sur le poste de l’utilisateur avec ses droits. Les risques principaux sont : exécution involontaire d’une action système, fuite de secret, appel réseau non désiré, capture d’écran non consentie, message d’erreur révélant une stack trace ou un chemin sensible.

## 2. Invariants

### 2.1 Aucun shell arbitraire

Le texte libre ne construit jamais une commande. `actions.py` contient une allowlist de six actions associées à des tableaux d’arguments fixes. `subprocess.Popen` reçoit ces tableaux, jamais une chaîne issue de l’utilisateur. Un test vérifie qu’une phrase contenant `powershell Remove-Item` n’exécute rien.

### 2.2 Confirmation explicite

Toute action sensible crée un `pending_action` accompagné d'un jeton lié à l'action. L'annulation accepte `/cancel`, `annuler`, `non`. Le compteur d'actions n'est incrémenté qu'à l'exécution réelle. Une mission ne produit d'abord qu'un plan ; chaque étape demande sa propre confirmation explicite.

**Surface bureau (pont pywebview) :** `DesktopApi` est construit avec `allow_text_confirmation=False`. Le texte qui traverse le pont — `send_message("oui")`, `send_message("/confirm")`, `send_message("/mission next")` — ne peut donc jamais exécuter une action système ni une étape de mission. Seul `confirm_action(action, jeton)` exécute, avec un jeton à usage unique émis par `send_message()` ou `request_confirmation()`. Un jeton erroné, expiré, rejoué ou lié à une autre cible est refusé. La fenêtre appelle cette méthode dédiée via le bouton « Confirmer », jamais le texte libre.

**Surface Telegram / tests :** le routeur conversationnel conserve la confirmation textuelle (`confirmer`, `oui`) pour les canaux où un opérateur humain est authentifié par `TELEGRAM_ALLOWED_USER_IDS`. Cette option n'est pas activée par le pont bureau.

Une proposition oubliée est caduque : tout autre message, une annulation ou 120 secondes sans confirmation suppriment le `pending_action` et son jeton côté Python.

### 2.3 Secrets

- Clés API : `keyring` sous le service `jarvis-assistant`, jamais dans `memory.json`, Git, les logs ou le frontend.
- `MemoryStore` refuse tout nom ou valeur contenant `api_key`, `token`, `password`, `secret`, `bearer` **et** les formats de clés courants (`sk-…`, `ghp_…`, `AKIA…`, JWT, clé privée PEM). Une écriture qui échoue ne publie pas la valeur en RAM.
- `DesktopApi._call()` journalise uniquement le type d’exception, jamais le message.
- Le frontend n’a aucun endpoint distant et aucun champ de clé pré-rempli.
- `.gitignore` exclut `.env*`, `memory.json`, `*.keyring`, `models/`, `ui/node_modules/`.
- Un test parcourt le dépôt pour refuser les préfixes de clés connus et les affectations de tokens.

### 2.4 Hors ligne

`ProviderRouter.ask()` applique trois garde-fous :

1. fournisseur distant : refus immédiat si `online=False` ;
2. clé absente : refus, même en ligne ;
3. Ollama : refus si `base_url` n’est pas un loopback réel (`ipaddress.is_loopback`) tant que le mode en ligne est désactivé.

`net.is_loopback()` remplace la comparaison textuelle : `127.attacker.tld` n'est pas une adresse locale. `net.urlopen_allowed()` revérifie la cible à **chaque saut de redirection**, donc un serveur local ne peut pas renvoyer le prompt vers une machine distante. Aucun appel réseau n'est fait avant ces contrôles. En mode hors ligne, `ProxyHandler({})` est installé explicitement : sans cela, `http_proxy` envoyait même une requête `127.0.0.1` vers un proxy externe. Le mode est appliqué au routeur **et** au catalogue de modèles, y compris quand une préférence persistée est relue au démarrage.

### 2.5 Vision et monitoring

- `ScreenVision` démarre désactivée, uniquement par action utilisateur.
- La capture passe par `mss`, l’OCR par Tesseract local. Aucune image n’est envoyée.
- Le thread s’arrête à la fermeture de la fenêtre.
- Le monitoring utilise `psutil` local. Aucune machine distante n’est scannée.
- Le buffer OCR est borné à 5000 caractères.

### 2.6 Installation de modules

Aucune installation au démarrage ni au clic sur une fonctionnalité manquante. Le gestionnaire affiche les dépendances manquantes, demande une confirmation dédiée, lance `sys.executable -m pip install -e .[extra]` sans shell, puis revérifie imports et binaires.

Depuis la phase 3, une opération longue tourne dans `TaskRegistry` : le pont répond immédiatement `task_started`, expose `get_tasks()` / `cancel_task()` et diffuse `task:progress`, `task:done`, `task:failed`, `task:cancelled`. Une seule tâche durable à la fois (`task_busy` sinon). L'annulation est coopérative et interrompt réellement le processus pip. Le premier lancement ne rapporte `onboarding_done` que si **tous** les profils sont vérifiés prêts ; sinon `onboarding_partial` liste explicitement les échecs.

### 2.7 Interface et surface JavaScript

Toutes les méthodes du pont renvoient un JSON valide. Les erreurs sont structurées et sans traceback. Les états visuels proviennent du `EventBus`; aucune valeur de démonstration n'est affichée comme réelle. Le mode `APERÇU` est explicite quand le pont pywebview est absent.

La fenêtre est créée avec `js_api=None` : aucun objet Python n'est confié à pywebview. La surface est **40 fonctions nommées** enregistrées une par une avec `Window.expose()` (`PUBLIC_METHODS` dans `bridge.py`). Chaque fonction est une fermeture sans `__self__` et sans attribut : `js_bridge_call()` de pywebview 5.4 résout les chemins imbriqués, mais il n'y a aucun chemin à résoudre. Les attributs internes du contrôleur (assistant, modules, mémoire, tasks, hotkey…) sont privés et non exposés. Un test de contrat appelle le vrai `webview.util.js_bridge_call()` et vérifie que `assistant.handle`, `modules.install`, `memory.path.unlink` et `wait_task` sont refusés.

La fenêtre charge le build via le serveur HTTP **loopback intégré** de pywebview (`webview.start(http_server=True)`, les modules ES ne sont pas chargeables depuis `file://`). pywebview 5.4 n'a **pas** d'option `ALLOWED_ORIGINS` : cette clé n'existe pas dans `webview.settings` et toute tentative d'écriture lève `KeyError`. L'isolation est donc assurée par trois mécanismes réels et testés :

1. `js_api=None` + `Window.expose()` (surface nommée ci-dessus) ;
2. un garde installé avant la création de la fenêtre sur `EdgeChrome.on_navigation_start` et `on_new_window_request` : toute cible hors de l'origine exacte `http://127.0.0.1:<port>/` du serveur local est annulée, y compris `file:`, `data:`, `javascript:`, un autre port, un autre hôte ou des identifiants forgés. `about:blank` reste autorisé ; les demandes de nouvelle fenêtre sont soit ramenées sur l'origine, soit refusées. Sous Windows, `webview.start(gui="edgechromium")` est forcé et l'absence du garde/WebView2 fait échouer le démarrage au lieu de replier silencieusement sur MSHTML.
3. une CSP stricte dans le build (`default-src 'none'`, `script-src 'self'`, `connect-src 'none'`, aucun `file:`, aucun script inline).

Le champ `token` injecté par pywebview dans `window.pywebview.api` n'est **pas** vérifié par `js_bridge_call()` dans la version 5.4 : il ne doit jamais être présenté comme une protection. Les appels du pont sont sérialisés par un `RLock` ; un appel qui ne peut pas l'obtenir répond `busy` plutôt que de bloquer l'interface. `get_events()` reste disponible pour suivre la progression. Les boutons de fenêtre appellent `window_control(action)`, qui n'accepte que `minimize`, `maximize` et `close` et ne transmet jamais de méthode arbitraire.

### 2.8 Outils locaux et audit

- `tools.py` n'appelle aucun shell. Les écritures restent dans le dossier de données Jarvis.
- `search()` ne fait que lire, refuse les liens symboliques, les fichiers > 1 Mo et plafonne à 5000 fichiers.
- Chaque écriture renvoie un jeton d'annulation ; pour une note, il porte la taille et l'empreinte du texte écrit, et `undo()` refuse un jeton devenu obsolète au lieu de tronquer une écriture postérieure.
- `audit.py` enregistre propositions, confirmations, annulations et résultats. Les motifs de clés et tokens sont masqués avant écriture.
- Une mission n'utilise qu'une allowlist de quatre outils d'écriture (`note`, `task_add`, `reminder`, `calendar`).
- Le téléchargement d'un modèle Ollama exige un jeton de confirmation du pont ; une phrase seule ne déclenche rien. Le succès n'est annoncé qu'après lecture du corps de `/api/pull` **et** vérification de la présence du modèle dans `/api/tags` ; `JARVIS_DISABLE_OLLAMA` rend le catalogue inerte.
- Le raccourci global est opt-in : sans activation explicite, aucun hook clavier n'est installé.

## 3. Tests de garde-fou

- `tests/test_assistant.py` : confirmations, annulation, shell refusé, mission sans exécution, événements, proposition périmée ou remplacée par un autre tour, `/mission next` sans jeton en mode bureau.
- `tests/test_providers.py` : fournisseurs distants bloqués hors ligne, clé requise, Ollama distant refusé, flux interrompu après des tokens sans réponse inventée, nom de modèle validé sur toutes les entrées.
- `tests/test_models.py` : Ollama désactivé sans requête réseau, base distante bloquée hors ligne, téléchargement vérifié contre le catalogue local, noms invalides refusés.
- `tests/test_bridge.py` : contrat JSON de chaque méthode, erreurs sans traceback, appel unique de sauvegarde de clé, jetons liés/expirés/à usage unique, texte `oui`/`confirmer` refusé par le pont, sérialisation des appels, tâches uniques/progressives/annulables, contrôles de fenêtre limités à trois actions.
- `tests/test_bridge_surface.py` : contrat exécuté avec le vrai `js_bridge_call()` de pywebview ; seuls les 40 noms autorisés sont atteignables.
- `tests/test_navigation.py` : origine loopback exacte, annulation des navigations externes, refus des nouvelles fenêtres, idempotence du garde.
- `tests/test_modules.py` : échecs d'installation enregistrés, premier lancement partiel jamais annoncé comme réussi, annulation non créditée comme succès.
- `tests/test_assistant.py` : exception fournisseur sans réponse inventée ni secret dans les événements.
- `tests/test_net.py` : loopback réel, redirections revalidées, aucune ouverture de socket hors périmètre.
- `tests/test_desktop.py` : journal masqué, `js_api=None`, expose nommé, attachement de la fenêtre, `http_server=True` au démarrage, réglages pywebview existants seulement, refus de démarrer sans WebView2 sous Windows, nettoyage à la fermeture.
- `ui/tests/api.test.mjs` : le mode APERÇU suit la présence réelle du pont au moment de l'appel, y compris quand pywebview est injecté après le chargement du module ; une méthode absente n'est pas remplacée par une réponse de démonstration.
- `ui/tests/stream.test.mjs` : les tokens vont à la plus ancienne bulle encore en flux, jamais à une réponse terminée ou à un envoi ultérieur.
- `tests/test_telegram.py` : aucun token dans les journaux d'erreur.
- `tests/test_core.py` : allowlist, mémoire sans secret, configuration Telegram.
- `tests/test_modules.py` : installation confirmée, profils cohérents avec `pyproject.toml`.
- `tests/test_capabilities.py` : annulations liées à l'écriture visée, mission en échec jamais annoncée réussie, événement de tâche unique après arrêt, désinstallation et premier lancement vérifiés, cycle de vie OCR et raccourci désactivé.
- `tests/test_architecture.py` : aucun endpoint IA dans le frontend, aucun secret versionné, build sans compteur factice.
- `tests/test_waves.py` : audit masqué, outils réversibles, mission confirmée étape par étape, VAD déterministe, streaming Ollama, raccourci opt-in, contrat JSON des nouvelles méthodes.

## 4. Limites actuelles

- Pas de chiffrement de `memory.json` : il contient uniquement des préférences et faits validés, jamais de secret.
- Pas de canal audio chiffré spécifique : la capture reste dans le processus local.
- Le bot Telegram est optionnel et exige `TELEGRAM_BOT_TOKEN` + `TELEGRAM_ALLOWED_USER_IDS`.
- L’automatisation souris/clavier autonome n’est pas implémentée.
- Les rappels ne déclenchent pas encore de notification Windows à l'heure dite.
- Le streaming n'est actif que pour Ollama ; les fournisseurs distants répondent en un bloc.
- Les faits mémorisés ne sont pas injectés dans le prompt : la mémoire reste un affichage local, pas une consigne pour le modèle.
- `keyring` est une dépendance optionnelle (`extra secrets`) : sans elle, le coffre système est indisponible avec un message générique.
- Les tests d'interaction Playwright ne sont pas encore versionnés dans le dépôt.
- Le poste Windows cible doit encore être validé manuellement (WebView2, périphériques, coffre système, Tesseract). Les tests Linux ne prouvent pas le comportement réel de `NavigationStarting` ni la fermeture de la fenêtre.
- `wait_task` reste appelable depuis Python (tests et tâches internes) mais est exclu de la surface JavaScript.

## 5. En cas d’incident

1. Couper l’OCR et la parole depuis l’interface.
2. Fermer la fenêtre : `desktop.py` nettoie vision et parole.
3. Vérifier `git status` et ne jamais committer un fichier suspect.
4. Si une clé a été exposée, la révoquer chez le fournisseur puis la remplacer via le coffre système.
5. Ajouter un test reproduisant le cas avant de corriger.
