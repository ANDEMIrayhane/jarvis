# Catalogue des commandes — Jarvis

Ce document est la source courte et vérifiable des entrées acceptées. Toute nouvelle commande doit être ajoutée ici **et** couverte par un test.

## 1. Commandes slash

| Commande | Effet | Niveau |
|---|---|---|
|`/help`, `/aide`, `/start`|Affiche l’aide et la liste des commandes|Information|
|`/time`|Heure dans le fuseau configuré (`Africa/Porto-Novo` par défaut)|Information|
|`/status`|Rappelle que Jarvis fonctionne et que les actions restent confirmées|Information|
|`/mode offline`|Coupe les fournisseurs distants et exige un Ollama local|Configuration|
|`/mode online`|Autorise les fournisseurs distants configurés|Configuration|
|`/mode <autre>`|Refus explicite avec message d’erreur|Erreur|
|`/confirm`, `/confirmer`|Exécute l’action en attente|Confirmation|
|`/cancel`, `/annuler`|Annule l’action en attente|Confirmation|
|`/cancel_shutdown`|Annule un arrêt Windows différé|Action sensible|

`/mode n'importe quoi` ne bascule pas silencieusement en hors ligne : il renvoie une erreur. La valeur est persistée comme préférence locale.

## 2. Raccourcis en langage naturel

| Phrase|Action proposée|Confirmation|
|---|---|---|
|`ouvre la calculatrice`, `ouvre calculatrice`|`open_calculator`|Oui|
|`ouvre le bloc-notes`, `ouvre bloc-notes`|`open_notepad`|Oui|
|`ouvre le navigateur`|`open_browser`|Oui|
|`verrouille le pc`|`lock_workstation`|Oui|
|`éteins le pc`, `eteins le pc`|`shutdown` (délai de 30 s)|Oui|
|`annule l'arrêt`, `annule l arrêt`|`cancel_shutdown`|Oui, sauf `/cancel_shutdown` explicite|

Ces raccourcis ne lancent rien immédiatement. Ils créent un `pending_action` et demandent « confirmer » ou « annuler ».

## 3. Allowlist d’actions

`open_calculator`, `open_notepad`, `open_browser`, `lock_workstation`, `shutdown`, `cancel_shutdown`.

Chaque action correspond à une commande native à arguments fixes dans `src/jarvis/actions.py`. Aucun texte utilisateur n’est interpolé. Toute action hors liste est refusée et comptabilisée comme échec.

## 4. Missions

Le planificateur classe comme mission une demande de plus de 14 mots ou contenant un marqueur : `puis`, `ensuite`, `pour que`, `organise`, `compare`, `prépare`, `configure`, `installe`.

Une mission renvoie un plan :

```text
clarifier l'objectif → découper en étapes → demander confirmation → exécuter puis vérifier
```

Elle n’exécute **rien** tant que la confirmation n’est pas donnée. L’automatisation multi-étapes n’est pas implémentée.

## 5. Surface desktop

Boutons et gestes :

- micro : capture locale de 5 s puis transcription faster-whisper ;
- `■` dans la composer : arrêt immédiat de la parole ;
- `Confirmer` / `Annuler` : mêmes effets que les commandes slash ;
- `Heure locale`, `Statut`, `Calculatrice` : raccourcis vers les commandes ci-dessus ;
- `MODULES` : ouvre le gestionnaire, chaque installation demande une seconde confirmation ;
- `VISION OCR` : active/désactive l’OCR local ;
- `Sécurité` : fournisseur, modèle, mode en ligne, clé dans le coffre système.

## 6. Réponses d’erreur structurées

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
