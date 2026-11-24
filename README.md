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

Jarvis déclare `tzdata` comme dépendance obligatoire. Cela corrige les installations Windows où Python 3.15 ne possède pas la base de fuseaux horaires intégrée.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
\.venv\Scripts\python.exe -m pip install -e ".[desktop,monitor,secrets,dev]"
\.venv\Scripts\python.exe -m jarvis.desktop
```

### Mettre à jour un clone Windows existant

Depuis PowerShell, utilise le dépôt comme répertoire courant et force uniquement la branche locale `main` à suivre `origin/main` :

```powershell
cd C:\Users\ADMIN\jarvis
git fetch origin
git switch main
git reset --hard origin/main
```

La commande `git reset --hard origin/main` supprime les modifications locales suivies par Git. Sauvegarde-les avec `git stash push -u` avant cette commande si nécessaire. Elle ne supprime pas `.venv`, qui est ignoré par Git.

Ensuite, reconstruis l’interface et lance Jarvis avec **le Python de l’environnement virtuel**, afin d’éviter un ancien `jarvis-desktop` installé globalement :

```powershell
cd C:\Users\ADMIN\jarvis
\.venv\Scripts\python.exe -m pip install -e ".[desktop,dev]"
cd ui
npm install
npm run build
cd ..
Get-Process python,pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
\.venv\Scripts\python.exe -m jarvis.desktop
```

Pour vérifier que les bonnes copies sont utilisées :

```powershell
git log -1 --oneline
\.venv\Scripts\python.exe -c "import sys, jarvis; print(sys.executable); print(jarvis.__file__)"
where.exe jarvis-desktop
```

Le commit de la refonte orbitale est `839141f`. Le chemin du paquet doit pointer vers `C:\Users\ADMIN\jarvis\src\jarvis`, et non vers un autre dossier Python.

L’interface est construite avec React, TypeScript, Vite et Motion, puis embarquée dans pywebview. Pour reconstruire les ressources après une modification de l’interface :

```powershell
cd ui
npm install
npm run build
cd ..
python -m pip install -e ".[desktop,dev]"
```

Le **Gestionnaire de modules** détecte les profils Core, Desktop, Audio, Voix, Vision, Monitoring, IA locale, IA en ligne et Automatisation. Aucun profil n’est installé automatiquement. Depuis la console, ouvre `GÉRER`, vérifie les éléments manquants, puis confirme explicitement chaque installation. Après l’installation, Jarvis vérifie à nouveau les imports Python et les commandes externes comme Tesseract ou Ollama.

Si le microphone est utilisé sans profil Audio, Jarvis affiche une carte compréhensible (« Module audio absent ») et ouvre le gestionnaire au lieu d’afficher une traceback Python.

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

Les tests couvrent actuellement les commandes, confirmations, mémoire locale, planification, catalogue de fournisseurs et gestionnaire de modules :

```text
12 tests passed
```

La syntaxe TypeScript/Vite, le build des ressources HTML/CSS et le packaging des ressources web sont également vérifiés.

## État vérifié du projet

Dernière vérification locale du dépôt :

```text
12 tests passed
main == origin/main
```

La base est un prototype fonctionnel de console locale, pas encore un `Jarvis.exe` prêt pour une utilisation quotidienne. Les points suivants restent à valider sur un vrai PC Windows : audio microphone, modèle faster-whisper, lecture Piper, coffre `keyring`, Tesseract, inventaire des applications et fermeture propre de la fenêtre.

## Roadmap contrôlée

### Phase 0 — Contrat du produit

Définir les commandes prioritaires, le vocabulaire français/béninois, les niveaux de risque et les critères d’acceptation. Aucun nouveau module ne doit être ajouté sans test ou scénario d’usage associé.

**Sortie attendue :** `docs/COMMANDS.md`, `docs/SECURITY.md` et une liste courte d’actions validées.

### Phase 1 — Cœur conversationnel

Stabiliser une conversation texte fiable avec historique court, mémoire explicite, gestion d’erreur et réponse déterministe en mode hors ligne.

**Validation :** les tests couvrent perte d’Ollama, changement de mode, mémoire, fournisseur indisponible et interruption de réponse.

### Phase 2 — Fournisseurs IA et secrets

Finaliser Ollama, OpenRouter, Claude et Gemini avec une configuration claire, un test de connexion, une suppression de clé et un message d’erreur sans fuite de secret.

**Validation :** aucune clé dans les logs, le dépôt ou `memory.json`; les appels distants sont impossibles en mode hors ligne.

### Phase 3 — Audio naturel

Finaliser capture micro, faster-whisper, détection de fin de parole, Piper TTS, bouton stop et reprise après interruption.

**Validation :** parler → transcrire → répondre → lire → interrompre fonctionne sur Windows sans bloquer l’interface.

### Phase 4 — Outils locaux sûrs

Remplacer les actions de démonstration par des outils déclarés avec schéma d’arguments, permission, confirmation, timeout, résultat et journal. Ajouter d’abord les outils peu risqués : heure, applications, fichiers sélectionnés et navigateur.

**Validation :** aucune commande arbitraire, chaque outil possède des tests positifs et négatifs, et l’arrêt d’urgence fonctionne.

### Phase 5 — Vision et état du PC

Stabiliser le monitoring CPU/mémoire/disque/réseau. Ajouter l’OCR opt-in avec fréquence configurable, indicateur visible et bouton d’arrêt immédiat.

**Validation :** la vision est désactivée au démarrage, ne quitte pas le PC, ne transmet aucune capture et libère ses ressources à la fermeture.

### Phase 6 — Missions et automatisation contrôlée

Ajouter un planificateur qui distingue tâche simple et mission. Une mission doit afficher ses étapes, demander confirmation, exécuter une étape à la fois et s’arrêter en cas d’incertitude.

L’automatisation souris/clavier pourra être ajoutée ensuite avec `pyautogui`, mais seulement dans une session confirmée, avec cible visible, durée maximale et arrêt d’urgence. L’exécution autonome illimitée est exclue.

**Validation :** simulation complète d’une mission, annulation au milieu, reprise contrôlée et journal exploitable.

### Phase 7 — Expérience utilisateur

Améliorer le visage animé, les états écoute/réflexion/parole, la mémoire des préférences, les réglages audio, le choix du fournisseur et les messages de diagnostic.

**Validation :** une personne peut installer, configurer et comprendre Jarvis sans modifier le code.

### Phase 8 — Distribution Windows

Créer l’installeur ou `Jarvis.exe`, intégrer les modèles séparément, ajouter le démarrage optionnel avec Windows et publier les artefacts par GitHub Actions.

**Validation :** installation propre sur un PC Windows vierge, désinstallation, mise à jour et conservation maîtrisée de la mémoire.

## Règle de progression

Nous ne passerons à la phase suivante qu’après validation de la phase courante. La prochaine étape de développement est donc la **Phase 0**, puis la stabilisation du cœur texte de la **Phase 1**. La souris/clavier, l’OCR avancé et l’automatisation multi-étapes ne doivent pas précéder cette base.
