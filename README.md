# Jarvis

Assistant personnel local pour un PC Windows au Bénin, avec interface desktop HTML5/CSS et backend Python.

## État actuel

La branche `main` contient une première verticale desktop : une console locale originale, sombre et rouge, avec conversation, journal de contrôle et état du nœud. Elle est inspirée d’une esthétique de salle de contrôle de science-fiction, sans reprendre d’assets propriétaires.

Le moteur local applique une règle stricte : aucune commande shell ne vient directement du texte utilisateur. Les actions disponibles sont une allowlist et les actions Windows demandent une confirmation explicite.

## Lancer l’interface

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[desktop,dev]"
jarvis-desktop
```

Pour activer Ollama : installe Ollama, démarre-le, télécharge un modèle local puis lance Jarvis. Le modèle par défaut est `qwen2.5:3b` et peut être changé avec `JARVIS_OLLAMA_MODEL`.

```powershell
ollama pull qwen2.5:3b
$env:JARVIS_OLLAMA_MODEL = "qwen2.5:3b"
jarvis-desktop
```

L’interface utilise `pywebview` pour ouvrir HTML5/CSS dans une fenêtre native. En environnement sans pywebview, l’application s’arrête explicitement au lieu de simuler une exécution desktop.

## Audio open source

L’adaptateur `WhisperTranscriber` est prêt pour `faster-whisper`. Installation prévue :

```powershell
python -m pip install -e ".[desktop,audio,tts]"
```

Le bouton micro est préparé dans l’interface ; la capture micro et Piper TTS seront activés dans la prochaine tranche avec tests sur Windows.

## Sécurité

- Aucun token ou secret dans Git.
- `TELEGRAM_ALLOWED_USER_IDS` protège le bot Telegram distant.
- Le texte utilisateur n’est jamais passé à `shell=True`.
- Les actions locales sensibles demandent confirmation.
- Le mode par défaut reste local-first.

## Feuille de route

1. Finaliser la capture micro et faster-whisper.
2. Ajouter Piper TTS et le bouton lecture.
3. Renforcer l’orchestrateur Ollama avec sorties structurées.
4. Ajouter mémoire JSON et outils web avec permissions.
5. Ajouter Telegram comme canal distant distinct de l’interface locale.
6. Ajouter tests Windows et packaging `Jarvis.exe` par GitHub Actions.
