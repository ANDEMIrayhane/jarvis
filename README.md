# Jarvis

Assistant personnel **local** pour Windows, pensé pour un utilisateur francophone au Bénin. Jarvis dialogue, écoute, parle, peut observer l’écran avec un OCR **opt-in**, surveille la machine localement et prépare des missions contrôlées. Il ne prend jamais le contrôle du poste sans confirmation explicite.

> Refonte du 24 novembre 2026 : le projet a été restructuré autour d’un bus d’événements réel, d’un pont typé et d’une nouvelle console visuelle. Le travail est sur la branche `refonte/assistant-local-2026`, **non poussée et non fusionnée** dans `main`.

## 0. Aperçu

La console s’ouvre en français, en mode **HORS LIGNE** par défaut. Les états du noyau viennent du backend, pas d’une animation décorative.

![Console principale de Jarvis](docs/images/01-console.png)

| Dialogue et confirmation | Gestionnaire de modules | Réglages et secrets |
|---|---|---|
| ![Dialogue avec confirmation](docs/images/02-conversation.png) | ![Gestionnaire de modules](docs/images/03-modules.png) | ![Réglages](docs/images/04-reglages.png) |

![Vision OCR locale](docs/images/05-vision.png)

![Fenêtre à 960×640](docs/images/06-petite-fenetre.png)

Guide illustré complet : [`docs/INSTALLATION.md`](docs/INSTALLATION.md).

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

- `events.py` : `EventBus` thread-safe. Les états `idle`, `listen`, `think`, `speak`, `error` viennent du backend, plus de `setTimeout` décoratif dans l’UI.
- `bridge.py` : `DesktopApi`, unique surface Python ↔ JavaScript. Toutes les méthodes renvoient du JSON, aucune exception ne remonte à l’interface.
- `assistant.py` : moteur conversationnel, confirmations, mémoire, planification, réponses.
- `config.py`, `credentials.py`, `memory.py` : configuration validée, coffre `keyring`, mémoire JSON atomique sans secret.
- `providers.py` : routeur Ollama / OpenRouter / Anthropic / Gemini. Le mode hors ligne exige un fournisseur distant désactivé **et** une base Ollama locale (`localhost`, `127.x`, `::1`).
- `commands.py`, `planner.py`, `actions.py` : commandes explicites, distinction simple/mission, allowlist de 6 actions Windows.
- `voice.py`, `audio.py`, `speech.py` : faster-whisper paresseux, micro structuré, Piper réellement interruptible phrase par phrase.
- `monitor.py`, `vision.py`, `apps.py` : télémétrie locale, OCR opt-in, inventaire sans lancement.
- `module_manager.py` : 9 profils détectés, installation confirmée puis revérifiée.
- `telegram_bot.py` : surface optionnelle avec allowlist d’identifiants.

### Frontend (`ui/`)

- `src/App.tsx` : orchestration, polling du bus, états, panneaux.
- `src/components/Presence.tsx` : noyau animé piloté par les événements réels.
- `src/components/Conversation.tsx` : dialogue, micro, confirmations intégrées.
- `src/components/SystemBar.tsx` : CPU / mémoire / disque et actions locales.
- `src/components/Overlays.tsx` : gestionnaire de modules, réglages, PIP OCR.
- `src/api.ts` : adaptateur pywebview avec mode `APERÇU` quand le pont est absent.
- `src/styles.css` : design system sombre, une seule signature corail, responsive 1360×860 → 960×640.
- `vite.config.ts` : build vers `../src/jarvis/web`, `base: './'`.

Le frontend n’appelle **jamais** un fournisseur IA ni une clé API. Il passe uniquement par `window.pywebview.api`.

## 4. Installation Windows — méthode simple

Aucune ligne de commande à connaître :

