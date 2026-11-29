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

Surface réduite de 853 à 39 noms à l'issue du chantier (40 après l'ajout contrôlé de `window_control` au Chantier 4), contrat vérifié avec le vrai `js_bridge_call()` de pywebview 5.4 (pas un faux), aucun objet Python transmis, erreur explicite au lieu d'un repli silencieux.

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

## Chantier 4 — Interface (APERÇU dynamique et contrôles de fenêtre)

### État initial

`ui/src/api.ts` définissait `export const isDemo = !window.pywebview` au chargement du module. pywebview injecte son API et émet `pywebviewready` **après** ce chargement (`webview/js/finish.js`) : l'interface pouvait donc rester en APERÇU alors que le pont était connecté, et `callApi()` renvoyait des réponses de démonstration à la place du backend. Par ailleurs, les trois boutons de la barre de titre appelaient `api.minimize`, `api.window_minimize` ou equivalents, méthodes absentes de la surface : ils affichaient une erreur « Contrôle de fenêtre non exposé ».

### Analyse

- La présence du pont doit être évaluée **au moment de l'appel**, pas à l'import, sinon des données fictives risquent d'être prises pour des mesures réelles.
- Les contrôles de fenêtre doivent passer par une seule méthode de pont validée côté Python ; deviner un nom de méthode côté JavaScript recrée une surface dynamique non maîtrisée.
- pywebview 5.4 fournit `Window.minimize()`, `maximize()`, `restore()`, `destroy()`, mais aucune API JavaScript native.

### Fichiers

`ui/src/api.ts`, `ui/src/App.tsx`, `ui/package.json`, `ui/tests/api.test.mjs` (nouveau), `src/jarvis/bridge.py`, `src/jarvis/desktop.py`, `tests/test_bridge.py`, `tests/test_desktop.py`, `tests/test_architecture.py`, build régénéré.

### Plan

1. Remplacer la constante `isDemo` par `hasBridge()` ; `callApi()` teste le pont à chaque appel.
2. Dans `App.tsx`, état `demo` resynchronisé sur l'événement `pywebviewready` ; masquer les boutons de fenêtre en APERÇU.
3. Ajouter `window_control(action)` à `DesktopApi` avec allowlist de trois actions, attacher la fenêtre via `_attach_window()` (privé, non exposé), puis exposer la 40e fonction nommée.
4. Ajouter une suite `node --test` sur le vrai module TypeScript pour couvrir l'injection tardive du pont.

### Tests

- Positifs : pont présent dès l'import ; pont injecté après l'import ; `minimize`/`maximize`/`restore`/`close` transactionnels ; `pywebviewready` déclaré dans l'application ; APERÇU explicite sans pont.
- Négatifs : méthode absente du pont → `bridge_error`, jamais une réponse de démonstration ; action de fenêtre inconnue → `unknown_action` ; aucune fenêtre attachée → `window_unavailable` ; une classe factice qui lève sur tout attribut interdit vérifie qu'aucune méthode arbitraire n'est appelée ; plus de constante `isDemo` dans le code source.

### Critères d'acceptation

Aucune donnée d'aperçu servie quand le pont est présent, y compris après une injection tardive ; 150 tests Python + 4 tests UI verts ; `tsc --noEmit` et build Vite OK ; surface portée de 39 à 40 noms explicitement.

### Limites

Les tests Node utilisent un `window` factice : ils prouvent la logique de `callApi`, pas l'injection réelle de WebView2. Le bouton « Agrandir » se base sur l'attribut `maximized` de pywebview, qui peut se désynchroniser si l'utilisateur agrandit via la barre de titre native : à observer pendant la validation Windows.

---

## Chantier 5 — IA et mémoire (fournisseurs, streaming, faits)

### État initial

L'audit en lecture seule a relevé sept défauts vérifiables et deux fonctionnalités partielles :

