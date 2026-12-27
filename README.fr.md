# FlatTrim

> 🌐 **Langue / Language** : [English](README.md) | Français


[![CI](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml/badge.svg)](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![GTK3](https://img.shields.io/badge/GTK-3.24-green.svg)](https://www.gtk.org/)
[![Platform](https://img.shields.io/badge/platform-Linux-lightgrey.svg)]()


**Gestionnaire desktop pour Flatpak : tableau de bord, mise à jour, purge.**

FlatTrim est une application GTK3 légère qui vous aide à garder le contrôle sur vos paquets Flatpak. Elle affiche l'espace disque utilisé, détecte les runtimes orphelins, permet de les purger en toute sécurité (avec cases à cocher) et automatise les mises à jour.

## Captures d'écran

### Tableau de bord
![Tableau de bord](docs/screenshots/dashboard.png)

### Purge des orphelins
![Purge](docs/screenshots/purge.png)

### Protection des runtimes
![Protection](docs/screenshots/protection.png)

### Mise à jour
![Mise à jour](docs/screenshots/update.png)

### Configuration
![Configuration](docs/screenshots/config.png)

## Fonctionnalités

- **Tableau de bord** : liste hiérarchique des applications et des runtimes, avec leur taille et version. Les runtimes orphelins sont surlignés en rouge. Double-clic sur une ligne pour voir les détails `flatpak info`.
- **Mise à jour** : bouton « Tout mettre à jour » avec log en temps réel.
- **Purge sécurisée** : liste des orphelins avec cases à cocher. Vous choisissez ce qui est supprimé. La liste est celle que Flatpak juge lui-même inutilisée, et seules les lignes cochées sont supprimées. L'onglet liste aussi les suppressions récentes, quel que soit l'outil.
- **Protection** : protège des runtimes avec `flatpak pin` (jamais purgés) et `flatpak mask` (jamais mis à jour). L'onglet indique quelles applications utilisent chaque runtime et signale les runtimes épinglés qui semblent inutilisés.
- **Automatisation** : génère un timer systemd user pour mettre à jour Flatpak à la fréquence de votre choix (quotidien, hebdomadaire, mensuel).
- **Intégration système** : installe/désinstalle les lanceurs (menu des applications et bureau). Sur Linux Mint, peut désactiver la gestion des MAJ Flatpak dans le Gestionnaire de mises à jour.
- **Configuration** : fichier YAML dans `~/.config/flattrim/flattrim.yaml`.
- **Interface bilingue** : anglais / français, auto-détectée depuis la locale système (avec choix manuel dans Configuration).

## Prérequis

FlatTrim nécessite GTK3 et PyGObject. Sur Debian/Ubuntu/Mint :

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0

Sur Fedora :

    sudo dnf install python3-gobject gtk3

Sur Arch Linux :

    sudo pacman -S python-gobject gtk3

## Installation

Depuis les sources :

    git clone https://github.com/iky-tg/FlatTrim.git
    cd FlatTrim
    python3 run.py

Pour installer le lanceur dans le menu : ouvrez l'onglet **Configuration** et cochez **« Installer le lanceur dans le menu des applications »**.

## Utilisation

1. **Tableau de bord** : cliquez sur « Rafraîchir » pour scanner vos Flatpaks.
2. **Mise à jour** : cliquez sur « Tout mettre à jour » et suivez la progression dans le journal.
3. **Purge** : cochez les orphelins à supprimer, puis cliquez sur « Purger la sélection ». Vous pouvez d'abord vérifier le total affiché.
4. **Configuration** : activez le timer systemd pour des mises à jour automatiques, installez les lanceurs, ajustez les préférences de purge, changez la langue de l'interface (Auto / Français / English — redémarrage nécessaire).

## Structure du projet

    FlatTrim/
    ├── flattrim/
    │   ├── flatpak.py       # Parsing flatpak list, détection orphelins
    │   ├── config.py        # Gestion du fichier YAML
    │   ├── distro.py        # Détection distribution, réglages Mint
    │   ├── launcher.py      # Création des fichiers .desktop
    │   ├── timer.py         # Timer systemd
    │   └── ui/
    │       ├── app.py       # Fenêtre principale
    │       ├── dashboard.py # Onglet Tableau de bord
    │       ├── update.py    # Onglet Mise à jour
    │       ├── purge.py     # Onglet Purge
    │       └── config_panel.py # Onglet Configuration
    ├── run.py               # Point d'entrée
    ├── requirements.txt
    └── README.md

## Documentation

- [Contexte du projet (CONTEXT.md)](CONTEXT.md) — point d'entrée pour comprendre FlatTrim en 2 minutes.
- [Architecture et décisions techniques](docs/architecture.md) — détails sur les modules, les flux, et le « pourquoi » des choix.

## Licence

MIT. Voir `LICENSE`.
