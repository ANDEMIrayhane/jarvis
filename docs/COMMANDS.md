# Catalogue des commandes — Jarvis

Source courte et vérifiable des entrées acceptées. Toute nouvelle commande doit être ajoutée ici **et** couverte par un test.

## 1. Commandes slash

| Commande | Effet | Niveau |
|---|---|---|
|`/help`, `/aide`, `/start`|Affiche l’aide et la liste des commandes|Information|
|`/time`|Heure dans le fuseau configuré (`Africa/Porto-Novo` par défaut)|Information|
|`/status`|Rappelle que Jarvis fonctionne et que les actions restent confirmées|Information|
|`/mode offline`|Coupe les fournisseurs distants et exige un Ollama local|Configuration|
|`/mode online`|Autorise les fournisseurs distants configurés|Configuration|
|`/mode <autre>`|Refus explicite avec message d’erreur|Erreur|
|`/confirm`, `/confirmer`|Exécute l’action en attente (canaux authentifiés uniquement ; le pont bureau exige le bouton + jeton)|Confirmation|
|`/cancel`, `/annuler`|Annule l’action en attente|Confirmation|
|`/cancel_shutdown`|Propose l’annulation d’un arrêt Windows différé, puis confirmation obligatoire|Action sensible|
|`/note <texte>`|Ajoute une ligne datée dans `notes.md`|Outil local|
|`/tache <texte>`|Ajoute une tâche dans `tasks.json`|Outil local|
|`/tasks`|Liste les tâches avec leur référence|Information|
|`/done <référence>`|Marque une tâche comme terminée|Outil local|
|`/rappel <minutes> minutes <texte>`|Crée un rappel local|Outil local|
|`/rappel <texte> AAAA-MM-JJTHH:MM`|Crée un rappel à une date précise|Outil local|
|`/agenda <titre> AAAA-MM-JJTHH:MM`|Ajoute un événement de 30 minutes à l’agenda local|Outil local|
|`/search <dossier> \| <mot>`|Cherche dans un dossier choisi, lecture seule|Outil local|
|`/remember <fait>`|Mémorise un fait (jamais un secret)|Mémoire|
|`/forget <fait>`|Oublie un fait mémorisé|Mémoire|
|`/history`|Indique le nombre d’événements de l’audit local|Information|
|`/mission next`| Sur le pont bureau : demande le bouton dédié, n’exécute rien ; sur un canal authentifié : exécute l’étape|Mission|
|`/mission undo`|Annule la dernière étape réversible|Mission|
|`/mission cancel`|Abandonne la mission en cours|Mission|
|`/mission status`|Affiche l’état de la mission|Mission|

`/mode n'importe quoi` ne bascule pas silencieusement en hors ligne : il renvoie une erreur. La valeur est persistée comme préférence locale.

## 2. Raccourcis en langage naturel

| Phrase|Action proposée|Confirmation|
|---|---|---|
|`ouvre la calculatrice`, `ouvre calculatrice`|`open_calculator`|Oui|
|`ouvre le bloc-notes`, `ouvre bloc-notes`|`open_notepad`|Oui|
|`ouvre le navigateur`|`open_browser`|Oui|
|`verrouille le pc`|`lock_workstation`|Oui|
|`éteins le pc`, `eteins le pc`|`shutdown` (délai de 30 s)|Oui|
|`annule l'arrêt`, `annule l arrêt`|`cancel_shutdown`|Oui, bouton « Confirmer » obligatoire sur le bureau|
|`note <texte>`|Ajout d’une note|Non, effet local réversible|
|`ajoute une tâche <texte>`|Ajout d’une tâche|Non, effet local réversible|

Les actions système ne lancent rien immédiatement : elles créent un `pending_action` et un jeton. Sur le bureau, seul le bouton « Confirmer » (appel `confirm_action` avec le jeton) exécute ; les mots « oui » ou « confirmer » saisis dans la conversation ne suffisent pas.