1. Installez **Python 3.11+** depuis [python.org/downloads](https://www.python.org/downloads/) en cochant **« Add Python to PATH »**.
2. Installez **Node.js 22 LTS** depuis [nodejs.org](https://nodejs.org/) avec les options par défaut.
3. Dans le dossier du projet, **double-cliquez sur `INSTALLER.bat`**.

Le script vérifie les deux programmes, crée l’environnement, installe les composants, prépare l’interface, lance les tests puis ouvre Jarvis. Si Python ou Node.js manque, il ouvre tout seul la page de téléchargement et vous explique la marche à suivre.

Au quotidien, il suffit de **double-cliquer sur `DEMARRER.bat`**. Le guide illustré est dans [`docs/INSTALLATION.md`](docs/INSTALLATION.md).

### Ce que fait `INSTALLER.bat`

| Étape | Action |
|---|---|
| 1/4 | Crée `.venv` avec le Python installé |
| 2/4 | Installe `.[desktop,monitor,secrets,dev]` dans cet environnement |
| 3/4 | Lance `npm ci` puis `npm run build` dans `ui/` |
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

Commandes texte : `/help`, `/time`, `/status`, `/mode offline`, `/mode online`, `/confirm`, `/cancel`.

Raccourcis locaux : « ouvre la calculatrice », « ouvre le bloc-notes », « ouvre le navigateur », « verrouille le pc », « éteins le pc », « annule l'arrêt ».

Actions Windows disponibles : calculatrice, bloc-notes, navigateur, verrouillage, arrêt différé de 30 s, annulation de l’arrêt. Chaque action sensible passe par une confirmation **explicite** dans le dialogue ou la bannière dédiée.

Audio :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[audio,tts]"
$env:JARVIS_PIPER_MODEL = "C:\Models\voix-fr.onnx"
```

Le micro transcrit avec faster-whisper; Piper lit la réponse par phrases courtes. Le bouton d’arrêt interrompt réellement la génération et la lecture.

Vision : bouton `VISION OCR`. Désactivée au démarrage, elle capture l’écran local, exécute Tesseract en local et affiche le texte dans un PIP. Aucune image ne quitte le poste.

## 6. Sécurité

Voir [`docs/SECURITY.md`](docs/SECURITY.md) pour le détail et [`docs/COMMANDS.md`](docs/COMMANDS.md) pour le catalogue. Règles non négociables :

- aucune commande shell construite depuis du langage naturel ;
- actions sensibles confirmées une par une ;
- aucune clé dans Git, les logs, le frontend ou `memory.json` ;
- mode hors ligne : aucun fournisseur distant, aucune base Ollama externe ;
- OCR opt-in et local ; monitoring limité à la machine ;
- automatisation souris/clavier non implémentée.

## 7. Validation

```powershell
cd ui
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src
```

État au 24 novembre 2026 : **48 tests verts**, build Vite OK, contrôle DOM Headless Chromium OK à 1360×860 et 960×640 (aucune erreur console, aucun débordement).

La CI GitHub Actions exécute exactement ces étapes sur `main`, les branches `refonte/**` et les pull requests.

## 8. Reste à valider sur le PC Windows

1. WebView2 charge les fichiers compilés depuis `src/jarvis/web`.
2. Micro + modèle faster-whisper + voix Piper choisie.
3. Coffre `keyring` et suppression/rotation d’une clé.
4. Tesseract français présent dans le `PATH`.
5. Fermeture propre avec OCR et parole en cours.

Ces points nécessitent le poste cible : ils ne peuvent pas être certifiés depuis l’environnement Linux de développement.

## 9. Historique

Le rapport d’exploration initial est conservé dans [`docs/RAPPORT_EXPLORATION_2026-11-24.md`](docs/RAPPORT_EXPLORATION_2026-11-24.md) et la note de refonte dans [`docs/REFONTE_2026-11-24.md`](docs/REFONTE_2026-11-24.md). `main` reste intacte tant que la refonte n’a pas été validée puis fusionnée explicitement.
