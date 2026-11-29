# Contexte de travail — Jarvis

## 1. Mission

Jarvis est un assistant personnel vocal **local** pour Windows, destiné à un utilisateur francophone au Bénin. Il doit rester fonctionnel, compréhensible pour une personne non technique et sûr : dialogue, écoute, parole, OCR opt-in, télémétrie locale et missions contrôlées.

Dépôt privé : `https://github.com/ANDEMIrayhane/jarvis`. Branche de référence : `main`. La branche `refonte/assistant-local-2026` existe sur `origin` et pointe à `cec63ea`, un commit antérieur dont le contenu est déjà dans `main`. `main` a ensuite reçu la console tactique puis le pilotage audio réel ; aucune fusion distincte n'a été nécessaire pour la refonte initiale.

Cap produit (26 novembre 2026) : faire de Jarvis l'assistant personnel de toute personne qui l'installe, pas seulement un usage individuel. Cela impose une interface compréhensible par une personne non technique, tout en préservant le fonctionnement hors ligne et les confirmations explicites.

## 2. État au 29 novembre 2026 (stable, non validé sur Windows)

Chantiers 1 à 8 du programme de stabilisation documentés et terminés côté dépôt : surface du pont limitée à 40 fonctions nommées, garde de navigation WebView2 sur l'origine loopback, confirmations par jetons liés à usage unique, mode APERÇU synchronisé avec le pont réel et contrôles de fenêtre réels, garde-fou IA/mémoire (proxy hors ligne, streaming, persistance, secrets), annulations liées et succès vérifiés avant rapport, CI couvrant les deux suites et installation reproductible, rapport final des limites. **192 tests verts Python + 7 tests UI** (`cd ui && npm run test`), `compileall` OK, build UI OK. La branche a été poussée puis fusionnée dans `main` (`9f81960`) sur autorisation explicite du propriétaire ; la CI GitHub est verte sur la branche (`46292225471`) et sur `main` (`46314227139`). Aucun déploiement ni release n'a été fait. La check-list Windows reste entièrement à valider avant publication. Détail, analyses et limites : [`docs/STABILISATION_2026-11.md`](docs/STABILISATION_2026-11.md).

L'état historique suivant est conservé tel quel au 26 novembre 2026.

### État historique au 26 novembre 2026

La refonte complète est implémentée sur la branche de travail :

- backend découpé en modules à responsabilité unique, avec `EventBus` et `DesktopApi` dédiés ;
- pont JSON totalement couvert par des tests de contrat ;
- états d’interface réellement émis par le backend (`idle`, `listen`, `think`, `speak`, `error`) ;
- nouvelle console React/TypeScript/Vite/Motion/lucide, versions épinglées ;
- interruption Piper effective, OCR alimenté par `dashboard.vision.text`, compteurs réels ;
- offline gate renforcé : Ollama distant refusé hors ligne ;
- CI GitHub Actions ajoutée ;
- vagues 1 et 2 ajoutées : streaming Ollama, VAD et barge-in, modèles et voix pilotables, audit local, outils locaux, missions étape par étape et raccourci optionnel ;
- événements `audio:level` (micro) et `speech:level` (Piper) : le globe suit l'amplitude réelle au lieu de sinusoïdes décoratives, et les satellites se déploient aussi au survol ;
- installation pilotée par l'utilisateur : assistant de premier lancement, manifeste persistant `install-state.json`, désinstallation des paquets exclusifs, badges générés depuis `get_modules()` ;
- préparation Windows : scripts `.bat` en CRLF, pré-flight WebView2 et `pythonnet`, journal `startup.log` masquant les secrets, check-list de validation dans `docs/VALIDATION_WINDOWS.md` ;
- sécurité du pont (phase 2) : CSP du build, origines pywebview restreintes et serveur local loopback, `ipaddress` + garde des redirections, jetons de confirmation à usage unique, appels sérialisés, token Telegram absent des journaux ;
- honnêteté fonctionnelle (phase 3) : tâches longues suivies et annulables (`src/jarvis/tasks.py`), succès d'installation annoncé seulement après vérification, erreur fournisseur sans réponse inventée, `/mode en-ligne` normalisé, champs de réglages préservés pendant le polling ;
- illustrations actualisées : captures réelles du build courant dans `docs/images/`, avec provenance explicite (headless/APERÇU) dans `README.md` ;
- **99 tests verts**, `compileall` OK, build UI OK.

Le contenu de ces travaux est dans `main`. La branche de refonte initiale pointe à un commit antérieur ; `main` a continué d'évoluer ensuite.

## 3. Architecture backend

`src/jarvis/` :

