# CONTEXT — FlatTrim

> 🌐 **Langue / Language** : [English](CONTEXT.md) | Français


> **Note aux assistants IA et aux nouveaux contributeurs** : ce fichier est le point d'entrée du projet. Lis-le en premier. Il te donne le contexte général. Pour les détails techniques, consulte ensuite [`docs/architecture.md`](docs/architecture.md).

## En une phrase

**FlatTrim** est une application desktop GTK3 (Python + PyGObject) pour Linux qui centralise la gestion des paquets Flatpak : tableau de bord, mise à jour, purge sécurisée, protection des runtimes.

## État du projet

**MVP terminé et fonctionnel.** Toutes les fonctionnalités de la spec initiale sont implémentées, testées en local, et la CI GitHub Actions passe au vert.

## Stack technique

- **Langage** : Python 3.12 (Python système d'Ubuntu 24.04 / Mint 22.3)
- **UI** : GTK3 via PyGObject (`python3-gi`, `gir1.2-gtk-3.0`)
- **Config** : YAML (`python3-yaml`)
- **Interaction Flatpak** : `subprocess` + commandes officielles (`flatpak list`, `update`, `uninstall`, `mask`)
- **Automatisation** : timer systemd user généré par l'app
- **CI** : GitHub Actions (workflow `ci.yaml` — smoke test des imports sur Python système)

## Historique technique important

Le projet a d'abord été tenté en **Go + gotk3**, mais cette bibliothèque est mal maintenue (versions cassées, API instable). Le passage à **Python + PyGObject** a été décidé pour bénéficier des bindings officiels maintenus par le projet GNOME. **Ne pas revenir à Go** sans raison majeure.

## Structure du code

- `flattrim/flatpak.py` — Parsing `flatpak list`, détection des orphelins, épinglage (`mask`/`unmask`), gestion des annulations d'authentification.
- `flattrim/config.py` — Lecture/écriture du fichier YAML dans `~/.config/flattrim/`.
- `flattrim/distro.py` — Détection de la distribution, intégration `mintupdate` (Linux Mint uniquement).
- `flattrim/launcher.py` — Création des fichiers `.desktop` (menu + bureau).
- `flattrim/timer.py` — Génération et activation du timer systemd user.
- `flattrim/ui/*.py` — Interface GTK3 (une classe par onglet).

## Décisions de conception clés

1. **Détection des orphelins** : on combine (a) les runtimes référencés par les apps via `flatpak list --app`, (b) les extensions déclarées par chaque app via `flatpak info --show-extensions <app>`, (c) les motifs épinglés via `flatpak mask`. Tout ce qui reste est orphelin candidat.
2. **Purge** : on **n'exécute jamais** `flatpak uninstall <ref>` ref par ref. On utilise toujours `flatpak uninstall --unused -y` pour laisser flatpak décider lui-même de ce qui est réellement inutilisé. C'est la seule méthode sûre (documentée dans la spec).
3. **Protection (épinglage)** : utilise `flatpak mask` officiel. Un paquet épinglé n'est ni purgé ni mis à jour.
4. **SDK protégés par défaut** : les runtimes dont l'ID finit par `.Sdk` ne sont jamais proposés à la purge (ce sont des outils de développement).
5. **Annulations d'authentification** : interceptées par `_is_auth_cancelled()` dans `flatpak.py` et traitées comme des non-événements (lève `AuthCancelled`, géré silencieusement dans l'UI).

## À vérifier (test en cours)

- [ ] Tester l'onglet Mise à jour avec **plusieurs** MAJ simultanées :
  - vérifier que toutes les cases sont cochées par défaut,
  - vérifier que « Tout décocher » désactive bien le bouton « Mettre à jour la sélection »,
  - cocher partiellement et vérifier que seules les refs cochées sont passées à `flatpak update`,
  - vérifier que le journal défile correctement et affiche toutes les lignes.
- [ ] Vérifier l'affichage `version_installée → version_disponible` quand plusieurs MAJ sont présentes (déjà validé avec 1 MAJ : `51.3 → 51.3.1`).

## Idées pour la suite (non planifiées)

- **Double-clic sur une ligne** du tableau de bord : afficher une fenêtre de détails pour un runtime (taille, dépendances, apps qui l'utilisent).
- **Barre de recherche** dans le tableau de bord pour filtrer parmi les apps et runtimes.
- **Notifications desktop** (libnotify) quand une mise à jour automatique (timer systemd) se termine.
- **Packaging `.deb`** et/ou **AppImage** pour distribuer FlatTrim sans dépendances Python.
- **Historique SQLite** des purges et mises à jour (date, refs concernées, espace libéré).
- **Support multi-distributions** pour désactiver les MAJ Flatpak dans GNOME Software / KDE Discover (Ubuntu, Fedora, etc.).
- **Tests unitaires** pour `parse_size`, `find_orphans`, `_is_auth_cancelled`.

## Ajouter une chaîne traduite

Quand tu ajoutes une nouvelle chaîne d'interface, suis ces 3 étapes :

1. Ajoute la clé dans `flattrim/i18n.py` dans `_TRANSLATIONS["en"]` :
   `"ma_cle": "My new string",`
2. Ajoute la même clé dans `_TRANSLATIONS["fr"]` :
   `"ma_cle": "Ma nouvelle chaîne",`
3. Utilise `tr("ma_cle")` dans le code UI (jamais de chaîne en dur).

Si une clé manque dans une langue, `tr()` renvoie la clé elle-même (bug visible).
Si une chaîne est en dur, elle s'affichera dans la langue dans laquelle elle a été écrite, quelle que soit la langue de l'utilisateur.

**Vérification avant commit** : `python3 -m flattrim.i18n` (le module a un `__main__` qui liste les clés manquantes — à ajouter plus tard).

## Ce qui n'est pas encore fait (backlog)

- Packaging `.deb` / AppImage
- Historique SQLite des purges et mises à jour
- Notifications desktop (libnotify) à la fin des mises à jour
- Support Ubuntu/GNOME Software pour la désactivation des MAJ Flatpak
- Support Fedora / Arch / openSUSE pour la désactivation des MAJ Flatpak
- Tests unitaires (la CI actuelle ne fait qu'un smoke test)

## Licence

MIT. Voir `LICENSE`.