- `net.py` construisait son ouvreur avec `request.build_opener(GuardedRedirect(...))`, qui conserve le `ProxyHandler` par défaut : avec `http_proxy` positionné, une requête vers `127.0.0.1` passait par le proxy alors que le contrôle d'URL disait « loopback seulement ».
- `/mode offline` ne changeait que `ProviderRouter` ; `DesktopApi` continuait à construire `ModelCatalog(online=self._settings.online)` depuis les variables d'environnement, donc la liste et le téléchargement de modèles distants restaient possibles.
- `_ollama_stream` avalait une exception survenue après l'émission de tokens et renvoyait le texte collecté comme réponse complète.
- `MemoryStore` modifiait ses données en RAM avant l'écriture : un disque plein laissait le fait affiché dans le tableau de bord jusqu'au redémarrage. Son filtre ne refusait que des mots-clés (`token`, `secret`, …) et acceptait des clés réelles comme `sk-proj-…`.
- `configure_provider()` validait le fournisseur mais pas le nom du modèle, interpolé brut dans l'URL Gemini, contrairement à `set_model()`.
- La préférence de mode était écrite par `/mode` mais jamais relue.
- `JARVIS_DISABLE_OLLAMA` était respecté par le routeur mais ignoré par le catalogue de modèles.
- Côté interface, les tokens étaient ajoutés à la dernière bulle `streaming`, pas à la plus ancienne : deux envois rapides pouvaient mélanger les réponses.
- Les faits mémorisés n'étaient injectés nulle part dans le prompt (fonctionnalité partielle), et `keyring` reste une dépendance optionnelle sans code d'erreur distinct (dépendance manquante).

### Analyse

- Une cible loopback vérifiée sur l'URL ne garantit pas un transport local : en mode hors ligne, aucun `ProxyHandler` ne doit être installé.
- Le mode est une propriété globale : routeur **et** catalogue doivent suivre la même valeur, y compris après restauration d'une préférence persistée.
- Des tokens déjà diffusés ne transforment pas une flux interrompu en réponse : `ask()` doit renvoyer `None`, émettre `provider:error` et l'assistant doit répondre en erreur.
- Une écriture mémoire n'est publiable qu'après persistance réussie ; le filtre de secrets doit reconnaître des formats de clés, pas seulement des mots.
- Le pont sérialise `send_message` : les tokens d'une réponse appartiennent à la plus ancienne bulle encore en flux.

### Fichiers

`src/jarvis/net.py`, `providers.py`, `assistant.py`, `memory.py`, `models.py`, `audit.py`, `config.py`, `bridge.py`, `ui/src/stream.ts` (nouveau), `ui/src/App.tsx`, build régénéré ; tests `test_net.py`, `test_providers.py`, `test_assistant.py`, `test_bridge.py`, `test_core.py`, `test_models.py` (nouveau), `ui/tests/stream.test.mjs` (nouveau).

### Plan

1. Installer explicitement `ProxyHandler({})` hors ligne ; laisser le comportement par défaut en ligne.
2. Valider le nom de modèle sur les deux chemins d'entrée ; faire remonter les avertissements du routeur à l'assistant via `on_error`.
3. Appliquer le mode au catalogue depuis le pont et au démarrage depuis la préférence persistée ; respecter `JARVIS_DISABLE_OLLAMA` dans le catalogue ; vérifier le corps de `/api/pull` puis la présence du modèle avant d'annoncer un téléchargement réussi.
4. Réécrire la mémoire en copie avec publication après `_save()` réussi, verrou partagé par fichier, temporaire unique, filtre de formats de secrets et plafond appliqué au chargement.
5. Remplacer le défaut `allow_text_confirmation=True` par `False` pour tout usage hors pont.
6. Extraire `appendToken()` côté interface et cibler la plus ancienne bulle en flux.

### Tests

- Positifs : téléchargement vérifié par `/api/tags` ; modèle valide accepté ; réponse complète inchangée ; préférence de mode relue au démarrage ; faits ordinaires mémorisés ; attribution des tokens à la première bulle.
- Négatifs : aucun proxy installé hors ligne (et proxy par défaut conservé en ligne) ; flux interrompu ou callback de token défaillant → `None` + `provider:error` + `assistant:done.ok=False` + réponse d'erreur ; nom de modèle avec `?`, `#`, `/`, `@` refusé ; échec d'écriture mémoire sans mutation ; clés OpenAI, Anthropic, GitHub et AWS, JWT et clé privée refusées par la mémoire et masquées dans l'audit ; `JARVIS_DISABLE_OLLAMA` sans aucune requête réseau ; base distante bloquée hors ligne ; corps `/api/pull` en erreur non annoncé comme installé ; confirmation texte refusée par défaut hors pont.

