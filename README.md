# Jarvis

Assistant vocal personnel pour un PC Windows au Bénin.

## Première tranche livrée

Cette première base fournit un bot Telegram en **long polling**. Le PC ouvre la connexion sortante vers Telegram : aucun tunnel Cloudflare, webhook ou port entrant n’est nécessaire.

Le bot applique une liste blanche avec `TELEGRAM_ALLOWED_USER_IDS`. Les commandes sensibles ne sont pas exécutées automatiquement et le code ne transforme jamais un message Telegram en commande shell.

## Installation locale

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[telegram,dev]"
$env:TELEGRAM_BOT_TOKEN = "..."
$env:TELEGRAM_ALLOWED_USER_IDS = "123456789"
python -m jarvis.telegram_bot
```

Ne place jamais un token dans Git. Les variables d’environnement sont obligatoires au démarrage.

## Commandes actuelles

- `/start`, `/help` : aide
- `/status` : état minimal du service
- `/time` : heure locale du PC
- `/cancel` : annuler une confirmation en attente

Les actions système, la recherche web, faster-whisper, Ollama et Piper seront ajoutés derrière des interfaces séparées et testées.

## Feuille de route

1. Bot Telegram sécurisé et boucle d’événements.
2. Orchestrateur Jarvis avec mémoire JSON locale.
3. faster-whisper pour les messages vocaux.
4. Ollama pour le modèle local et réponses structurées.
5. Piper TTS pour les réponses audio.
6. Outils avec allowlist et confirmation humaine.
7. Packaging `Jarvis.exe` par GitHub Actions.
