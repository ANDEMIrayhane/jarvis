# Vagues 1 et 2 — qualité de vie et outils utiles

Date : 24 novembre 2026. Branche : `refonte/assistant-local-2026`. Ce travail n'est **ni poussé ni fusionné** dans `main`.

## 1. Périmètre demandé

L'utilisateur a validé l'implémentation des vagues 1 et 2, en laissant la vague 0 (validation sur le PC Windows cible) pour plus tard.

| Vague | Élément | État dans ce commit |
|---|---|---|
|1|Réponses en flux continu (Ollama)|Implémenté|
|1|Fin de parole détectée (VAD) et barge-in|Implémenté|
|1|Choix et téléchargement guidé des modèles|Implémenté|
|1|Journal d'audit local consultable|Implémenté|
|1|Raccourci global `Ctrl+Alt+J`|Implémenté en option, dépendance `keyboard` à installer|
|2|Notes, tâches, rappels, agenda `.ics`, recherche de dossier|Implémenté|
|2|Mémoire exploitable (`/remember`, `/forget`)|Implémenté|
|2|Missions étape par étape avec annulation|Implémenté|
|2|Tests UI commités|Non : contrôle DOM exécuté, pas encore de suite Playwright versionnée|

## 2. Ce qui a changé

### Backend

| Fichier | Rôle |
|---|---|
|`net.py`|Validation unique des adresses locales (`localhost`, `127.x`, `::1`)|
|`models.py`|Catalogue Ollama et voix Piper, téléchargement confirmé, aucune valeur par défaut cachée|
|`audit.py`|`audit.jsonl` local, lecture réversible, masquage des clés et tokens|
|`tools.py`|Outils locaux à contrat explicite, jetons d'annulation, recherche lecture seule|
|`missions.py`|Plan en étapes, exécution une par une, confirmation distincte, rollback des écritures|
|`hotkey.py`|Raccourci optionnel `Ctrl+Alt+J`, simple événement `hotkey:pressed`|
|`providers.py`|Streaming Ollama via `stream: true`, événements `assistant:token`|
|`audio.py`|`VoiceGate`, `BargeInDetector`, `BargeInMonitor`, capture jusqu'à la fin de parole|
|`speech.py`|Changement de voix à chaud, état `is_speaking`|
|`assistant.py`|Commandes outils/mémoire/missions, audit des actions, streaming|
|`bridge.py`|Nouvelles méthodes JSON : historique, outils, missions, modèles, voix, VAD, raccourci|
|`module_manager.py`|10e profil `hotkey`|
|`pyproject.toml`|Extra `hotkey`, inclus dans `all`|

### Frontend

- La réponse en cours s'affiche avec un curseur, piloté par `assistant:token`.
- Nouveaux panneaux : **Outils**, **Historique**.
- La mission affiche ses étapes, l'étape courante et trois commandes : étape suivante (double confirmation), annuler la dernière, abandonner.
- Les réglages ajoutent : modèles Ollama présents, téléchargement confirmé, voix Piper, VAD, raccourci.
- Les captures du dossier `docs/images/` ont été régénérées ; trois nouvelles montrent mission, outils et historique.

## 3. Contrats de sécurité conservés

- Aucun shell construit depuis du texte libre. Les outils utilisent des chemins relatifs au dossier de données et des arguments typés.
- Les actions système restent confirmées une par une. Une mission n'exécute rien sans confirmation par étape.
- Les secrets restent dans `keyring` ; `audit.py` masque les motifs de clés, et la mémoire les refuse.
- Le mode hors ligne bloque toujours les fournisseurs distants et les bases Ollama non locales.
- Le téléchargement d'un modèle exige `confirmed=True` et ne se lance jamais depuis une simple phrase.
- Le raccourci global est opt-in et n'émet qu'un événement local.
- La recherche dans un dossier ne fait que lire, ignore les liens symboliques, les fichiers > 1 Mo et plafonne à 5000 fichiers.

## 4. Limites connues

- Le streaming réel n'est actif que pour Ollama ; OpenRouter, Anthropic et Gemini renvoient un bloc unique.
- Le barge-in nécessite `sounddevice` et un micro disponible pendant la synthèse ; sans module audio, il reste inactif sans erreur visible.
- Le rappel est stocké localement : il n'envoie pas encore de notification Windows à l'heure dite.
- Le raccourci `keyboard` peut demander des droits élevés selon l'environnement Windows ; il reste désactivé par défaut.
- Les tests UI ne sont pas encore versionnés : le contrôle Playwright a été exécuté dans l'environnement de développement.

## 5. Validation exécutée

| Commande | Résultat |
|---|---|
|`python3 -m pytest -q`|**57 passed**|
|`python3 -m compileall -q src`|OK|
|`cd ui && npm run build`|OK, TypeScript strict inclus|
|Headless Chromium 1360×860|0 erreur console, 0 débordement, 9 vues vérifiées|
|Headless Chromium 960×640|0 erreur console, 0 débordement|

## 6. Suite recommandée

1. Valider sur le PC Windows cible (vague 0) : WebView2, micro, Piper, `keyring`, Tesseract, fermeture propre.
2. Versionner les tests Playwright pour que la CI couvre les interactions.
3. Ajouter la notification Windows pour les rappels.
4. Envisager un installateur `.exe` tout-en-un pour supprimer les prérequis Python et Node.js.
