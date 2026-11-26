# Installer Jarvis sans être informaticien

Ce guide est fait pour une personne qui veut **juste que ça marche**. Pas besoin de connaître PowerShell ou Python.

## 1. Ce dont vous avez besoin

Trois petits programmes gratuits, à installer **une seule fois** :

| Programme | Pourquoi | Téléchargement |
|---|---|---|
| Python 3.11 ou plus récent | Fait fonctionner le cerveau de Jarvis | [python.org/downloads](https://www.python.org/downloads/) |
| Node.js 22 LTS | Prépare la fenêtre et les boutons | [nodejs.org](https://nodejs.org/) |
| WebView2 Runtime | Affiche la fenêtre Windows de Jarvis | [WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/) |

WebView2 est souvent déjà installé avec Microsoft Edge. `INSTALLER.bat` le vérifie : si le Runtime manque, il ouvre la bonne page et s’arrête avant toute installation.

**Important pour Python :** pendant l’installation, coche la case **« Add Python to PATH »** en bas de la fenêtre. C’est la seule étape piège. `pythonnet`, nécessaire à la fenêtre Windows, est installé automatiquement par `INSTALLER.bat`.

## 2. Installation en une action

1. Téléchargez ou copiez le dossier du projet sur votre PC, par exemple dans `C:\Users\VotrePrenom\jarvis`.
2. Ouvrez ce dossier.
3. **Double-cliquez sur `INSTALLER.bat`.**

Une fenêtre noire s’ouvre et affiche simplement où elle en est :

```text
[PRE] Verification de WebView2 (fenetre Windows)...
[1/4] Creation de l'environnement Python...
[2/4] Installation des composants Python...
[3/4] Preparation de l'interface...
[4/4] Verification rapide...
Installation terminee. Lancement de Jarvis...
```

Patientez quelques minutes la première fois. À la fin, la fenêtre Jarvis s’ouvre toute seule.

Si Python, Node.js ou WebView2 manque, le script ouvre automatiquement la bonne page de téléchargement et vous explique quoi faire. Il n’y a rien à taper.

## 3. Ouvrir Jarvis les autres jours

Double-cliquez sur **`DEMARRER.bat`**.

C’est tout. Le fichier `INSTALLER.bat` ne sert qu’une fois, ou après une mise à jour du projet.

## 4. À quoi ressemble Jarvis

La console s’ouvre en français, en mode **HORS LIGNE** par défaut. Les boutons importants sont toujours visibles : micro, modules, vision OCR et sécurité.

![Console principale de Jarvis](images/01-console.png)

Vous écrivez une demande dans la barre en bas. Si Jarvis propose une action du PC, il demande toujours **Confirmer** ou **Annuler** avant de la faire.

![Dialogue avec confirmation](images/02-conversation.png)

Le bouton **MODULES** montre ce qui est prêt et ce qui manque. Rien ne s’installe sans que vous le demandiez, puis vous devez confirmer une deuxième fois. Un module installé peut aussi être **retiré** depuis cette liste, après confirmation. Les fonctions essentielles (Core et Desktop) ne peuvent pas être retirées.

![Gestionnaire de modules](images/03-modules.png)

Le bouton **Sécurité** sert à choisir le fournisseur et à enregistrer une clé API. La clé va dans le coffre du Windows, jamais dans un fichier du projet.

![Réglages et secrets](images/04-reglages.png)

Le bouton **VISION OCR** lit le texte affiché à l’écran. C’est désactivé au départ, et vous pouvez l’arrêter à tout moment.

![Vision OCR locale](images/05-vision.png)

Jarvis s’adapte aussi aux petites fenêtres.

![Fenêtre réduite](images/06-petite-fenetre.png)

## 5. Le premier lancement

La première fois que Jarvis s’ouvre, un assistant demande quelles fonctions vous voulez utiliser : micro, voix, OCR, IA locale, etc. Cochez vos choix puis appuyez sur **Installer la sélection**, et confirmez une dernière fois. Les fonctions essentielles sont incluses automatiquement.

Votre choix est conservé dans un petit fichier `install-state.json` situé dans le dossier `Jarvis` de vos documents Windows (`%APPDATA%`). Vous n’avez rien à en faire : il sert seulement à ne pas reposer la question à chaque démarrage. Si vous changez d’avis, rouvrez **MODULES** puis **Rejouer l'assistant de premier lancement**.

Certaines fonctions ont besoin d’un programme supplémentaire (Tesseract pour l’OCR, Ollama pour l’IA locale). L’assistant vous le signale, mais il ne l’installe pas à votre place.

## 6. Problèmes fréquents

| Message ou situation | Solution simple |
|---|---|
| « Python n'est pas installé » | Installez Python depuis le lien, cochez **Add Python to PATH**, relancez `INSTALLER.bat` |
| « Node.js n'est pas installé » | Installez Node.js LTS depuis le lien, relancez `INSTALLER.bat` |
| « Une étape a échoué » | Relancez `INSTALLER.bat` une fois. Si ça revient, notez le dernier message affiché |
| La fenêtre ne s’ouvre pas | Double-cliquez sur `DEMARRER.bat`. Si rien ne se passe, ouvrez `%APPDATA%\Jarvis\startup.log` : la cause du démarrage y est écrite |
| Le micro ne répond pas | Ouvrez **MODULES**, cherchez **Audio**, puis cliquez sur **Installer** et confirmez |
| Pas de voix | Ouvrez **MODULES**, cherchez **Voix**, puis installez le profil et choisissez un modèle Piper local |
| Vision OCR indisponible | Installez Tesseract avec le français et redémarrez Jarvis |

## 7. Pour aller plus loin

Une fois Jarvis ouvert, tapez `/help` pour voir les commandes. Le catalogue complet est dans [COMMANDS.md](COMMANDS.md) et les règles de sécurité dans [SECURITY.md](SECURITY.md).

La méthode manuelle pour les personnes à l’aise en ligne de commande reste documentée dans le [README](../README.md), section 4.

## 8. Ce que Jarvis sait faire en plus

- **Outils** : notes, tâches, rappels et agenda restent sur votre ordinateur. Vous pouvez aussi chercher un mot dans un dossier sans modifier les fichiers.
- **Historique** : vous voyez ce que Jarvis a proposé, ce que vous avez confirmé ou annulé, et le résultat. Aucune clé n'y est écrite.
- **Mission** : pour une demande avec plusieurs étapes, Jarvis les affiche et attend votre accord pour chacune. Vous pouvez annuler la dernière étape si vous le souhaitez.
- **Voix et modèles** : les réglages permettent de choisir une voix Piper installée et un modèle Ollama déjà présent, ou d'en télécharger un après confirmation.
- **Micro et parole** : l'écoute s'arrête quand vous vous taisez, et parler pendant la réponse interrompt la voix.

Le détail technique est dans [`VAGUE_1_2.md`](VAGUE_1_2.md) et le catalogue des commandes dans [`COMMANDS.md`](COMMANDS.md).
