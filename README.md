# Jarvis

Assistant personnel **local** pour Windows, pensé pour un utilisateur francophone au Bénin. Jarvis dialogue, écoute, parle, peut observer l’écran avec un OCR **opt-in**, surveille la machine localement et prépare des missions contrôlées. Il ne prend jamais le contrôle du poste sans confirmation explicite.

> État au 26 novembre 2026 : le projet est structuré autour d’un bus d’événements réel, d’un pont typé et d’une console visuelle dont le globe suit désormais l’amplitude audio réelle (micro et Piper). La branche `refonte/assistant-local-2026` pointe à un commit antérieur (`cec63ea`) dont le contenu est déjà dans `main` ; `main` a ensuite reçu la console tactique puis le pilotage audio réel, sans fusion distincte.

## 0. Aperçu

La console s’ouvre en français, en mode **HORS LIGNE** par défaut. Les états du noyau viennent du backend, pas d’une animation décorative.

Les captures ci-dessous ont été prises sur le **build actuel** (`src/jarvis/web`) en l'exécutant dans Chromium headless, en mode **APERÇU** : le pont Python n'étant pas connecté sur ce poste Linux, les échanges visibles sont ceux de la démo de l'interface. Le poste Windows avec WebView2 reste à valider séparément ([check-list](docs/VALIDATION_WINDOWS.md)).

![Console principale de Jarvis](docs/images/01-console.png)

| Dialogue et confirmation | Gestionnaire de modules | Réglages et secrets |
|---|---|---|
| ![Dialogue avec confirmation](docs/images/02-conversation.png) | ![Gestionnaire de modules](docs/images/03-modules.png) | ![Réglages](docs/images/04-reglages.png) |

![Flux OCR local, inactif par défaut](docs/images/05-vision.png)

![Fenêtre à 960×640](docs/images/06-petite-fenetre.png)

| Mission étape par étape | Outils locaux | Historique d’audit |
|---|---|---|
| ![Mission](docs/images/07-mission.png) | ![Outils](docs/images/08-outils.png) | ![Historique](docs/images/09-historique.png) |

Guide illustré complet : [`docs/INSTALLATION.md`](docs/INSTALLATION.md). Détail des vagues 1 et 2 : [`docs/VAGUE_1_2.md`](docs/VAGUE_1_2.md). Les captures antérieures aux phases 1 à 3 sont conservées à titre historique dans [`docs/today/`](docs/today/README.md).

## 1. Cap produit — inchangé

- Local d’abord : aucun appel distant en mode hors ligne, y compris vers une adresse Ollama externe.
- Français d’abord : commandes, messages et fuseau `Africa/Porto-Novo`.
- Compréhensible : les fonctionnalités absentes renvoient un message clair, jamais une traceback.
- Sûr : allowlist d’actions, confirmations une par une, secrets dans le coffre système, OCR désactivé par défaut.
- Progressif : aucune automatisation souris/clavier autonome.

## 2. Pile open source retenue

|_domaine_|Outil|Licence|Pourquoi|
|---|---|---|---|
| Transcription|`faster-whisper` (CTranslate2, VAD Silero intégré)|MIT|Plus rapide que Whisper de référence, 100 % local, bon choix pour le français avec un modèle adapté|
| Synthèse|`piper-tts` — Open Home Foundation|GPL-3.0|Large catalogue de voix hors ligne, modèle ONNX local|
| LLM local|Ollama|Open source|Runtime local simple, API HTTP locale, excellent point de départ|
| LLM distant|OpenRouter / Anthropic / Gemini|API externes|Optionnels, désactivés par défaut, bloqués hors ligne|
| Interface|React 19 + TypeScript strict + Vite 8 + Motion 14 + lucide-react 1.78|MIT|Console fluide, composants isolés, versions épinglées|
| Fenêtre|pywebview 5|BSD-3-Clause|Embarque le build Vite dans une vraie fenêtre Windows sans serveur web exposé|
| Tests / CI|pytest + GitHub Actions|MIT / gratuit|Contrat du pont, sécurité, build reproductible|

Les versions du frontend sont **épinglées** dans `ui/package.json`; `ui/package-lock.json` garantit `npm ci` reproductible.

## 3. Architecture

### Backend (`src/jarvis/`)