### Critères d'acceptation

176 tests Python + 7 tests UI verts ; `tsc --noEmit` et build Vite OK ; `compileall` OK ; aucun téléchargement ni appel distant annoncé sans vérification ; aucune réponse tronquée présentée comme complète.

### Limites

Aucun test ne prouve le comportement réel d'un proxy Windows : le test vérifie la liste des handlers installés. L'injection des faits dans le prompt n'est pas implémentée : la mémoire reste un affichage local, pas une consigne donnée au modèle ; l'ajouter sans délimitation et contrôle explicites serait une nouvelle fonctionnalité, pas une stabilisation. Le coffre `keyring` reste optionnel : sans l'extra `secrets`, l'enregistrement de clé échoue avec un message générique.

---

## Chantier 6 — Capacités (modules, outils, missions, tâches)

### État initial

L'audit en lecture seule a confirmé neuf défauts :

- le jeton d'annulation d'une note n'était qu'un offset octet : le rejouer après une écriture postérieure tronquait aussi la nouvelle note ;
- `MissionRunner.undo()` retirait le jeton avant d'appeler `tools.undo()` et réécrivait l'état même quand l'annulation échouait ;
- démarrer une mission vidait la liste des jetons réversibles de la précédente ;
- une mission dont une étape avait échoué était quand même annoncée « terminée » avec `mission_completed` ;
- `TaskRegistry.cancel()` émettait `task:cancelled` avant l'arrêt réel puis une seconde fois à la fin, et forçait `status="cancelled"` même lorsque le travail avait renvoyé un succès vérifié ;
- une désinstallation était dite « vérifiée » sur le seul code de retour de pip ;
- le manifeste de premier lancement était marqué terminé avant les installations, donc même après échec ou annulation ;
- `has_profile()` acceptait une casse différente mais `_find()` était exact : `complete_onboarding(["HOTKEY"])` levait `ValueError` après confirmation ;
- `ScreenVision.start()` annonçait `enabled=True` avant de vérifier les dépendances, `stop()` ne rejoignait pas le thread, et un redémarrage rapide ne relançait rien ; `HotkeyManager.stop()` ne désenregistrait pas un registre injecté.

### Analyse

- Un jeton d'annulation doit prouver l'écriture visée (taille + empreinte), pas seulement sa position.
- L'état d'une mission ne peut changer que si l'annulation a réussi ; le jeton doit rester disponible sinon.
- Un rapport global est un succès seulement si toutes les étapes ont réussi.
- L'événement final d'une tâche doit être émis une fois, après l'arrêt, et refléter le résultat vérifié.
- « Désinstallé et vérifié » exige que le module ne soit plus détecté après pip.
- Le manifeste n'est marqué terminé qu'après vérification de **tous** les profils, y compris ceux qu'une annulation a laissés non traités.
- L'OCR ne publie `enabled=True` qu'après une lecture réussie ; l'arrêt rejoint le thread et laisse un état désactivé.
- Un raccourci injecté doit être désenregistré, et son callback rester inerte après arrêt.

### Fichiers

`src/jarvis/tools.py`, `missions.py`, `tasks.py`, `module_manager.py`, `vision.py`, `hotkey.py` ; tests `tests/test_capabilities.py` (nouveau).

### Plan

1. Jeton `note` lié à la taille et à l'empreinte du contenu écrit, avec refus des anciens jetons non prouvés.
2. Jetons de mission appariés à leur mission, conservés en cas d'échec d'annulation, et clôture explicite en `failed` si une étape a échoué.
3. Événement `task:*` final unique, émis par `_run()` ; succès vérifié prioritaire sur une annulation demandée.
4. Vérification réelle après désinstallation ; manifeste écrit en deux temps (`set_selection` / `mark_onboarding`) ; normalisation de la casse des profils.
5. Cycle de vie de la vision verrouillé avec jointure du thread, test d'injection `capture`, et désactivation du raccourci injecté.

### Tests

