# Jarvis

Assistant personnel local pour Windows au Bénin, avec interface HTML5/CSS, visage non genré animé et backend Python.

## État actuel

La console desktop dispose maintenant d’un visage abstrait sans genre qui change d’état : attente, écoute, réflexion et parole. L’état `speaking` pulse visuellement pour accompagner Piper lorsqu’une voix est configurée.

Le moteur central `JarvisAssistant` gère Ollama, les commandes locales, les confirmations humaines et le compteur d’actions. Les outils Windows sont une allowlist explicite : calculatrice, bloc-notes, navigateur, verrouillage, arrêt différé et annulation d’arrêt.

## Installation

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[desktop,monitor,dev]"
jarvis-desktop
```

Pour la conversation locale :

```powershell
ollama pull qwen2.5:3b
$env:JARVIS_OLLAMA_MODEL = "qwen2.5:3b"
jarvis-desktop
```

Pour Piper, définir un modèle local :

```powershell
$env:JARVIS_PIPER_MODEL = "C:\\Models\\fr_FR-voice-medium.onnx"
```

Jarvis n’impose pas une voix genrée ; le modèle Piper est configurable. Le caractère réellement neutre dépend toutefois du modèle vocal choisi.

## Whisper et vision OCR

```powershell
python -m pip install -e ".[audio,tts,vision]"
```

Le bouton micro enregistre maintenant une fenêtre locale de cinq secondes, puis transmet le fichier uniquement à faster-whisper local. Le module `ScreenVision` capture l’écran et lance OCR uniquement après activation explicite ; il est désactivé par défaut et ne transmet pas l’écran à un service distant.

L’OCR requiert aussi le programme Tesseract installé localement et disponible dans le PATH. La surveillance réseau fournie par `SystemMonitor` reste locale : compteurs réseau et connexions du PC, pas de scan de machines externes.

## Sécurité

- aucun secret dans Git ;
- aucune commande shell construite depuis une phrase utilisateur ;
- confirmation humaine avant les actions Windows ;
- vision écran désactivée par défaut ;
- monitoring réseau limité à l’état local du PC ;
- Ollama, Whisper et Piper restent locaux et optionnels.

## Prochaine tranche

1. Capture micro réelle et wake word contrôlé.
2. Piper TTS avec arrêt/reprise et visualisation du niveau audio.
3. OCR activable depuis l’interface avec indicateur permanent.
4. Mémoire JSON et contexte conversationnel limité.
5. Liste d’actions fournie par l’utilisateur, chacune avec permission et test.
6. Packaging `Jarvis.exe` et installation Windows.
