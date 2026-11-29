# Programme de stabilisation — 29 novembre 2026

Ce document suit les huit chantiers dans l'ordre imposé. Chaque chantier est clos seulement quand l'état initial, l'analyse, les fichiers, le plan, les tests positifs/négatifs, les critères d'acceptation et les limites sont écrits. **Un test unitaire vert ne prouve pas qu'une fonctionnalité est sécurisée** : la validation Windows/WebView2 reste séparée et obligatoire dans [`VALIDATION_WINDOWS.md`](VALIDATION_WINDOWS.md).

## État initial commun

- Dépôt : `https://github.com/ANDEMIrayhane/jarvis.git`, cloné dans `/content/jarvis`, branche `main` locale.
- Tests annoncés dans `CONTEXTE.md` : 103. Tests réellement exécutés à la reprise : **99 passed** (`python3 -m pytest -q`). L'écart est signalé, pas comblé par une estimation.
- Aucune modification de production sans test de garde-fou correspondant.
- Aucun push, aucun déploiement, aucune validation Windows effectuée par les agents.

---

## Chantier 1 — Sécurité du bridge (surface publique minimale)

### État initial

`desktop.py` passait `js_api=DesktopApi()` à `webview.create_window()`. pywebview 5.4 explore récursivement les attributs publics via `get_functions()` et résout les chemins imbriqués via `js_bridge_call()` (`get_nested_attribute`). Reproduction sur un worktree du HEAD d'origine : **853 fonctions atteignables** depuis JavaScript, dont `assistant.handle`, `assistant.actions.execute`, `assistant.missions.next`, `modules.install`, `modules.uninstall`, `models.pull_ollama`, `assistant.providers.credentials.get`, `assistant.memory.path.write_text`, `assistant.memory.path.unlink`, `assistant.memory.path.read_text`. Le champ `token` injecté par pywebview n'est pas vérifié par `js_bridge_call()` : ce n'était donc pas une protection.

### Analyse

- La frontière de sécurité doit être la liste de noms exposés, pas la visibilité des attributs Python (les attributs privés sont toujours résolvables par `getattr` dans pywebview).
- `Window.expose()` n'enregistre qu'une fonction par nom ; une fonction-closure n'a ni `__self__`, ni attribut navigable. `js_api=None` supprime l'objet complet de la surface.
- `http_server` n'existe pas dans `create_window()` 5.4 (seulement dans `start()`) : l'ancien code levait `TypeError` puis retombait silencieusement en `file://`.
- `ALLOWED_ORIGINS` n'existe pas dans `webview.settings` (ImmutableDict) : l'écriture lève `KeyError`.

### Fichiers

`src/jarvis/bridge.py`, `src/jarvis/desktop.py`, `tests/test_bridge.py`, `tests/test_desktop.py`, `tests/test_bridge_surface.py` (nouveau), `pyproject.toml`.

### Plan

1. Privatiser les douze attributs internes de `DesktopApi` (`_bus`, `_tasks`, `_settings`, `_assistant`, `_monitor`, `_vision`, `_microphone`, `_apps`, `_modules`, `_hotkey`, `_barge_in`, `_models`).
2. Définir `PUBLIC_METHODS` et `build_bridge()` : fermetures nommées, vérification explicite des méthodes manquantes.
3. Créer `js_api=None`, appeler `window.expose(*bridge.values())`, échouer si `expose` est absent.
4. Déplacer `http_server=True` dans `webview.start()`, ajouter `shutdown()`, nettoyer à la fermeture.
5. Ajouter `pywebview` aux dépendances `dev` pour que le test de contrat tourne en CI.

### Tests

- Positifs : les 39 noms sont exposés ; chaque fonction est appelable et renvoie du JSON ; `get_events()` et `get_tasks()` restent disponibles.
- Négatifs : `js_bridge_call(..., 'assistant.handle')`, `modules.install`, `memory.path.unlink`, `wait_task` renvoient `method_not_found` ; absence de `Window.expose` lève une erreur ; `ALLOWED_ORIGINS` absent des réglages ; `http_server` absent de `create_window()` mais présent dans `start()`.

### Critères d'acceptation

Surface réduite de 853 à 39 noms, contrat vérifié avec le vrai `js_bridge_call()` de pywebview 5.4 (pas un faux), aucun objet Python transmis, erreur explicite au lieu d'un repli silencieux.

### Limites

Validation Windows non faite : WebView2 réel, pythonnet, `python.exe` vs `pythonw.exe`, fermeture effective. Le nombre 39 est un maximum autorisé, pas une preuve que chaque méthode est sûre.

---

## Chantier 2 — WebView2 sécurisé (origines et navigation)

### État initial

`docs/SECURITY.md` affirmait `ALLOWED_ORIGINS = []`, clé inexistante en pywebview 5.4. Aucune protection de navigation n'était installée : un lien ou une redirection pouvait changer la page chargée. Le moteur utilisé n'était pas forcé ; un repli MSHTML restait possible.

### Analyse

- `webview.settings` est un `ImmutableDict` : seules les clés existantes sont modifiables. Il n'existe pas d'événement de navigation portable dans l'API publique de pywebview.
- Edge Chromium expose `WebView2.NavigationStarting` et `NewWindowRequested`. pywebview 5.4 abonne déjà ses propres gestionnaires dans `EdgeChrome.__init__` ; le patch de classe doit donc être installé **avant** `create_window()`.
- Origine réelle : `Window._url_prefix` (`http://127.0.0.1:<port>/`) fourni par le serveur loopback. Comparer hôte **et** port, schéma http uniquement, sans identifiants.
- CSP du build : `file:` n'est pas une source nécessaire puisque le contenu est servi en HTTP ; le retirer réduit la surface.