- `events.py` : `EventBus` thread-safe. Les états `idle`, `listen`, `think`, `speak`, `error` viennent du backend, plus de `setTimeout` décoratif dans l’UI. Le bus transporte aussi `audio:level` et `speech:level` (RMS brut, aucun échantillon audio).
- `bridge.py` : `DesktopApi`, unique surface Python ↔ JavaScript. Toutes les méthodes renvoient du JSON, aucune exception ne remonte à l’interface.
- `assistant.py` : moteur conversationnel, confirmations, mémoire, planification, réponses.
- `config.py`, `credentials.py`, `memory.py` : configuration validée, coffre `keyring`, mémoire JSON atomique sans secret.
- `providers.py` : routeur Ollama / OpenRouter / Anthropic / Gemini. Le mode hors ligne exige un fournisseur distant désactivé **et** une base Ollama réellement locale (`localhost`, `127.0.0.0/8`, `::1` — vérification par `ipaddress`, pas par préfixe texte).
- `commands.py`, `planner.py`, `actions.py` : commandes explicites, distinction simple/mission, allowlist de 6 actions Windows.
- `voice.py`, `audio.py`, `speech.py` : faster-whisper paresseux, micro avec fin de parole détectée (VAD), barge-in, Piper interruptible phrase par phrase et changeable à chaud. Le niveau réel du micro et du signal Piper est émis sur le bus pour animer le globe.
- `audit.py` : journal local `audit.jsonl`, lectures dans l’interface, secrets masqués avant écriture.
- `tools.py`, `missions.py` : notes, tâches, rappels, agenda `.ics`, recherche lecture seule ; mission exécutée étape par étape avec confirmation et annulation.
- `models.py`, `net.py` : catalogue Ollama/Piper, téléchargement confirmé, garde-fou des adresses locales.
- `hotkey.py` : raccourci global optionnel `Ctrl+Alt+J`, simple événement local.
- `monitor.py`, `vision.py`, `apps.py` : télémétrie locale, OCR opt-in, inventaire sans lancement.
- `module_manager.py` : 10 profils détectés, installation confirmée puis revérifiée, désinstallation des paquets propres à un profil, assistant de premier lancement et manifeste local `install-state.json` (choix et dates, jamais de secret).
- `telegram_bot.py` : surface optionnelle avec allowlist d’identifiants.

### Frontend (`ui/`)

- `src/App.tsx` : orchestration, polling du bus, états, panneaux, rafraîchissement des données locales.
- `src/components/Presence.tsx` : noyau animé piloté par les événements réels.
- `src/components/Conversation.tsx` : dialogue, réponse en flux, micro, confirmations et étapes de mission.
- `src/components/Globe.tsx` : globe de 360 losanges en Canvas 2D, animé par les cinq états et par le niveau audio réel (`audio:level`, `speech:level`).
- `src/components/Satellites.tsx` : cinq panneaux orbitaux repliables au clic ou au survol.
- `src/components/SystemBar.tsx` : CPU / mémoire / disque et actions locales.
- `src/components/Overlays.tsx` : assistant de premier lancement, gestionnaire de modules (installation et retrait confirmés, historique local), réglages et modèles, outils, historique, PIP OCR.
- `src/api.ts` : adaptateur pywebview avec mode `APERÇU` quand le pont est absent.
- `src/styles.css` : design system sombre, une seule signature corail, responsive 1360×860 → 960×640.
- `vite.config.ts` : build vers `../src/jarvis/web`, `base: './'`.

Le frontend n’appelle **jamais** un fournisseur IA ni une clé API. Il passe uniquement par `window.pywebview.api`.

## 4. Installation Windows — méthode simple

Aucune ligne de commande à connaître :

