# Recherche UI/UX — décision technique

## Sources consultées

- Vite — https://vite.dev/guide/
- React TypeScript — https://react.dev/learn/typescript
- Motion for React — https://motion.dev/docs/react
- pywebview API — https://pywebview.flowrl.com/api/

## Décision

Utiliser React + TypeScript + Vite pour le frontend, Motion pour les animations d’état et SVG/CSS pour le visage abstrait. pywebview reste la fenêtre native et expose l’API Python avec `window.pywebview.api.<method>()`.

Vite fournit le serveur de développement et un build optimisé. Motion permet des transitions déclaratives, des animations interrompables et des animations SVG. La 3D WebGL complète n’est pas retenue dans cette tranche : elle ajouterait du poids et des risques de performance avant que le cœur de Jarvis soit stabilisé. Le visage utilise une composition SVG 2.5D, des halos, du bruit et des ressorts d’animation ; Three.js pourra être évalué plus tard si le prototype montre un besoin réel.

## Contraintes d’intégration

Le build Vite sera copié vers `src/jarvis/web` pour que pywebview charge les fichiers statiques depuis le paquet Python. Le pont existant restera local et typé côté frontend. Aucun appel fournisseur IA ne doit être placé directement dans React ; le frontend appelle uniquement l’API Python.
