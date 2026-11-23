# Jarvis

Assistant personnel local pour Windows au Bénin, avec interface HTML5/CSS, visage sans genre animé et backend Python.

## Architecture actuelle

Jarvis peut fonctionner avec plusieurs fournisseurs interchangeables :

- **Ollama** en local, recommandé pour le mode hors ligne ;
- **OpenRouter** avec une clé API ;
- **Anthropic Claude** avec une clé API ;
- **Google Gemini** avec une clé API.

Le routeur n’appelle jamais un fournisseur distant en mode hors ligne. Les clés saisies depuis l’interface sont destinées au gestionnaire de secrets du système via `keyring`, et ne sont jamais écrites dans `memory.json` ou Git.

La mémoire locale JSON conserve uniquement les préférences et faits validés par l’utilisateur. Le chemin peut être changé avec `JARVIS_MEMORY_FILE`. Pour Windows, le chemin par défaut est sous `%APPDATA%\\Jarvis\\memory.json`.

## Mode simple et mode mission

Le planificateur distingue une demande courte d’une mission à plusieurs étapes. Une demande simple peut être traitée immédiatement. Une mission est d’abord transformée en plan avec étapes, puis doit être confirmée avant toute action.

Cette séparation réduit les appels IA inutiles et permet de travailler hors ligne sans modèle en arrière-plan. Les commandes `/mode offline` et `/mode online` changent le mode de session.

## Installation desktop

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[desktop,monitor,secrets,dev]"
jarvis-desktop
```

Pour installer toutes les fonctions optionnelles :

```powershell
python -m pip install -e ".[all,dev]"
```

## Fournisseurs IA

Ollama local :

```powershell
ollama pull qwen2.5:3b
$env:JARVIS_PROVIDER = "ollama"
$env:JARVIS_MODEL = "qwen2.5:3b"
jarvis-desktop
```

Depuis la console, sélectionne un fournisseur, un modèle et sa clé API, puis clique sur `ENREGISTRER`. La clé est envoyée au coffre du système si `keyring` est disponible. Ne copie jamais une clé dans un fichier du dépôt.

Les fournisseurs en ligne sont désactivés par défaut. Ils ne sont utilisés que lorsque le mode en ligne est activé et qu’une clé existe.

## Parole et interruption

Le bouton micro enregistre une fenêtre locale de cinq secondes, puis faster-whisper transcrit l’audio. Piper peut lire la réponse avec un modèle local configurable :

```powershell
python -m pip install -e ".[audio,tts]"
$env:JARVIS_PIPER_MODEL = "C:\\Models\\modele-piper.onnx"
```

Le bouton `■` interrompt la lecture en cours. Jarvis n’impose pas de voix masculine ou féminine ; le caractère réellement neutre dépend du modèle Piper choisi.

## Outils et applications

Jarvis inventorie les raccourcis du menu Démarrer Windows et quelques programmes présents dans le PATH. Cet inventaire ne lance rien automatiquement.

Les actions locales sont une allowlist : calculatrice, bloc-notes, navigateur, verrouillage, arrêt différé et annulation d’arrêt. Chaque action sensible demande confirmation.

Une future couche d’automatisation souris/clavier pourra utiliser `pyautogui`, mais elle restera désactivée par défaut, avec plan de mission, confirmation, arrêt d’urgence et limites explicites. Jarvis ne doit pas devenir un terminal qui exécute une phrase arbitraire.

## Monitoring et vision

Le monitoring local peut lire CPU, mémoire, disque, compteurs réseau et connexions du PC avec `psutil`. Il ne scanne pas les machines externes.

Le bouton `ACTIVER VISION OCR` active `ScreenVision`. L’écran local est capturé périodiquement, OCR est exécuté avec Tesseract et le résultat apparaît dans `VISION BUFFER`. La vision est désactivée par défaut et ne transmet pas l’écran à un service distant.

```powershell
python -m pip install -e ".[monitor,vision]"
```

Tesseract doit aussi être installé sous Windows et ajouté au `PATH`.

## Validation

Les tests couvrent actuellement les commandes, confirmations, mémoire locale, planification et catalogue de fournisseurs :

```text
10 tests passed
```

La syntaxe JavaScript et le packaging des ressources HTML/CSS sont également vérifiés.