- Positifs : annulation d'une note sans toucher à la suivante ; annulation de mission après échec d'annulation ; mission avec étape en échec close en `failed` ; tâche vérifiée avec annulation concurrente rapportée `done` ; redémarrage OCR effectif ; sélection `HOTKEY` traitée normalement.
- Négatifs : rejeu d'un jeton de note refusé (`undo_stale`) ; ancien jeton `note:0` refusé ; mission annoncée échouée et non `mission_completed` ; annulation de tâche sans événement prématuré ni double événement ; pip à code 0 avec module encore détecté → `uninstall_unverified` ; échec ou annulation du premier lancement → `onboarding_done=False` ; OCR sans dépendance non annoncé actif ; callback de raccourci inerte après `stop()`.

### Critères d'acceptation

189 tests Python verts ; aucun succès annoncé sans vérification de l'effet réel ; aucune annulation réutilisable au-delà de l'écriture visée ; `compileall` OK ; interface inchangée (aucun rebuild nécessaire).

### Limites

Les tests de vision utilisent une sonde `capture` injectée : ils prouvent la logique de cycle de vie, pas l'OCR Tesseract réel sous Windows. L'empreinte d'une note protège contre une écriture postérieure, pas contre une modification de même longueur et même contenu (cas pratiquement indiscernable sans journal d'intégrité versionné).

---

## Chantier 7 — Intégration (CI, build reproductible, scripts Windows)

### État initial

La CI déclarait 103 tests puis n'exécutait que le backend avant le build : les 7 tests UI n'étaient jamais lancés, la branche `stabilisation/**` n'était pas couverte, et les extras nécessaires aux tests (`desktop`, `monitor`, `secrets`) n'étaient pas installés. `INSTALLER.bat` tolérait un `npm install` de repli après échec de `npm ci`, ce qui rendait l'installation non reproductible et pouvait masquer une divergence du lockfile. Aucun test ne vérifiait que les fichiers du build versionnés correspondaient encore à `index.html`.

### Analyse

Une intégration fiable doit exécuter **les deux** suites sur chaque branche de travail concernée, avec les mêmes dépendances que le poste cible, puis échouer si le build régénère des fichiers non commités. L'installateur Windows doit utiliser uniquement `npm ci` et échouer avant création des lanceurs si les tests UI ne passent pas.

### Fichiers

`.github/workflows/ci.yml`, `INSTALLER.bat`, `tests/test_architecture.py` ; documentation : `README.md`, `CONTEXTE.md`, `docs/VALIDATION_WINDOWS.md`.

### Plan

1. Ajouter `stabilisation/**` aux branches CI, des permissions en lecture seule et les extras Python requis.
2. Ajouter l'étape `npm run test` avant `npm run build`, puis le contrôle `git diff --exit-code -- src/jarvis/web`.
3. Supprimer le repli `npm install` de l'installateur, ajouter les tests UI comme condition de création des lanceurs et vérifier la présence de `index.html`.
4. Ajouter trois garde-fous de test : couverture CI, reproductibilité de l'installateur, présence des assets référencés par le build.

### Tests

- Positifs : 192 tests Python verts ; 7 tests UI verts ; `npm run build` OK ; `git diff --exit-code -- src/jarvis/web` OK après regeneration ; fichiers `.bat` toujours en CRLF.
- Négatifs : CI sans `npm run test`, sans couverture `stabilisation/**` ou avec un `npm install` de repli → échec des tests d'architecture ; asset référencé absent → échec du test de build.

### Critères d'acceptation

Aucun test UI contourné ; aucune installation non reproductible silencieuse ; build régénéré sans différence ; CRLF conservés ; `compileall` et `git diff --check` OK.

### Limites

Lors de la rédaction du chantier 7, la configuration CI n'avait été vérifiée que localement, par lecture et par les tests d'architecture : **le workflow n'avait pas été exécuté sur GitHub**, aucun push n'ayant encore été fait. Le push de la branche puis sa fusion dans `main` ont été autorisés et effectués ensuite : les runs GitHub correspondants sont verts, `46292225471` (branche) et `46314227139` (`main`). `INSTALLER.bat` n'a pas été exécuté sur Windows : seul son contenu et son encodage ont été contrôlés.

---

## Chantier 8 — Validation finale et bilan

### État initial

Avant le programme : 99 tests réellement exécutés contre 103 annoncés, surface JavaScript mesurée à 853 fonctions atteignables, `js_api=DesktopApi()`, retombée silencieuse en `file://`, objets Python imbriqués exposés, confirmations contournables par texte, APERÇU statique, succès d'IA annoncés sans vérification, annulations réversibles par offset, et CI partielle.