| Fichier | Rôle |
|---|---|
|`events.py`|Bus d’événements borné et thread-safe|
|`bridge.py`|`DesktopApi` : seule surface exposée à pywebview|
|`config.py`|Configuration validée depuis l’environnement|
|`assistant.py`|Moteur conversationnel, confirmations, mémoire, planification|
|`commands.py`|Commandes explicites, validation de `/mode`|
|`planner.py`|Classification simple / mission, sans exécution|
|`actions.py`|Allowlist Windows, aucune interpolation de texte utilisateur|
|`providers.py`|Routeur Ollama / OpenRouter / Anthropic / Gemini, garde hors ligne|
|`credentials.py`|Coffre système `keyring`, jamais de clé dans un fichier|
|`memory.py`|JSON local atomique, refus des clés, 100 faits max|
|`metrics.py`|Compteurs d’actions cohérents|
|`voice.py`|faster-whisper et Piper chargés paresseusement|
|`audio.py`|Capture micro et erreurs structurées|
|`speech.py`|Piper interruptible phrase par phrase|
|`vision.py`|OCR local opt-in en thread|
|`monitor.py`|CPU, mémoire, disque, réseau local|
|`apps.py`|Inventaire des applications, sans lancement|
|`module_manager.py`|10 profils, installation confirmée et revérifiée, manifeste local, retrait des paquets exclusifs, assistant de premier lancement|
|`audit.py`, `tools.py`, `missions.py`|Historique local, outils réversibles, mission confirmée étape par étape|
|`models.py`, `net.py`, `hotkey.py`|Catalogue local de modèles, adresse locale validée, raccourci opt-in|
|`desktop.py`|Fenêtre pywebview 1360×860, nettoyage à la fermeture|
|`telegram_bot.py`|Surface optionnelle, allowlist d’IDs|

## 4. Architecture frontend

`ui/` : React 19, TypeScript strict, Vite 8, Motion 14, lucide-react 1.78. Versions épinglées, lockfile versionné.

- `src/App.tsx` : état global, poll du bus toutes les 900 ms, actions.
- `src/components/Presence.tsx` : noyau animé selon l’état backend.
- `src/components/Conversation.tsx` : messages, micro, confirmation.
- `src/components/Globe.tsx` : globe de losanges Canvas 2D piloté par l'état du bus.
- `src/components/Satellites.tsx` : satellites orbitaux et panneaux HUD (monitoring, fournisseurs, modules, sécurité).
- `src/components/SystemBar.tsx` : télémétrie et raccourcis locaux (composant historique conservé).
- `src/components/Overlays.tsx` : modules, réglages fournisseur, PIP OCR.
- `src/api.ts` : appel de `window.pywebview.api`, mode `APERÇU` sans pont.
- `src/styles.css` : design system complet, responsive et `prefers-reduced-motion`.
- `vite.config.ts` : sortie vers `../src/jarvis/web`, assets relatifs.

Le frontend ne contient aucun endpoint IA et aucune clé. Un test d’architecture le vérifie.

### Refonte de l’interface — novembre 2026

Ces travaux sont dans `main` ; la branche locale historique `ui/refonte-console-2026-11` n'est plus le lieu de travail. Hiérarchie recentrée sur la conversation, qui occupe désormais la colonne large ; état du noyau compact ; textes agrandis et surfaces plus calmes, avec la signature corail conservée. Côté comportement : navigation active selon le panneau ouvert, lien d’évitement, panneaux modaux fermables avec Échap et focalisés à l’ouverture, suivi de la réponse en flux sans forcer le défilement d’une personne remontée dans l’historique. Le pont `pywebview`, le bus d’événements et les règles de sécurité sont inchangés.

Vérifications exécutées : `npm run build` (TypeScript strict inclus), `pytest` 99 verts, `compileall`, `git diff --check`. La validation visuelle sur le poste Windows cible (WebView2, 1360×860 et 960×640) reste à faire ; elle est suivie case par case dans [`docs/VALIDATION_WINDOWS.md`](docs/VALIDATION_WINDOWS.md). Les captures illustrant le build actuel sont dans `docs/images/` (exécution headless du build, mode APERÇU) ; la série précédente est conservée dans `docs/today/`.

### Console tactique — itération 2 (novembre 2026)

Toujours dans `main`. L'interface devient une console « centre de contrôle » : globe de 360 losanges dessiné en Canvas 2D (`ui/src/components/Globe.tsx`) piloté par les cinq états du bus, cinq satellites orbitaux repliables au clic ou au survol (`ui/src/components/Satellites.tsx`), filaments SVG, PIP OCR permanent et barre supérieure système. Palette graphite/carmin/rubis, grille technique 24 px, verre fumé, aucune police distante. Le 26 novembre, la vibration du globe et la forme d'onde de parole sont passées des sinusoïdes décoratives aux événements `audio:level` et `speech:level` émis par le backend. Le pont `pywebview`, les événements et les règles de sécurité restent inchangés.

Spécification, choix de conception et idées d'amélioration priorisées : `docs/UI_TACTIQUE_2026-11.md`.

