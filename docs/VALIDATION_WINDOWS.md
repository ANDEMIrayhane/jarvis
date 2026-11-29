# Check-list de validation Windows

**Statut : non validée.** Aucune case n'est cochée tant que le poste Windows cible n'a pas été testé physiquement. Ce document remplace les impressions « ça devrait marcher » par des constats.

Le code est contrôlé en CI Ubuntu et en Chromium headless ; cela valide la compilation et le rendu, **pas** le poste Windows (WebView2, micro, Piper, `keyring`, OCR, scaling, fermeture).

## 1. Poste utilisé pour la validation

À renseigner au moment du test, sans inventer de valeur :

- [ ] Machine : ____________________
- [ ] Windows : version/build ____________________
- [ ] WebView2 Runtime (Evergreen) : version ____________________
- [ ] Python : version ____________________
- [ ] Node.js : version ____________________
- [ ] Résolutions testées : 1360 × 860 et 960 × 640
- [ ] Scaling Windows testé : 100 % / 125 % / 150 %

## 2. Installation depuis une archive propre

- [ ] Le dossier provient d'une **ZIP téléchargée et extraite**, pas d'un clone Git avec `core.autocrlf`.
- [ ] `INSTALLER.bat` affiche `[PRE] Verification de WebView2...`.
- [ ] Si WebView2 est absent : message explicite, ouverture de la page de téléchargement, arrêt propre.
- [ ] Si WebView2 est présent : l'installation continue sans message d'erreur.
- [ ] Aucun message `The system cannot find the batch label specified`.
- [ ] `[1/4]` à `[4/4]` s'affichent dans l'ordre, puis « Installation terminee ».
- [ ] `npm ci` réussit sans recours au fallback `npm install`.
- [ ] Les **192** tests Python passent à l'étape `[4/4]`
- [ ] Les 7 tests UI passent pendant `[3/4]` avant la création des lanceurs (état au 29 novembre 2026 ; le nombre exact doit être relu dans le journal de CI).
- [ ] `cd ui && npm run test` passe (7 tests Node : pont dynamique et attribution des tokens, Node ≥ 22).
- [ ] Après le premier push autorisé, le workflow CI passe sur les deux suites et sur le contrôle du build versionné.

## 3. Démarrage et journal

- [ ] `DEMARRER.bat` ouvre la fenêtre Jarvis.
- [ ] `%APPDATA%\Jarvis\startup.log` existe et contient une ligne `Démarrage de Jarvis`.
- [ ] Aucune fenêtre blanche, aucun message `pythonw` silencieux.
- [ ] Le serveur local intégré de pywebview est actif : l'URL chargée est `http://127.0.0.1:<port>/`, pas `file://`. Aucune ligne `Serveur local pywebview indisponible` dans le journal.
- [ ] La fenêtre est créée avec `gui="edgechromium"` : si WebView2 est absent, `DEMARRER.bat` affiche un message explicite, sans repli silencieux sur MSHTML.
- [ ] Aucune violation CSP dans la console de la webview (`default-src 'none'`, `script-src 'self'`, `connect-src 'none'`, aucun `file:`, pas de script inline).
- [ ] Depuis la console, un lien ou `window.location = "https://exemple.com"` est annulé par le garde de navigation ; la page reste affichée et le journal contient `Navigation refusée`.
- [ ] Une tentative d'ouverture de nouvelle fenêtre vers un site externe est refusée.
- [ ] Dans la console du navigateur, `pywebview.api.assistant`, `pywebview.api.modules`, `pywebview.api.wait_task` et `pywebview.api.memory` sont `undefined` ; `Object.keys(pywebview.api)` contient uniquement les 40 noms attendus.
- [ ] La fermeture de la fenêtre se fait sans traceback dans le journal.
- [ ] Fermeture pendant une synthèse Piper : le journal reste propre.
- [ ] Fermeture pendant une capture OCR : le journal reste propre.
- [ ] Si `src/jarvis/web/index.html` est retiré temporairement : boîte de dialogue visible + ligne `Arrêt au démarrage` dans le journal.

## 4. Fonctions réelles

