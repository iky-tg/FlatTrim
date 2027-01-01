# FlatTrim

> 🌐 **Langue / Language** : [English](README.md) | Français


[![CI](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml/badge.svg)](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![GTK3](https://img.shields.io/badge/GTK-3.24-green.svg)](https://www.gtk.org/)
[![Platform](https://img.shields.io/badge/platform-Linux-lightgrey.svg)]()


**Comprendre et protéger ses Flatpak, et récupérer de la place.**

FlatTrim est une application GTK3 légère qui montre à quoi sert chaque runtime Flatpak, quelles applications l'utilisent et la place qu'il prend.

## Pourquoi FlatTrim ?

Certains systèmes suppriment déjà les runtimes inutilisés : Linux Mint le fait à l'ouverture de session ou chaque jour, selon la version de son gestionnaire de mises à jour. Mais ce nettoyage est silencieux et ne voit pas tout. FlatTrim permet de :

- **Comprendre** : voir quelles applications utilisent chaque runtime, et ce qui a été supprimé récemment, quel que soit l'outil.
- **Protéger** : épingler un runtime que le système supprimerait sans demander, comme un SDK.
- **Récupérer de la place** : repérer les runtimes épinglés qui semblent inutilisés, comme un ancien pilote graphique. Le nettoyage automatique n'y touche jamais. Retrouver aussi les données laissées par des applications désinstallées.
- **Choisir** : décider quoi mettre à jour et quoi supprimer, ligne par ligne.

## Captures d'écran

*Les applications et les tailles affichées sont des exemples.*

### Tableau de bord
![Tableau de bord](docs/screenshots/fr/dashboard.png)

### Purge des orphelins
![Purge](docs/screenshots/fr/purge.png)

### Données oubliées
![Données](docs/screenshots/fr/data.png)

### Protection des runtimes
![Protection](docs/screenshots/fr/protection.png)

### Mise à jour
![Mise à jour](docs/screenshots/fr/update.png)

### Historique
![Historique](docs/screenshots/fr/history.png)

### Configuration
![Configuration](docs/screenshots/fr/config.png)

### Aide
![Aide](docs/screenshots/fr/help.png)

## Fonctionnalités

- **Tableau de bord** : liste hiérarchique des applications et des runtimes, avec leur taille et version. Une colonne « Utilisé par » indique les applications qui ont besoin de chaque runtime ou extension. Les runtimes orphelins sont surlignés en rouge. Double-clic sur une ligne pour voir les détails `flatpak info`.
- **Mise à jour** : liste avec cases à cocher, « Mettre à jour la sélection », « Tout mettre à jour » et « Rafraîchir les métadonnées » (`flatpak update --appstream`). Journal en temps réel.
- **Purge sécurisée** : liste des orphelins avec cases à cocher. Vous choisissez ce qui est supprimé. La liste est celle que Flatpak juge lui-même inutilisée, et seules les lignes cochées sont supprimées. L'onglet liste aussi les suppressions récentes, quel que soit l'outil.
- **Données oubliées** : liste les dossiers que des applications désinstallées ont laissés dans `~/.var/app`, avec leur taille et la date de leur dernière modification. Rien n'est coché d'avance, et les dossiers cochés vont à la corbeille : vous pouvez les restaurer.
- **Protection** : protège des runtimes de la purge avec `flatpak pin`. Pour chacun, choisissez s'il est encore mis à jour ou figé à sa version avec `flatpak mask`. L'onglet indique quelles applications utilisent chaque runtime et signale les runtimes épinglés qui semblent inutilisés. Vous pouvez ajouter une note à un runtime épinglé pour vous rappeler pourquoi vous le gardez. Utile pour les runtimes nécessaires à des applications installées hors Flatpak (par exemple via APT).
- **Recherche** : filtre par nom dans ces cinq onglets et dans l'historique (Ctrl+F). Les lignes masquées par le filtre ne font pas partie de la sélection.
- **Historique** : un onglet garde les installations, mises à jour et suppressions, quel que soit l'outil, même quand le journal du système les a oubliées, avec la place libérée quand elle est connue. L'enregistrement peut aussi se faire une fois par jour, fenêtre fermée (dans Configuration).
- **Automatisation** : génère un timer systemd user pour mettre à jour Flatpak à la fréquence de votre choix (quotidien, hebdomadaire, mensuel). La date de la prochaine mise à jour est affichée. Voir [Mises à jour automatiques](#mises-à-jour-automatiques).
- **Notifications** : une fois par jour, même fenêtre fermée, vous prévient quand un runtime épinglé semble inutilisé ou quand des mises à jour sont disponibles. Peut aussi vous prévenir à la fin d'une mise à jour, automatique ou non, avec ce qui a changé ou l'erreur. Un clic ouvre le bon onglet. À activer dans Configuration.<br>
  ![Notification de FlatTrim : une mise à jour Flatpak est disponible](docs/screenshots/fr/notification.png)
- **Intégration système** : installe/désinstalle les lanceurs (menu des applications et bureau). Sur Linux Mint, peut désactiver la gestion des MAJ Flatpak dans le Gestionnaire de mises à jour et le redémarrer. Voir [Avec le gestionnaire de mises à jour de Linux Mint](#avec-le-gestionnaire-de-mises-à-jour-de-linux-mint).
- **Configuration** : fichier YAML dans `~/.config/flattrim/flattrim.yaml`.
- **Aide** : un onglet explique les mots utiles et le rôle de chaque onglet.
- **Interface bilingue** : anglais / français, auto-détectée depuis la locale système (avec choix manuel dans Configuration).

## Installation

### Paquet .deb (Linux Mint 22, Ubuntu 24.04 et suivants)

Téléchargez le fichier `.deb` depuis la page [Releases](https://github.com/iky-tg/FlatTrim/releases), puis ouvrez-le, ou lancez dans le dossier de téléchargement :

    sudo apt install ./flattrim_*_all.deb

FlatTrim apparaît alors dans le menu des applications. Pour le retirer : `sudo apt remove flattrim`.

Si vous utilisiez déjà FlatTrim depuis les sources, décochez d'abord ses lanceurs dans l'onglet **Configuration** : sinon le menu continuerait d'ouvrir l'ancienne version.

### Depuis les sources

FlatTrim nécessite Python 3.12, GTK3 et PyGObject. Sur Debian/Ubuntu/Mint :

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-yaml

Sur Fedora :

    sudo dnf install python3-gobject gtk3 python3-pyyaml

Sur Arch Linux :

    sudo pacman -S python-gobject gtk3 python-yaml

Puis :

    git clone https://github.com/iky-tg/FlatTrim.git
    cd FlatTrim
    python3 run.py

Pour installer le lanceur dans le menu : ouvrez l'onglet **Configuration** et cochez **« Installer le lanceur dans le menu des applications »**.

## Utilisation

1. **Tableau de bord** : cliquez sur « Rafraîchir » pour scanner vos Flatpak. Double-cliquez sur une ligne pour voir ses détails.
2. **Mise à jour** : cliquez sur « Vérifier les mises à jour », cochez celles que vous voulez, puis « Mettre à jour la sélection » (ou « Tout mettre à jour »). Utilisez « Rafraîchir les métadonnées » si une mise à jour attendue n'apparaît pas.
3. **Purge** : cochez les orphelins à supprimer, puis cliquez sur « Purger la sélection ». Vous pouvez d'abord vérifier le total affiché.
4. **Données** : voyez ce que des applications désinstallées ont laissé, et mettez à la corbeille ce qui ne vous sert plus.
5. **Protection** : voyez qui utilise chaque runtime, et choisissez sa protection : « jamais purgé », « jamais purgé ni mis à jour » ou « non protégé ».
6. **Historique** : retrouvez ce qui a été installé, mis à jour ou supprimé, et quand.
7. **Configuration** : activez les mises à jour automatiques et les notifications, installez les lanceurs, ajustez les préférences de purge, changez la langue de l'interface (Auto / Français / English — redémarrage nécessaire).
8. **Aide** : retrouvez ces explications dans l'application.

## Mises à jour automatiques

Rien n'est automatique tant que vous ne l'avez pas demandé. Pour l'activer, cochez **« Activer la mise à jour automatique (timer systemd) »** dans l'onglet **Configuration**.

| Réglage | Effet |
|---|---|
| Fréquence : quotidien | chaque jour à l'heure choisie |
| Fréquence : hebdomadaire | chaque lundi |
| Fréquence : mensuel | le 1er de chaque mois |
| Heure | de 0 à 23 : 3 veut dire 3 h du matin, 12 veut dire midi |

- **Ce qui est mis à jour** : toutes les applications et tous les runtimes Flatpak, sauf les runtimes « jamais purgé ni mis à jour ».
- **FlatTrim peut rester fermé** : c'est systemd, déjà présent dans votre système, qui lance la mise à jour. Votre session doit être ouverte.
- **Ordinateur éteint, en veille ou session fermée à l'heure choisie** : la mise à jour est rattrapée à la prochaine ouverture de session ou à la sortie de veille. Si votre ordinateur est éteint la nuit, choisissez plutôt une heure où vous l'utilisez.
- **Pas encore de réseau**, par exemple si le Wi-Fi n'est pas connecté : la mise à jour attend qu'il arrive. Si vous fermez la session avant, elle est reportée à la prochaine date.
- **Prochaine date** : elle est affichée sous les réglages, par exemple « Prochaine mise à jour : lundi 4 janvier à 12 h ».
- **Après une pause** : si vous recochez la case alors qu'une date est passée entre-temps, la mise à jour manquée peut démarrer tout de suite.
- **Résultat** : cochez « Me prévenir à la fin d'une mise à jour, avec son résultat » pour recevoir une notification quand quelque chose a changé ou échoué. L'onglet **Historique** en garde aussi la trace.

## Avec le gestionnaire de mises à jour de Linux Mint

Linux Mint a son propre gestionnaire de mises à jour, `mintupdate`, qui s'occupe aussi des Flatpak. **Les deux peuvent fonctionner ensemble** : ils utilisent le même Flatpak, donc ce que l'un a mis à jour n'est plus à faire pour l'autre, et les protections choisies dans FlatTrim valent pour les deux.

Un seul automatisme suffit pourtant, et c'est plus simple à suivre :

| Vous voulez | Timer de FlatTrim | « Laisser mintupdate gérer les mises à jour Flatpak » |
|---|---|---|
| Ne plus y penser, avec FlatTrim | coché | décoché |
| Ne plus y penser, avec Mint | décoché | coché |
| Valider chaque mise à jour dans FlatTrim | décoché | décoché |

Ces deux cases sont dans l'onglet **Configuration**. Bon à savoir :

- **La case de mintupdate règle deux choses à la fois** : l'affichage des mises à jour Flatpak dans Mint et leur installation automatique. Pour que Mint les affiche sans les installer tout seul, passez par les préférences de `mintupdate`, où les deux réglages sont séparés.
- **mintupdate ne lit l'affichage qu'à son démarrage** : utilisez le bouton « Redémarrer mintupdate » pour appliquer le changement tout de suite.
- **Mint peut encore afficher une mise à jour déjà faite par FlatTrim**, jusqu'à ce qu'il actualise sa liste.
- **Les notifications de FlatTrim ne concernent que ses propres mises à jour.** L'historique, lui, garde aussi celles de Mint.
- **Mint supprime aussi les runtimes inutilisés**, sans demander : à chaque ouverture de session, ou chaque jour avec les versions récentes de `mintupdate` si ses mises à jour automatiques (Flatpak ou extensions Cinnamon) sont activées. Pour garder un runtime, épinglez-le dans l'onglet **Protection**.

## Structure du projet

    FlatTrim/
    ├── flattrim/
    │   ├── flatpak.py       # Parsing flatpak list, détection orphelins
    │   ├── config.py        # Gestion du fichier YAML
    │   ├── distro.py        # Détection distribution, réglages Mint
    │   ├── mintupdate.py    # Redémarrage du gestionnaire de Mint
    │   ├── notify.py        # Vérification quotidienne et notifications
    │   ├── updater.py       # Lance une mise à jour et donne son résultat
    │   ├── history.py       # Historique des opérations (SQLite)
    │   ├── leftovers.py     # Données d'applications désinstallées
    │   ├── notes.py         # Notes sur les runtimes épinglés
    │   ├── launcher.py      # Création des fichiers .desktop
    │   ├── timer.py         # Timer systemd
    │   └── ui/
    │       ├── app.py       # Fenêtre principale
    │       ├── dashboard.py # Onglet Tableau de bord
    │       ├── update.py    # Onglet Mise à jour
    │       ├── purge.py     # Onglet Purge
    │       ├── leftovers.py # Onglet Données
    │       ├── pins.py      # Onglet Protection
    │       ├── history.py   # Onglet Historique
    │       ├── config_panel.py # Onglet Configuration
    │       ├── help.py      # Onglet Aide
    │       └── widgets.py   # Éléments partagés (journal, etc.)
    ├── packaging/           # Paquet .deb
    ├── run.py               # Point d'entrée
    ├── requirements.txt
    └── README.md

## Documentation

- [Contexte du projet (CONTEXT.fr.md)](CONTEXT.fr.md) — point d'entrée pour comprendre FlatTrim en 2 minutes.
- [Architecture et décisions techniques](docs/architecture.fr.md) — détails sur les modules, les flux, et le « pourquoi » des choix.

## Licence

MIT. Voir `LICENSE`.
