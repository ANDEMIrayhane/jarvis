# Contexte de travail — Jarvis

## 1. Mission du projet

Jarvis est un assistant personnel vocal local pour Windows, destiné à un utilisateur francophone au Bénin. Le projet doit rester fonctionnel, compréhensible pour un utilisateur non technique et sûr : Jarvis peut aider à dialoguer, écouter, parler, observer localement l’écran avec OCR opt-in, surveiller l’état du PC et préparer des missions contrôlées.

Le dépôt GitHub est privé : `https://github.com/ANDEMIrayhane/jarvis`. La branche de travail principale est `main`.

## 2. État connu au 24 novembre 2026

La base Python fonctionne et les tests passent. La fenêtre desktop utilise pywebview et charge une interface React compilée par Vite dans `src/jarvis/web`. La dernière refonte visuelle introduit un cockpit orbital sombre et carmin : globe SVG 2.5D facetté, satellites interactifs, états veille/écoute/réflexion/parole/erreur, filaments d’action et PIP OCR.

Derniers commits de référence :

- `839141f` — `feat: add interactive orbital command interface`
- `f49f7a8` — `chore: ignore local UI dependencies`
- `282a46e` — `feat: add module manager and React umbra console`

Validation actuelle :

- `npm run build` : réussi ;
- `python -m pytest -q` : 12 tests réussis ;
- `python -m compileall -q src` : réussi ;
- `main` est synchronisée avec `origin/main`.

## 3. Architecture

### Backend Python

Le code est dans `src/jarvis/`.

- `desktop.py` : fenêtre pywebview et API JavaScript-Python.
- `assistant.py` : moteur conversationnel, mémoire, fournisseurs, planification et réponses.
- `providers.py` : routeur Ollama, OpenRouter, Anthropic et Gemini.
- `memory.py` : mémoire JSON locale des préférences et faits validés.
- `planner.py` : distinction entre tâche simple et mission multi-étapes.
- `actions.py` : allowlist d’actions Windows ; aucune commande shell arbitraire.
- `metrics.py` : compteur d’actions.
- `audio.py` : capture micro ; renvoie une erreur structurée si Audio est absent.
- `voice.py` : adaptateurs faster-whisper et Piper.
- `monitor.py` : CPU, mémoire, disque et réseau local.
- `vision.py` : OCR local opt-in.
- `apps.py` : inventaire des logiciels installés.
- `module_manager.py` : profils, détection, installation confirmée et vérification.

### Frontend

Le code source est dans `ui/`.

- `ui/src/main.tsx` : application React TypeScript.
- `ui/src/styles.css` : design, globe, satellites, PIP OCR et animations.
- `ui/vite.config.ts` : build vers `../src/jarvis/web`.
- `ui/package.json` : React, Motion, Vite et TypeScript.

Le frontend ne doit jamais appeler directement une API IA ou une clé secrète. Il appelle uniquement les méthodes exposées par pywebview via `window.pywebview.api`.

## 4. Contrat de l’interface Python-JavaScript

Méthodes exposées par `DesktopApi` :

- `send_message(text)`
- `stop_speaking()`
- `listen()`
- `get_dashboard()`
- `get_actions()`
- `get_installed_apps()`
- `save_api_key(provider, api_key)`
- `configure_provider(provider, model, online)`
- `start_vision()` / `stop_vision()`
- `get_modules()`
- `verify_module(profile)`
- `install_module(profile, confirmed)`

Les retours sont des JSON. Une fonctionnalité absente doit renvoyer une réponse structurée comme :

```json
{
  "ok": false,
  "code": "module_missing",
  "module": "audio",
  "message": "Module audio absent. Ouvre le gestionnaire des modules pour l’installer.",
  "action": "open_module_manager"
}
```

Il ne faut jamais laisser apparaître une traceback Python dans l’interface utilisateur.

## 5. Profils de modules

Le gestionnaire couvre : Core, Desktop, Audio, Voix/TTS, Vision, Monitoring, IA locale, IA en ligne et Automatisation.

Règle importante : aucune installation automatique au démarrage, au clic micro ou au clic sur une fonctionnalité. L’utilisateur doit ouvrir le gestionnaire et confirmer l’installation. L’installation utilise l’interpréteur courant avec `sys.executable -m pip install -e` puis réalise une vérification.

## 6. Règles de sécurité non négociables

- Ne jamais exécuter une commande shell arbitraire dictée en langage naturel.
- Toute action sensible demande une confirmation explicite.
- Ne jamais placer une clé API dans Git, les logs, le frontend ou `memory.json`.
- Le mode hors ligne ne doit appeler aucun fournisseur distant.
- L’OCR est désactivé par défaut et reste local.
- Le monitoring réseau est limité à l’ordinateur local.
- L’automatisation souris/clavier doit rester contrôlée, limitée, confirmée et interruptible.
- Ne pas ajouter une fonctionnalité importante sans test ou scénario d’usage.

## 7. Procédure fiable sur Windows

Depuis le clone local :

```powershell
cd C:\Users\ADMIN\jarvis
git fetch origin
git switch main
git reset --hard origin/main

\.venv\Scripts\python.exe -m pip install -e ".[desktop,dev]"
cd ui
npm install
npm run build
cd ..
Get-Process python,pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
\.venv\Scripts\python.exe -m jarvis.desktop
```

Le lancement recommandé est `\.venv\Scripts\python.exe -m jarvis.desktop`, pas `jarvis-desktop` seul. Cela évite de lancer un ancien script installé dans un autre Python.

Vérification :

```powershell
git log -1 --oneline
\.venv\Scripts\python.exe -c "import sys, jarvis; print(sys.executable); print(jarvis.__file__)"
```

Le paquet doit pointer vers `C:\Users\ADMIN\jarvis\src\jarvis`.

## 8. Validation avant commit

Depuis la racine du dépôt :

```powershell
cd ui
npm run build
cd ..
python -m pytest -q
python -m compileall -q src
```

Avant de pousser :

```powershell
git status
git diff --check
git log -1 --oneline
git push origin main
```

Ne versionner ni `ui/node_modules/`, ni `.venv/`, ni les clés, ni les modèles lourds.

## 9. Priorités suivantes

1. Faire tester la nouvelle interface sur le vrai PC Windows de l’utilisateur.
2. Confirmer que pywebview charge bien les fichiers compilés et que le commit affiché correspond à `839141f` ou à un commit ultérieur.
3. Tester le microphone absent, l’installation Audio, la transcription faster-whisper et l’interruption Piper.
4. Corriger les éventuels problèmes de mise à l’échelle ou de compatibilité WebView2.
5. Ajouter des tests de contrat pour chaque erreur utilisateur et pour les états du dashboard.
6. Ne passer à l’automatisation souris/clavier avancée qu’après stabilisation du texte, de l’audio et des confirmations.

## 10. Consigne pour une future IA

Commence par lire `CONTEXTE.md`, `README.md`, `pyproject.toml`, `src/jarvis/desktop.py`, `src/jarvis/module_manager.py` et `ui/src/main.tsx`. Vérifie l’état Git avant toute modification. Ne suppose pas que `jarvis-desktop` pointe vers le bon environnement Windows : recommande explicitement `\.venv\Scripts\python.exe -m jarvis.desktop` pour le diagnostic.

Préserve le pont pywebview et les règles de sécurité. Avant de modifier le design, lance le build Vite ; avant de modifier le backend, lance les tests. Publie sur `main` uniquement après validation et documente toute nouvelle décision dans le README ou ce fichier.