1. Installez **Python 3.11+** depuis [python.org/downloads](https://www.python.org/downloads/) en cochant **« Add Python to PATH »**.
2. Installez **Node.js 22 LTS** depuis [nodejs.org](https://nodejs.org/) avec les options par défaut.
3. Installez le **WebView2 Runtime** depuis [developer.microsoft.com/microsoft-edge/webview2](https://developer.microsoft.com/microsoft-edge/webview2/) s’il n’est pas déjà présent avec Edge.
4. Dans le dossier du projet, **double-cliquez sur `INSTALLER.bat`**.

Le script vérifie les trois programmes, installe automatiquement `pythonnet`, crée l’environnement, prépare l’interface, lance les tests puis ouvre Jarvis. Si Python, Node.js ou WebView2 manque, il ouvre tout seul la page de téléchargement et vous explique la marche à suivre.

Au quotidien, il suffit de **double-cliquer sur `DEMARRER.bat`**. Le guide illustré est dans [`docs/INSTALLATION.md`](docs/INSTALLATION.md). La validation à faire sur le poste Windows cible est suivie dans [`docs/VALIDATION_WINDOWS.md`](docs/VALIDATION_WINDOWS.md).

Au **premier lancement**, l'assistant intégré demande quelles fonctions installer (micro, voix, OCR, IA locale, etc.) et mémorise le choix dans `install-state.json` (dans `%APPDATA%\Jarvis`). Les fonctions essentielles sont toujours incluses, et aucun paquet n'est installé sans la confirmation finale. Ce choix est rejouable depuis le gestionnaire de modules.

### Ce que fait `INSTALLER.bat`

| Étape | Action |
|---|---|
| PRE | Vérifie WebView2 et ouvre sa page de téléchargement si le Runtime manque |
| 1/4 | Crée `.venv` avec le Python installé |
| 2/4 | Installe `.[desktop,monitor,secrets,dev]` dans cet environnement, puis vérifie `pythonnet` |
| 3/4 | Lance `npm ci`, `npm run test` puis `npm run build` dans `ui/` |
| 4/4 | Exécute `pytest -q`, puis appelle `DEMARRER.bat` |

Le lancement utilise `pythonw.exe` quand il existe : la fenêtre noire ne reste pas ouverte derrière Jarvis.

### Installation manuelle (avancée)

Depuis PowerShell, dans le clone :

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[desktop,monitor,secrets,dev]"
cd ui
npm ci
npm run test
npm run build
cd ..
.\.venv\Scripts\python.exe -m jarvis.desktop
```

Pour tout installer, y compris Ollama, audio, Piper et vision :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[all,dev]"
```

Toujours lancer avec `.\.venv\Scripts\python.exe -m jarvis.desktop` plutôt que `jarvis-desktop` seul : cela évite un ancien script installé dans un autre Python.

Vérification de l’environnement :

```powershell
.\.venv\Scripts\python.exe -c "import sys, jarvis; print(sys.executable); print(jarvis.__file__)"
```

Le paquet doit pointer vers le dossier `src\jarvis` du clone.

## 5. Utilisation

Commandes texte : `/help`, `/time`, `/status`, `/mode offline`, `/mode online`, `/confirm`, `/cancel`, `/note`, `/tache`, `/tasks`, `/done`, `/rappel`, `/agenda`, `/search`, `/remember`, `/forget`, `/history`, `/mission next|undo|cancel`. Le catalogue complet est dans [`docs/COMMANDS.md`](docs/COMMANDS.md).

Raccourcis locaux : « ouvre la calculatrice », « ouvre le bloc-notes », « ouvre le navigateur », « verrouille le pc », « éteins le pc », « annule l'arrêt ».

Actions Windows disponibles : calculatrice, bloc-notes, navigateur, verrouillage, arrêt différé de 30 s, annulation de l’arrêt. Chaque action sensible passe par une confirmation **explicite** dans le dialogue ou la bannière dédiée.

Outils locaux : le panneau **Outils** gère les notes, les tâches, les rappels, un agenda exportable en `.ics` et une recherche lecture seule dans un dossier choisi. Les fichiers restent dans le dossier de données Jarvis. **Historique** affiche les propositions, confirmations, annulations et résultats.

Missions : une demande complexe affiche ses étapes. Chaque étape est confirmée séparément ; « Annuler la dernière » retire une écriture réversible et « Abandonner » arrête la mission sans toucher aux étapes déjà effectuées.

Audio :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[audio,tts]"
$env:JARVIS_PIPER_MODEL = "C:\Models\voix-fr.onnx"
```

Le micro transcrit avec faster-whisper et s'arrête quand vous vous taisez. Piper lit la réponse par phrases courtes ; si vous parlez pendant la lecture, la synthèse s'interrompt (barge-in). Les réponses Ollama apparaissent progressivement dans la conversation. Les modèles et les voix se choisissent dans **Sécurité**, sans variable d'environnement obligatoire.

Raccourci : installez le module **Raccourci** puis activez `Ctrl+Alt+J` dans **Sécurité** pour lancer l'écoute sans chercher la fenêtre.

Vision : bouton `VISION OCR`. Désactivée au démarrage, elle capture l’écran local, exécute Tesseract en local et affiche le texte dans un PIP. Aucune image ne quitte le poste.

## 6. Sécurité

Voir [`docs/SECURITY.md`](docs/SECURITY.md) pour le détail et [`docs/COMMANDS.md`](docs/COMMANDS.md) pour le catalogue. Règles non négociables :

- aucune commande shell construite depuis du langage naturel ;
- actions sensibles confirmées une par une ;
- aucune clé dans Git, les logs, le frontend ou `memory.json` ;
- mode hors ligne : aucun fournisseur distant, aucune base Ollama externe, redirections revalidées à chaque saut ;
- pont accessible seulement depuis la page locale servie en loopback, avec CSP stricte et jetons de confirmation à usage unique ;
- OCR opt-in et local ; monitoring limité à la machine ;
- outils locaux sans shell, recherche lecture seule, historique avec secrets masqués ;
- mission multi-étapes jamais autonome, chaque étape confirmée séparément ;
- téléchargement de modèle confirmé, raccourci global opt-in ;
- automatisation souris/clavier autonome non implémentée.

## 7. Validation

```powershell
cd ui
npm ci
npm run test
npm run build
cd ..
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src
git diff --exit-code -- src/jarvis/web
```

État au 29 novembre 2026 : **192 tests verts Python + 7 tests UI**, build Vite OK, contrôle DOM Headless Chromium OK à 1360×860 et 960×640 (aucune erreur console, aucun débordement) — ce contrôle DOM date de la phase précédente et doit être rejoué après les changements d'interface. Programme de stabilisation, rapport final des huit chantiers et limites bloquantes : [`docs/STABILISATION_2026-11.md`](docs/STABILISATION_2026-11.md). Les captures de `docs/images/` ont été reprises sur le build actuel ; les vues de l'assistant de premier lancement sont aussi dans [`docs/today/`](docs/today/README.md). Le travail de stabilisation a été poussé sur `stabilisation/2026-11-29` puis fusionné dans `main` le 29 novembre 2026 sur autorisation humaine explicite. La CI GitHub est verte sur la branche (run `46292225471`) et sur `main` (run `46314227139`). Cette fusion ne vaut pas validation Windows ni publication : la check-list reste à faire avant toute release : [`docs/VALIDATION_WINDOWS.md`](docs/VALIDATION_WINDOWS.md).

Les opérations longues (installation, retrait, premier lancement, téléchargement de modèle) sont suivies et annulables : le pont annonce `task_started`, puis seulement le résultat vérifié. Un premier lancement partiel est signalé comme tel, et une exception du fournisseur ne produit jamais de réponse inventée.

La CI GitHub Actions exécute ces vérifications (tests Python, tests UI, compilation, build et contrôle du build versionné) sur `main`, les branches `refonte/**`, `stabilisation/**` et les pull requests.

## 8. Reste à valider sur le PC Windows

1. WebView2 charge les fichiers compilés depuis `src/jarvis/web`.
2. Micro + modèle faster-whisper + voix Piper choisie.
3. Coffre `keyring` et suppression/rotation d’une clé.
4. Tesseract français présent dans le `PATH`.
5. Fermeture propre avec OCR et parole en cours.

Ces points nécessitent le poste cible : ils ne peuvent pas être certifiés depuis l’environnement Linux de développement.

## 9. Historique

Le rapport d’exploration initial est conservé dans [`docs/RAPPORT_EXPLORATION_2026-11-24.md`](docs/RAPPORT_EXPLORATION_2026-11-24.md), la note de refonte dans [`docs/REFONTE_2026-11-24.md`](docs/REFONTE_2026-11-24.md), le détail des vagues 1 et 2 dans [`docs/VAGUE_1_2.md`](docs/VAGUE_1_2.md) et le suivi de la console tactique dans [`docs/UI_TACTIQUE_2026-11.md`](docs/UI_TACTIQUE_2026-11.md). Le contenu de la refonte initiale est déjà dans `main` ; aucune fusion distincte n’a été nécessaire.