## 3. Allowlist d’actions

`open_calculator`, `open_notepad`, `open_browser`, `lock_workstation`, `shutdown`, `cancel_shutdown`.

Chaque action correspond à une commande native à arguments fixes dans `src/jarvis/actions.py`. Aucun texte utilisateur n’est interpolé. Toute action hors liste est refusée et comptabilisée comme échec.

Les outils locaux forment une seconde allowlist : `note`, `task_add`, `task_done`, `reminder`, `calendar`, `export_calendar`, `search`. Aucun d’eux n’appelle le shell.

## 4. Missions

Le planificateur classe comme mission une demande de plus de 14 mots ou contenant un marqueur : `puis`, `ensuite`, `pour que`, `organise`, `compare`, `prépare`, `configure`, `installe`.

Une mission affiche ses étapes dans la conversation. Chaque étape est exécutée **une par une**, après une confirmation distincte par le bouton « Confirmer l’étape ». `/mission next` ne peut pas exécuter d’étape depuis le pont bureau : il rappelle le bouton à utiliser. Les boutons « Annuler la dernière » et « Abandonner » restent disponibles.

Les étapes ne peuvent utiliser que les outils locaux autorisés. Quand la demande ne contient aucun outil identifiable, la mission se limite à trois étapes sans effet sur le poste : clarifier, préparer, vérifier avec l’utilisateur.

Exemple :

```text
Prépare une note puis une tâche pour demain
→ Écrire la note
→ Ajouter la tâche
→ Vérifier le résultat avec vous
```

## 5. Voix, streaming et modèles

- Les réponses Ollama sont diffusées morceau par morceau dans la conversation (`assistant:token`) ; la réponse finale remplace le texte progressif.
- Le micro attend une fin de parole détectée localement (VAD énergétique), avec un plafond de 15 s. Le réglage « Arrêter l'écoute quand je me tais » peut le désactiver.
- Pendant la lecture Piper, parler interrompt la synthèse (barge-in). Le bouton d'arrêt reste disponible.
- Les réglages permettent de choisir un modèle Ollama déjà installé, de télécharger un modèle après confirmation, de choisir une voix Piper locale et d'activer `Ctrl+Alt+J` (module `keyboard` à installer au préalable).
- Les fournisseurs distants renvoient leur réponse en un seul bloc : le streaming n'est implémenté que pour Ollama.

## 6. Surface desktop

Boutons et gestes :

- micro : capture avec détection de fin de parole puis transcription faster-whisper ;
- `■` dans la composer : arrêt immédiat de la parole ;
- `Confirmer` / `Annuler` : confirmation par jeton pour les actions système et les étapes de mission ; l’annulation reste disponible par texte ;
- `Heure locale`, `Statut`, `Calculatrice` : raccourcis vers les commandes ci-dessus ;
- `Outils` : notes, tâches, rappels, agenda local `.ics`, recherche lecture seule ;
- `Historique` : propositions, confirmations, annulations et résultats ;
- `MODULES` : gestionnaire, chaque installation demande une seconde confirmation ;
- `VISION OCR` : active/désactive l’OCR local ;
- `Sécurité` : fournisseur, modèles, voix, VAD, raccourci, mode en ligne, clé dans le coffre système.

`Ctrl+Alt+J` émet un événement local qui active l'écoute. Il ne lance aucune commande et reste désactivé tant que l'utilisateur ne l'a pas activé dans les réglages.

## 7. Réponses d’erreur structurées

Quand un module manque, le pont renvoie par exemple :

```json
{
  "ok": false,
  "code": "module_missing",
  "module": "audio",
  "message": "Module audio absent. Ouvre le gestionnaire des modules pour l'installer.",
  "action": "open_module_manager"
}
```

L’interface affiche le message et ouvre le gestionnaire. Aucune traceback Python n’est montrée.