### Fichiers

`src/jarvis/navigation.py` (nouveau), `src/jarvis/desktop.py`, `ui/vite.config.ts`, `tests/test_navigation.py` (nouveau), `tests/test_desktop.py`, build `src/jarvis/web/` régénéré.

### Plan

1. `is_safe_target(target, origin)` : pure et testable, refuse tout sauf l'origine exacte et `about:blank`/`about:srcdoc`.
2. `install_navigation_guard(edge_module)` : patch idempotent de `EdgeChrome.on_navigation_start` et `on_new_window_request`, annulation via `args.set_Cancel(True)` / `set_Handled(True)`.
3. Sous Windows uniquement : installer le garde avant `create_window()`, forcer `webview.start(gui="edgechromium")`, refuser de démarrer (`SystemExit`) si WebView2 est indisponible.
4. Retirer `file:` de la CSP du build et reconstruire l'interface.

### Tests

- Positifs : même origine (avec chemin et fragment), `about:blank`, patch idempotent, nouvelle fenêtre de même origine ramenée dans la fenêtre.
- Négatifs : autre port, `localhost`, `https:`, `file:`, `data:`, `javascript:`, `ftp:`, identifiants forgés, URL vide, origine inconnue ; navigation externe annulée ; nouvelle fenêtre externe refusée ; absence de WebView2 → `SystemExit`.

### Critères d'acceptation

Aucune protection fictive dans la documentation ; origine comparée sur le serveur loopback réel ; repli MSHTML supprimé ; CSP sans `file:` ; 140 tests verts à la fin du chantier.

### Limites

Les tests s'exécutent sur une classe factice : ils prouvent la politique, pas le comportement de .NET/WebView2. La validation réelle des événements `NavigationStarting` et `NewWindowRequested` reste à cocher sur Windows.

---

## Chantier 3 — Confirmations (jetons liés, à usage unique)

### État initial

Les opérations durables du pont (`install_module`, `pull_model`, `mission_next`, etc.) exigeaient déjà des jetons. Deux contournements restaient ouverts :

1. `assistant.handle("éteins le pc")` puis `send_message("oui")` exécutait l'action, parce que le texte du pont était accepté comme confirmation ;
2. `send_message("/mission next")` appelait `MissionRunner.next(confirmed=True)` : une étape s'exécutait sans jeton.

### Analyse

Le texte qui traverse le pont n'est pas une preuve de geste humain. La confirmation doit être un appel dédié, avec un jeton opaque lié à l'action, consommé une seule fois côté Python. Le registre doit être partagé entre le pont et le moteur conversationnel pour que la proposition et l'exécution parlent du même jeton. Une proposition doit devenir caduque au prochain tour et après un délai court.

### Fichiers

`src/jarvis/confirmations.py` (nouveau), `src/jarvis/assistant.py`, `src/jarvis/bridge.py`, `ui/src/App.tsx`, `ui/src/api.ts`, `ui/src/types.ts`, `tests/test_assistant.py`, `tests/test_bridge.py`, build régénéré.

### Plan

1. `ConfirmationRegistry` : `issue(fingerprint)` / `consume(token, fingerprint)`, TTL 5 min, 64 jetons max, verrou, jeton ≥ 128 caractères refusé.
2. `DesktopApi` construit `JarvisAssistant(..., confirmations=registry, allow_text_confirmation=False)` ; suppression du registre local dupliqué.
3. `AssistantReply.confirmation_token` ; `assistant.execute_action()` ; `/mission next` ne peut qu'informer en mode bureau.
4. Nouvelle méthode de pont `confirm_action(action, token)` ajoutée à `PUBLIC_METHODS` et au build des fermetures.
5. Frontend : `pendingToken` dans l'état, `confirmPending()` appelle `confirm_action` avec le jeton ; l'APERÇU renvoie un jeton factice explicite.
6. `cancel_shutdown` rejoint l'allowlist des actions confirmées (plus d'exécution directe depuis une phrase).

### Tests

- Positifs : proposition émet un jeton ; `confirm_action("shutdown", jeton)` exécute une fois ; annulation textuelle fonctionne ; `/mode` et les commandes non sensibles restent disponibles.
- Négatifs : `send_message("confirmer")` n'exécute rien ; jeton `True`, jeton d'une autre action, jeton rejoué, `/mission next` sans bouton, proposition après un autre tour ou après 120 s : tout est refusé sans toucher au compteur d'actions.

### Critères d'acceptation

Aucune action système ni étape de mission exécutable par du texte venant du pont ; jetons liés et à usage unique ; surface JavaScript portée à 39 noms ; 147 tests verts ; build UI OK.

### Limites

Le bot Telegram garde la confirmation textuelle pour les utilisateurs autorisés : à valider séparément si cette surface est activée. Le clic réel sur le bouton « Confirmer » dans WebView2 reste à valider sur Windows.

---

## Chantiers 4 à 8

À remplir au fur et à mesure, sans anticiper un résultat non mesuré.

| Chantier | Sujet | État |
|---|---|---|
|4|Interface : mode APERÇU dynamique et contrôles de fenêtre|À faire|
|5|IA et mémoire : fournisseurs, streaming, faits|À faire|
|6|Capacités : modules, outils, missions|À faire|
|7|Intégration : CI, build reproductible, scripts Windows|À faire|
|8|Validation finale et bilan|À faire|