Vérifications ajoutées : build OK, 99 tests verts, contrôle headless Chromium à 1360×860 et 960×640 sans erreur console, sans chevauchement de panneaux et avec interactions (repli, mode orbite, volet complet, gestionnaire de modules, assistant de premier lancement) fonctionnelles.

## 5. Contrat Python ↔ JavaScript

`DesktopApi` expose :

```text
send_message(text)          stop_speaking()          listen()
get_events()                get_dashboard()          get_actions()
get_installed_apps()        save_api_key(provider, key)
configure_provider(provider, model, online)          set_mode(online)
start_vision()              stop_vision()
get_modules()               verify_module(profile)   install_module(profile, confirmed)
remember_fact(fact)         forget_fact(fact)
```

Tout retour est une chaîne JSON valide. Les erreurs sont structurées :
`ok`, `code`, `message`, éventuellement `module` et `action`. Aucune traceback n’est exposée. Le test `test_errors_are_structured_without_traceback` en garantit l’absence.

Événements consommés par l’UI : `presence`, `provider:error`, `vision:update`, `vision:state`.

## 6. Règles de sécurité non négociables

- Aucune commande shell arbitraire dictée en langage naturel.
- Toute action sensible demande une confirmation explicite.
- Aucune clé API dans Git, les logs, le frontend ou `memory.json`.
- Mode hors ligne : fournisseurs distants bloqués **et** base Ollama distante refusée.
- OCR désactivé par défaut, capture locale, arrêt immédiat.
- Monitoring réseau limité à l’ordinateur local.
- Automatisation souris/clavier non implémentée à ce stade.
- Aucune fonctionnalité importante sans test ou scénario d’usage.

Détail : [`docs/SECURITY.md`](docs/SECURITY.md).

## 7. Procédure Windows

Méthode recommandée pour un utilisateur non technique : installer Python 3.11+ (case **Add Python to PATH**) et Node.js 22 LTS, puis double-cliquer sur `INSTALLER.bat` à la racine du projet. Le script crée `.venv`, installe les dépendances, construit l’interface, vérifie les tests et lance Jarvis. Les jours suivants, double-cliquer sur `DEMARRER.bat`. Guide illustré : `docs/INSTALLATION.md`.

Méthode manuelle :

```powershell
cd C:\Users\ADMIN\jarvis
.\.venv\Scripts\python.exe -m pip install -e ".[desktop,monitor,secrets,dev]"
cd ui
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe -m jarvis.desktop
```

Vérification :

```powershell
git log -1 --oneline
.\.venv\Scripts\python.exe -c "import sys, jarvis; print(sys.executable); print(jarvis.__file__)"
```

Le paquet doit pointer vers `C:\Users\ADMIN\jarvis\src\jarvis`.

## 8. Validation avant commit

```powershell
cd ui
npm ci
npm run build
cd ..
python -m pytest -q
python -m compileall -q src
git diff --check
```

La CI reproduit ces étapes sur Ubuntu avec Python 3.11 et Node 22. Ne pas publier ni déployer sans validation humaine sur le PC Windows cible : les cases sont dans [`docs/VALIDATION_WINDOWS.md`](docs/VALIDATION_WINDOWS.md).

**Exceptions tracées :**
- Le 26 novembre 2026, le propriétaire du dépôt a explicitement demandé la publication de ces phases alors que la check-list Windows n'était pas encore remplie. Cette demande ne vaut pas validation technique : la check-list reste ouverte et l'avertissement ci-dessus reste opposable pour toute publication ultérieure.
- Le 29 novembre 2026, le propriétaire a explicitement demandé le push de `stabilisation/2026-11-29` puis sa fusion dans `main` (`3c348dc`, `9f81960`). Cette autorisation couvre uniquement l'intégration Git : elle ne valide ni le poste Windows, ni une release, ni un déploiement.

## 9. Priorités suivantes

1. Remplir [`docs/VALIDATION_WINDOWS.md`](docs/VALIDATION_WINDOWS.md) sur le vrai poste Windows (WebView2, scaling, fermeture propre).
2. Tester micro absent, installation Audio, transcription faster-whisper et interruption Piper.
3. Tester le coffre `keyring`, la rotation de clé et Tesseract français.
4. Après validation seulement : distribution — la refonte initiale est déjà dans `main` ; aucune fusion n'est nécessaire pour elle.
5. Ne pas démarrer l’automatisation souris/clavier avant stabilisation du texte, de l’audio et des confirmations.

## 10. Consigne pour une future IA

Lire d’abord `README.md`, ce fichier, `docs/SECURITY.md`, `docs/COMMANDS.md`, `pyproject.toml`, `src/jarvis/bridge.py` et `ui/src/App.tsx`. Vérifier l’état Git avant toute modification. Préserver le pont pywebview, le bus d’événements et les règles de sécurité. Après une modification UI, reconstruire avec `npm run build`. Après une modification backend, lancer `pytest`. Ne jamais inventer de valeur pour une décision produit absente et ne jamais publier sans accord explicite.
