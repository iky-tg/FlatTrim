# CONTEXT — FlatTrim

> 🌐 **Langue / Language** : [English](CONTEXT.md) | Français


> **Note aux assistants IA et aux nouveaux contributeurs** : ce fichier est le point d'entrée du projet. Lis-le en premier. Il te donne le contexte général. Pour les détails techniques, consulte ensuite [`docs/architecture.md`](docs/architecture.md).

## En une phrase

**FlatTrim** est une application desktop GTK3 (Python + PyGObject) pour Linux qui centralise la gestion des paquets Flatpak : tableau de bord, mise à jour (à la main ou automatique), purge sécurisée, données oubliées, protection des runtimes, historique, notifications, aide intégrée. Son objectif : **comprendre et protéger ses Flatpak**. Linux Mint supprime déjà les orphelins (à l'ouverture de session ou chaque jour, selon la version de mintupdate) ; FlatTrim apporte le reste, surtout le repérage des runtimes épinglés mais inutilisés.

## État du projet

**Publié et utilisable.** La version 1.0.0 couvre la spec initiale. Ajoutés depuis sur `main` : notifications, recherche par nom, historique, colonne « Utilisé par », données oubliées, notes et niveaux de protection, résultat et date des mises à jour automatiques. La CI GitHub Actions lance les tests et construit le `.deb` à chaque pull request.

## Stack technique

- **Langage** : Python 3.12 (Python système d'Ubuntu 24.04 / Mint 22.3)
- **UI** : GTK3 via PyGObject (`python3-gi`, `gir1.2-gtk-3.0`)
- **Config** : YAML (`python3-yaml`)
- **Interaction Flatpak** : `subprocess` + commandes officielles (`flatpak list`, `update`, `uninstall`, `pin`, `mask`)
- **Automatisation** : timer systemd user généré par l'app
- **CI** : GitHub Actions (workflow `ci.yaml` — smoke test des imports et tests unitaires sur Python système)

## Historique technique important

Le projet a d'abord été tenté en **Go + gotk3**, mais cette bibliothèque est mal maintenue (versions cassées, API instable). Le passage à **Python + PyGObject** a été décidé pour bénéficier des bindings officiels maintenus par le projet GNOME. **Ne pas revenir à Go** sans raison majeure.

## Structure du code

- `flattrim/flatpak.py` — Parsing `flatpak list`, détection des orphelins, protection (`protect`/`allow_updates`/`unprotect`), gestion des annulations d'authentification.
- `flattrim/config.py` — Lecture/écriture du fichier YAML dans `~/.config/flattrim/`.
- `flattrim/distro.py` — Détection de la distribution, intégration `mintupdate` (Linux Mint uniquement).
- `flattrim/mintupdate.py` — Redémarre mintupdate, sauf s'il travaille.
- `flattrim/launcher.py` — Création des fichiers `.desktop` (menu + bureau).
- `flattrim/timer.py` — Génération et activation du timer systemd user.
- `flattrim/notify.py` — vérification quotidienne (`run.py --check`) et notifications, mise à jour automatique avec son résultat (`run.py --update`).
- `flattrim/updater.py` — lance `flatpak update` et donne ce qui a changé et l'erreur.
- `flattrim/history.py` — historique des opérations, recopié de `flatpak history` dans SQLite (`~/.local/state/flattrim/history.db`).
- `flattrim/leftovers.py` — dossiers de `~/.var/app` laissés par des applications désinstallées.
- `flattrim/notes.py` — notes sur les runtimes épinglés (`~/.config/flattrim/notes.yaml`).
- `flattrim/ui/*.py` — Interface GTK3 (une classe par onglet).

## Décisions de conception clés

1. **Détection des orphelins** : c'est flatpak qui décide. FlatTrim lance `flatpak uninstall --unused` sans `-y` et sans entrée standard : flatpak affiche sa liste, puis répond lui-même « non ». Les SDK et les refs masquées sont retirés de cette liste.
2. **Purge** : recalculer la liste des inutilisés, puis lancer `flatpak uninstall --no-related <refs>` sur les refs cochées qui y figurent encore. Ne jamais lancer `--unused -y`, qui ignore la sélection de l'utilisateur.
3. **Protection (épinglage)** : `flatpak pin` empêche la purge, `flatpak mask` empêche les mises à jour. L'utilisateur choisit pour chaque runtime : épingle seule, ou les deux. `mask` seul ne protège **pas** de `--unused`.
4. **SDK protégés par défaut** : les runtimes dont l'ID finit par `.Sdk` ne sont jamais proposés à la purge (ce sont des outils de développement).
5. **Annulations d'authentification** : interceptées par `_is_auth_cancelled()` dans `flatpak.py` et traitées comme des non-événements (lève `AuthCancelled`, géré silencieusement dans l'UI).
6. **Données oubliées** : elles peuvent être irremplaçables. Rien n'est coché d'avance, les dossiers vont seulement à la corbeille (jamais effacés, même si elle n'est pas disponible), et rien n'est listé si `flatpak list` échoue.
7. **Cohabitation avec mintupdate** : les deux lancent le même `flatpak update`, et `pin` et `mask` valent pour les deux. La case de Configuration écrit deux réglages de Mint (affichage et installation automatique). Le README conseille un seul automatisme à la fois.

## À vérifier (test en cours)

- [ ] Tester l'onglet Mise à jour avec **plusieurs** MAJ simultanées :
  - vérifier que toutes les cases sont cochées par défaut,
  - vérifier que « Tout décocher » désactive bien le bouton « Mettre à jour la sélection »,
  - cocher partiellement et vérifier que seules les refs cochées sont passées à `flatpak update`,
  - vérifier que le journal défile correctement et affiche toutes les lignes.
- [ ] Vérifier l'affichage `version_installée → version_disponible` quand plusieurs MAJ sont présentes (déjà validé avec 1 MAJ : `51.3 → 51.3.1`).

## Idées pour la suite (non planifiées)

- **Support multi-distributions** pour désactiver les MAJ Flatpak dans GNOME Software / KDE Discover (Ubuntu, Fedora, etc.).
- **Tests unitaires** pour `_is_auth_cancelled`.

## Ajouter une chaîne traduite

Quand tu ajoutes une nouvelle chaîne d'interface, suis ces 3 étapes :

1. Ajoute la clé dans `flattrim/i18n.py` dans `_TRANSLATIONS["en"]` :
   `"ma_cle": "My new string",`
2. Ajoute la même clé dans `_TRANSLATIONS["fr"]` :
   `"ma_cle": "Ma nouvelle chaîne",`
3. Utilise `tr("ma_cle")` dans le code UI (jamais de chaîne en dur).

Si une clé manque dans une langue, `tr()` renvoie la clé elle-même (bug visible).
Si une chaîne est en dur, elle s'affichera dans la langue dans laquelle elle a été écrite, quelle que soit la langue de l'utilisateur.

**Vérification avant commit** : `python3 -m flattrim.i18n` (liste les clés manquantes ; la CI le lance aussi).

## Tenir la documentation à jour

Une pull request qui change ce que voit l'utilisateur met aussi à jour, en français et en anglais : le README, ce fichier, `docs/architecture` et l'onglet Aide (`help_*` dans `i18n.py`). Les captures de `docs/screenshots/` utilisent des données d'exemple, jamais celles d'un vrai ordinateur ; les refaire avant chaque version.

## Publier une version

1. Changer `__version__` dans `flattrim/__init__.py` et fusionner dans `main`.
2. Sur GitHub, créer une release avec l'étiquette `vX.Y.Z` (même numéro).
3. Le workflow `release.yaml` construit le `.deb` et l'attache à la release.

Pour le construire soi-même : `packaging/build-deb.sh` (résultat dans `dist/`). La CI le construit, l'installe et le lance aussi à chaque pull request.

## Ce qui n'est pas encore fait (backlog)

- Packaging AppImage
- Support Ubuntu/GNOME Software pour la désactivation des MAJ Flatpak
- Support Fedora / Arch / openSUSE pour la désactivation des MAJ Flatpak

## Licence

MIT. Voir `LICENSE`.