- [ ] Micro absent ou refusé : message sur les autorisations Windows, pas « module manquant » à tort.
- [ ] Micro présent : transcription française locale, aucun échantillon audio envoyé.
- [ ] Profil Audio installé depuis le gestionnaire, puis `faster_whisper` détecté comme prêt.
- [ ] Piper : une voix `.onnx` + `.onnx.json` sélectionnée, synthèse audible, interruption effective.
- [ ] `keyring` : clé enregistrée, masquée dans l'interface, retrouvée après redémarrage.
- [ ] OCR : désactivé par défaut, activation explicite, Tesseract avec données `fra`, arrêt effectif.
- [ ] Ollama local : réponse en flux, état du globe cohérent, aucune adresse distante acceptée hors ligne.
- [ ] Avec `http_proxy` défini dans l'environnement Windows, `/mode offline` continue d'atteindre Ollama sur `127.0.0.1` sans passer par le proxy (vérifier le journal du proxy).
- [ ] `/mode online` puis redémarrage : le mode est conservé et le catalogue de modèles suit le même état que le routeur.
- [ ] Un flux interrompu après les premiers mots affiche une erreur, jamais une réponse tronquée présentée comme terminée.
- [ ] Un téléchargement de modèle qui échoue côté Ollama n'ajoute pas le modèle au catalogue et n'écrit pas `model_downloaded` dans l'audit.
- [ ] Avec `JARVIS_DISABLE_OLLAMA=1`, la liste des modèles est vide et aucun téléchargement n'est tenté.
- [ ] Deux envois rapides : les tokens de la première réponse restent dans la première bulle.
- [ ] Assistant de premier lancement : sélection confirmée, modules vérifiés, rejouable depuis MODULES.
- [ ] Un double-clic sur « Confirmer l'étape » n'exécute qu'une seule étape (jeton à usage unique).
- [ ] Écrire « oui » ou « confirmer » dans la conversation après une proposition **n'exécute rien** : le bouton « Confirmer » est obligatoire.
- [ ] `/mission next` saisi dans la conversation n'exécute aucune étape : l'interface demande le bouton dédié.
- [ ] « Annule l'arrêt » propose une confirmation et n'annule rien avant validation par le bouton.
- [ ] Une installation refusée puis relancée depuis le bouton fonctionne : le jeton n'est pas réutilisé à tort.
- [ ] Désinstallation d'un profil : paquets exclusifs retirés, profils essentiels protégés.
- [ ] Installation d'un profil absent : la fenêtre reste utilisable pendant pip, une progression s'affiche, et le profil n'est marqué prêt qu'après vérification.
- [ ] Un second clic sur une autre installation pendant la première répond « Une opération est déjà en cours » sans lancer de processus.
- [ ] Le bouton « Annuler » interrompt réellement pip : aucun module n'est déclaré installé et le manifeste consigne l'annulation.
- [ ] Si un module échoue pendant le premier lancement : message « Premier lancement incomplet » avec le nom du module, jamais « terminé ».
- [ ] `/mode en-ligne`, `/mode hors-ligne`, `/mode online` et `/mode offline` basculent tous le même état réel.
- [ ] Fournisseur indisponible : message d'erreur explicite, aucune réponse inventée, aucune stack trace.
- [ ] Annuler une note, écrire une autre note, puis rejouer la première annulation : la seconde note reste intacte.
- [ ] Une mission dont une étape échoue se termine en échec, jamais par « Mission terminée ».
- [ ] Annuler une installation n'affiche qu'un seul événement final, après l'arrêt réel de pip.
- [ ] Une désinstallation qui laisse le module détecté n'est pas annoncée « vérifiée ».
- [ ] Un premier lancement interrompu ou en échec reste proposé au redémarrage.
- [ ] OCR : arrêt puis redémarrage immédiat relance bien la capture ; l'état « actif » n'apparaît pas si Tesseract manque.
- [ ] Raccourci Ctrl+Alt+J : après désactivation, aucune touche n'émet d'événement `hotkey:pressed`.
- [ ] Dans les réglages, un champ modifié n'est pas écrasé par le rafraîchissement automatique.

## 5. Interface et accessibilité

- [ ] 1360 × 860 : aucun chevauchement, aucune barre de défilement horizontale.
- [ ] 960 × 640 : idem, y compris avec scaling 125 % et 150 %.
- [ ] Navigation clavier complète : modales, boutons, cases à cocher, confirmation en deux temps.
- [ ] Aucune erreur console dans la webview réelle (pas seulement en Chromium headless).
- [ ] Aucune donnée inventée affichée comme mesure : l'APERÇU n'apparaît pas dans l'application distribuée.
- [ ] Les boutons Minimiser / Agrandir / Fermer agissent réellement sur la fenêtre ; en APERÇU ils sont absents.
- [ ] Le badge APERÇU disparaît dès que `pywebviewready` est émis, sans rechargement manuel.

## 6. Critère de publication

La publication n'est autorisée que si **toutes** les cases ci-dessus sont cochées et si un compte rendu daté est joint à la release. Conformément à `CONTEXTE.md`, le push de la branche et sa fusion dans `main` ont été autorisés le 29 novembre 2026, mais cette autorisation ne couvre ni une release ni un déploiement : la validation humaine ci-dessus reste obligatoire.
