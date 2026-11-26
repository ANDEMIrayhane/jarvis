# Captures du 26 novembre 2026

Ces images sont des **captures réelles** du build de l'interface (`src/jarvis/web`) au 26 novembre 2026, prises dans Chromium headless 159 piloté par Playwright. Elles ne sont ni générées, ni retouchées, ni simulées. Elles sont antérieures aux phases 1 à 3 ; les captures du build actuel se trouvent dans [`docs/images/`](../images/).

## Conditions exactes de prise

- Environnement : Linux, navigateur headless. **Le poste Windows cible avec WebView2 n'était pas disponible.**
- Mode : **APERÇU** (`window.pywebview` absent). Le pont Python n'est donc pas connecté : les réponses de dialogue proviennent du mode démo de `ui/src/api.ts`, et les compteurs affichés sont ceux de l'aperçu. Le manifeste de démo marque le premier lancement comme déjà fait ; l'assistant est donc rejoué manuellement depuis le gestionnaire pour la capture `09`.
- Ces captures valident donc le **rendu visuel et les interactions de l'interface**, pas le fonctionnement réel du micro, de Piper, d'Ollama, de l'OCR ni du coffre `keyring`, ni une installation réelle de paquets. Ces derniers restent à vérifier sur le PC Windows (voir `README.md` §8).
- Aucune erreur console et aucune erreur de page n'ont été relevées pendant la séquence de capture.

## Vues

| Fichier | Dimensions | Contenu |
|---|---|---|
| `01-console.png` | 1360 × 860 | Console au chargement : globe, cinq satellites, PIP OCR, barre système |
| `02-dialogue-confirmation.png` | 1360 × 860 | Après « ouvre la calculatrice » : proposition avec confirmation |
| `03-historique.png` | 1360 × 860 | Journal local après les interactions de démonstration |
| `04-reglages.png` | 1360 × 860 | Fournisseur, modèle, voix Piper, VAD, raccourci, clé API |
| `05-modules.png` | 1360 × 860 | Gestionnaire des dix profils, avec retrait confirmé et historique local |
| `06-volet-dialogue.png` | 1360 × 860 | Dialogue déployé en volet complet |
| `07-mode-orbite.png` | 1360 × 860 | Satellites repliés, globe seul |
| `08-petite-fenetre.png` | 960 × 640 | Console en fenêtre réduite |
| `09-premier-lancement.png` | 1360 × 860 | Assistant de premier lancement : fonctions essentielles incluses et choix cochés |

## Reproduction manuelle

```bash
cd ui
npm ci
npm run build
cd ..
python3 -m http.server 8765 --bind 127.0.0.1 --directory src/jarvis/web
```

Ouvrir `http://127.0.0.1:8765/index.html` à 1360 × 860 puis 960 × 640. Pour retrouver exactement les vues ci-dessus : envoyer « ouvre la calculatrice », ouvrir Historique, Réglages, le gestionnaire de modules, le volet complet du dialogue, puis activer `MODE ORBITE`. Pour la vue `09` : depuis le gestionnaire de modules, cliquer sur **Rejouer l'assistant de premier lancement** puis cocher deux fonctions.