### Analyse

Le dépôt est désormais cohérent sur trois plans mesurables : une surface publique explicite et fermée, des rapports d'état liés à des effets réellement vérifiés, et des suites de tests exécutées sur les deux langages du projet. Ces constats restent **des preuves de code**, pas des preuves d'exécution sur le poste cible : WebView2, pythonnet, micro, Piper, Tesseract, `keyring`, scaling et fermeture réelle ne peuvent pas être inférés d'un test Ubuntu.

### Fichiers

Aucun nouveau fichier source : ce chantier clôt le rapport dans ce document et aligne `README.md`, `CONTEXTE.md` et `docs/VALIDATION_WINDOWS.md` sur les mesures finales.

### Plan

1. Rejouer l'ensemble des vérifications reproductibles en local.
2. Consigner les huit chantiers, les commits locaux et la frontière entre preuve automatisée et validation humaine.
3. Laisser la publication bloquée jusqu'à la check-list Windows signée.

### Tests

- Positifs : **192 tests Python** verts ; **7 tests UI** verts ; `python3 -m compileall -q src` OK ; `npm run build` OK ; `git diff --exit-code -- src/jarvis/web` OK ; `git diff --check` OK ; surface JS contrôlée à 40 noms ; `js_api=None` et `wait_task` absent du pont dans les tests de contrat.
- Négatifs : les tests couvrent navigation externe et origine non loopback, ouverture de fenêtre, jetons non vérifiés, double confirmation, streaming interrompu, secrets refusés, annulations obsolètes, missions en échec, événements de tâche prématurés, désinstallation non vérifiée, premier lancement incomplet, OCR sans dépendance et raccourci désactivé.
- Non exécuté dans le cadre de ce rapport : `INSTALLER.bat` sur Windows, contrôle DOM headless après le dernier build UI, validation WebView2/périphériques sur poste réel. La CI GitHub a été exécutée après le rapport : runs `46292225471` (branche) et `46314227139` (`main`) verts.

### Critères d'acceptation

Chantiers 1 à 8 documentés avec état initial, analyse, fichiers, plan, tests positifs/négatifs, critères et limites. À la clôture du rapport : sept commits locaux sur `stabilisation/2026-11-29` (six pendant les chantiers 1 à 7, un pour ce rapport), aucun push ni fusion. Le 29 novembre 2026, sur autorisation humaine explicite, la branche a été poussée (`3c348dc`) puis fusionnée dans `main` (`9f81960`) ; aucun déploiement ni release n'a été effectué. `docs/VALIDATION_WINDOWS.md` reste entièrement non cochée et fait foi pour toute publication.

### Rapport de fin

| Commit | Chantier |
|---|---|
|`98817d8`|1 à 3 — pont, WebView2, confirmations|
|`9ca6e3e`|4 — APERÇU et contrôles de fenêtre|
|`16ef04b`|Documentation des commandes de confirmation|
|`5992903`|5 — IA, streaming et mémoire|
|`d3ab249`|6 — annulations liées et succès vérifiés|
|`67a4262`|7 — CI et installation reproductible|
| ce rapport |8 — rapport final et mise à jour des états|

Le bilan chiffré passe de 99 tests exécutés à 192 tests Python et 7 tests UI, sans ajout de bibliothèque inutile : les dépendances ajoutées correspondent à des contrats testés (`pywebview` en `dev`, extras déjà déclarés pour la CI). Aucune affirmation de sécurité ne repose sur un seul test unitaire : les invariants opposables sont dans `docs/SECURITY.md`, les limites dans chaque chantier, et les vérifications humaines dans `docs/VALIDATION_WINDOWS.md`.

### Limites bloquantes

Tant que le poste Windows cible n'a pas été validé, le travail est **stabilisé dans le code mais pas qualifié pour publication**. Les faits mémorisés restent un affichage local, non une consigne injectée dans le prompt. Le coffre `keyring` reste optionnel. Le contrôle DOM headless date de la phase précédente et doit être rejoué après les changements d'interface du Chantier 4. Aucun résultat présent ici ne remplace une signature humaine.
