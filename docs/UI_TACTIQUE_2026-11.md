# Console tactique JARVIS — novembre 2026

## Périmètre

Refonte de l'interface Web (`ui/`) en console de surveillance locale : globe de losanges central, cinq satellites orbitaux dépliables, PIP OCR, barre supérieure discretement « système ». Le pont `window.pywebview.api`, le bus d'événements, les règles de sécurité et le backend ne sont pas modifiés.

Cette console est intégrée dans `main` ; la branche locale historique `ui/refonte-console-2026-11` n'est plus le lieu de travail.

## Direction artistique retenue

| Élément | Valeur |
|---|---|
| Fond | `#0a0c0e`, grille technique 24 px à 3,5 % d'opacité |
| Accents | carmin `#e60026`, rubis `#9b0f18`, lueur `#d31a26`, alerte `#b83227` |
| Surfaces | verre fumé `rgba(15, 12, 14, 0.78)`, flou 12 px, bordures 1 px `#221316` → `#3a1a1e` |
| Typographie | monospace technique (JetBrains Mono, Cascadia, Consolas) + sans-serif système ; **aucune police distante** |
| Ambiance | centre de contrôle sobre, pas de néon « gaming » |

## Le globe

`ui/src/components/Globe.tsx` dessine 360 losanges (12 rangs × 30 secteurs, décalage d'un demi-secteur) sur un Canvas 2D. Géométrie pré-calculée, projection avec légère perspective, tri par profondeur, `requestAnimationFrame`, DPR plafonné à 2, `ResizeObserver`, et arrêt des animations quand `prefers-reduced-motion` est actif.

| État backend | Comportement du globe |
|---|---|
| `idle` | rotation lente, respiration ~12 cycles/min, lueur rubis tamisée |
| `listen` | vibration des facettes, particules ascendantes |
| `think` | rotation accélérée, vagues du pôle vers l'équateur |
| `speak` | ondes concentriques + forme d'onde sous le globe |
| `error` | pulsation saccadée, teinte ambre/carmin assombrie |

## Les satellites

| # | Satellite | Contenu réel (données du dashboard) |
|---|---|---|
| 01 | Console de dialogue | 3 derniers messages, micro, confirmations, mission, déploiement en volet complet |
| 02 | Fournisseurs IA & modèles | fournisseur, modèle actif, Ollama/Piper/API, bascule `set_mode`, modèles installés |
| 03 | Monitoring système | CPU, RAM, disque, réseau (`network_sent`/`network_recv`), plateforme |
| 04 | Gestionnaire de modules | badges Core/Audio/TTS/Vision/Outils, clic sur un module absent → gestionnaire |
| 05 | Sécurité & historique | isolement local, actions validées/échecs, mission en cours, journal |

Chaque satellite alterne nodule lumineux et carte en verre fumé. Le bouton `MODE ORBITE` replie les cinq satellites d'un coup ; `Échap` ferme les volets ; le focus reste géré au clavier. Les filaments SVG relient le globe aux satellites et s'intensifient quand une action attend une confirmation ou qu'une mission tourne.

## Vérifications

- `npm run build` (TypeScript strict + Vite) : OK.
- `pytest` : 63 tests verts. `compileall`, `git diff --check` : OK.
- Contrôle navigateur headless (Chromium 145, 1360×860 et 960×640) : aucun erreur console, canvas effectivement peint, aucun satellite hors écran ni chevauchement, repli/déploiement et volet complet fonctionnels.
- **Reste à valider sur le poste Windows cible** (WebView2) : rendu réel des polices, fluidité 60 FPS, comportement des boutons de fenêtre (le pont n'expose pas encore ces contrôles : un message propre est affiché).

## Idées d'amélioration — priorisation

### Immédiat, sans toucher au backend
1. **Préréglages de densité** : « Orbite » (tout replié), « Opérateur » (dialogue + modules), « Diagnostic » (monitoring + sécurité) ; trois états mémorisés localement.
2. **Fil de confirmation renforcé** : faire clignoter le filament vers le satellite 04 et le badge « AUTOMATISME » dès qu'une action attend `oui`/`non`, avec un compte à rebours visuel.
3. **Raccourcis clavier dédiés** : `Ctrl+1`→`Ctrl+5` pour ouvrir un satellite, `Ctrl+0` pour le mode orbite, déjà traçables dans le journal local.
4. **Mode focus dialogue** : quand la réponse dépasse quelques lignes, le satellite 01 s'élargit vers le centre et les autres satellites se replient temporairement (résonance déjà câblée sur `speak`).
5. **PIP OCR redimensionnable** : poignée bas-droite + raccourci pour l'agrandir en fenêtre, conservation du repère de ciblage.

### Nécessite une petite évolution du contrat Python ↔ JS
6. **Amplitude audio réelle** : le bus n'envoie aujourd'hui que l'état `listen` ; transmettre un niveau crête (0–1) pour piloter la vibration des losanges au lieu d'une sinusoïde décorative.
7. **Confiance OCR** : le moteur local ne fournit pas de score ; l'afficher dans le PIP exige un champ `confidence` dans `VisionInfo`. L'interface affiche volontairement `—` plutôt qu'une valeur inventée.
8. **Débits réseau** : `network_sent`/`network_recv` sont des cumuls ; exposer un delta par seconde permettrait des mini-barres réellement dynamiques.
9. **Contrôles de fenêtre** : exposer `minimize`, `maximize`, `close` dans `DesktopApi` pour rendre les boutons natifs fonctionnels au lieu d'un message d'indisponibilité.
10. **Thème clair « jour »** : variante de la même palette pour les environnements très lumineux, sans changer la sémantique des états.

### Plus long terme
11. **Globe WebGL** : remplacer le Canvas 2D par un maillage instancié si le poste cible montre des limitations à 60 FPS ; le contrat visuel et les cinq états restent identiques.
12. **Cartographie des modules sur les orbites** : chaque nodule porte un anneau de statut (vert prêt / carmin manquant) mis à jour par `get_events`, sans ouvrir le gestionnaire.
13. **Journal visuel des actions** : mini-frise horizontale en bas de scène, alimentée par `get_history`, avec retour sur chaque confirmation.

## Suivi — 26 novembre 2026

Premier passage de « comblement des écarts » dans l'existant, sans changement de signature du pont `DesktopApi` :

| Écart constaté | Correction appliquée |
|---|---|
| Vibration d'écoute synthétique (`Math.sin`) | Le globe consomme `audio:level`, déjà émis par `Microphone` pendant la capture VAD. L'amplitude vient du micro, aucun échantillon audio ne traverse le pont. |
| Forme d'onde de parole synthétique | `PiperSpeaker` émet `speech:level` pendant la lecture ; la forme d'onde et les ondes concentriques suivent le signal Piper réel. |
| Repli au clic seulement | Un satellite replié s'ouvre aussi au survol (`preview`) ; le clic reste le chemin clavier et l'épinglage. |
| Niveau absent | En mode `APERÇU` ou sans module audio, le niveau reste à zéro : aucune vibration simulée n'est inventée. |

Contrat ajouté : événements `audio:level` et `speech:level` avec un champ `level` (RMS brut). L'UI normalise et lisse cette valeur dans le cycle d'animation, sans provoquer de rendu React à chaque échantillon.

Vérifications : **58 tests verts**, `npm run build`, `compileall`, `git diff --check` OK.

Écarts restants, non traités faute de décision : globe en Canvas 2D (pas WebGL/Three.js), score de confiance OCR absent du moteur local (`CONFIANCE · —` volontaire), CSS maison au lieu de Tailwind, orbites animées en CSS plutôt qu'avec Framer Motion.
