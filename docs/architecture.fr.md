# Architecture de FlatTrim

> 🌐 **Langue / Language** : [English](docs/architecture.md) | Français


Ce document décrit l'architecture technique, les modules, les flux de données et les décisions de conception. Pour un résumé rapide, voir [`CONTEXT.md`](../CONTEXT.md) à la racine.

## Vue d'ensemble

FlatTrim est une application Python qui se compose de trois couches :

1. **Couche métier** (`flattrim/*.py`) — indépendante de GTK, testable, réutilisable.
2. **Couche interface** (`flattrim/ui/*.py`) — GTK3, un module par onglet.
3. **Point d'entrée** (`run.py`) — assemble tout et lance la boucle GTK.

## Couche métier

### `flatpak.py`

Le cœur du projet. Gère toutes les interactions avec `flatpak` via `subprocess`.

**Fonctions principales** :
- `list_all()` — liste apps + runtimes avec taille (deux appels séparés).
- `find_orphans(keep_dev_tools=True)` — retourne un `Usage` avec les orphelins proposés à la purge.
- `list_unused(runtimes)` — runtimes que flatpak juge inutilisés, par installation et architecture.
- `uninstall_commands(refs)` — commandes qui suppriment exactement ces refs.
- `protect(ref)` / `unprotect(ref)` — `flatpak pin` (purge) + `flatpak mask` (mises à jour).
- `allow_updates(ref)` — épinglé mais pas masqué : jamais purgé, toujours mis à jour.
- `list_protection(runtimes)` — « full » (épinglé et masqué), « purge » (épinglé seulement, ce que flatpak fait aussi d'office pour un runtime installé explicitement), « mask » (masqué seulement, donc un nettoyage peut encore le supprimer) ou rien.
- `list_usage(runtimes)` — applications qui utilisent chaque runtime : leur runtime, leurs extensions, et les extensions de ceux-ci. Les runtimes Nvidia qui ne correspondent pas au pilote chargé sont ignorés.
- `list_unused_pins()` — runtimes épinglés qui semblent inutilisés.
- `list_updates()` — mises à jour disponibles sans les refs masquées, et l'erreur si la vérification a échoué.
- `list_history()` — opérations encore présentes dans le journal système, quel que soit l'outil, d'après `flatpak history`.

**Détection des orphelins** :

```
inutilisés = liste affichée par `flatpak uninstall --unused` (sans -y ni entrée standard : rien n'est supprimé)
orphelins  = inutilisés - refs masquées - SDK (si keep_dev_tools)
```

**Gestion des annulations** : `_is_auth_cancelled()` détecte les messages « cancelled », « authentication failed », etc. et lève `AuthCancelled` au lieu de `RuntimeError`.

### `config.py`

Dataclasses `Config`, `AutoUpdate`, `Purge`, `Notifications`, `History` sérialisées en YAML dans `~/.config/flattrim/flattrim.yaml`.

### `distro.py`

Détection via `/etc/os-release`. Intégration Mint : lecture/écriture de `com.linuxmint.updates show-flatpak-updates` et `auto-update-flatpaks` via `gsettings`.

`mint_purge_schedule()` détecte quand mintupdate lance `flatpak uninstall --unused -y` : à chaque ouverture de session (`"login"`, dans `/usr/bin/mintupdate-launcher`), ou chaque jour depuis mintupdate 7.1.6 (`"daily"`, dans `session_automatic_upgrades.py`). `mint_purge_active()` lit aussi les réglages : la purge quotidienne n'a lieu que si les Flatpak ou les extensions Cinnamon sont mis à jour automatiquement. Un orphelin peut donc disparaître sans FlatTrim.

`mintupdate.restart()` arrête mintupdate et lance directement `mintUpdate.py` : le lanceur ferait d'abord la purge. Il refuse si mintupdate travaille (inhibiteur de session, transaction aptkit ou `flatpak-update-worker`).

### `launcher.py`

Génère des fichiers `.desktop` dans `~/.local/share/applications/` (menu) et `~/Bureau/` ou `~/Desktop/` (bureau). Inclut `StartupWMClass` pour que l'icône de fenêtre soit associée au lanceur.

### `timer.py`

Génère `flattrim-update.service` et `flattrim-update.timer` dans `~/.config/systemd/user/`. Active via `systemctl --user enable --now`. Le service appelle `flatpak update` directement, ou `run.py --update` si `notifications.update_result` est activé. Il attend d'abord une route par défaut, car un service utilisateur ne peut pas dépendre de `network-online.target` ; `refresh()` met à niveau, à l'ouverture de FlatTrim, un service écrit par une version précédente. `next_run()` demande à systemd la date de la prochaine mise à jour, affichée dans l'onglet Configuration.

`flattrim-notify.service` et `flattrim-notify.timer` lancent `run.py --check` une fois par jour. `KillMode=process` laisse la fenêtre ouverte par un clic survivre au service.

### `notify.py`

`check()` cherche les runtimes épinglés inutilisés et les mises à jour disponibles, et ne retourne que ce qui n'a pas encore été signalé (état dans `~/.local/state/flattrim/notified.json`). `Notifier` parle à `org.freedesktop.Notifications` par Gio, sans GTK ni libnotify. Un clic n'atteint qu'un processus vivant : `run_check()` attend donc jusqu'à 6 heures, puis lance `run.py --tab <onglet>`. Si FlatTrim est déjà ouvert, ce second lancement lui demande, par l'action `show-tab`, de passer au premier plan.

`run_update()` est la mise à jour automatique : elle réessaie jusqu'à 3 fois, toutes les 10 minutes, puis signale ce qui a changé ou l'erreur. Elle ne dit rien s'il n'y avait rien à mettre à jour.

### `updater.py`

`run()` lance une mise à jour pour l'onglet Mise à jour et `run.py --update`. Ce qui a changé est trouvé en comparant les commits installés avant et après, sans lire la sortie de flatpak. Quand un dépôt est injoignable, `flatpak update` n'affiche qu'un avertissement et retourne 0 : `flatpak.list_updates()` dit alors si c'est une vraie panne.

### `history.py`

`flatpak history` lit le journal système, qui efface ses plus vieilles entrées. `sync()` recopie les installations, mises à jour et suppressions dans `~/.local/state/flattrim/history.db` (SQLite). Les dates sont enregistrées en UTC, pour qu'une même opération ne soit jamais enregistrée deux fois. `sync()` relève aussi la taille de chaque ref installée : flatpak ne la connaît plus après une suppression, et c'est ce qui permet de retrouver la place libérée. Elle s'exécute à l'ouverture de la fenêtre, à l'affichage de l'onglet Historique, après une purge, et dans `run.py --check` si `history.daily` est activé.

### `leftovers.py`

`find()` liste les dossiers de `~/.var/app` dont le nom ne correspond à aucune ref installée, toutes installations confondues. Les liens symboliques sont ignorés : flatpak en laisse un quand une application est renommée. Les tailles sont la place occupée sur le disque. La date de désinstallation vient de l'historique, si elle est connue. `trash()` revérifie que l'application n'est pas installée, puis utilise la corbeille (Gio), sans jamais se rabattre sur une suppression.

### `notes.py`

Notes sur les runtimes épinglés, dans `~/.config/flattrim/notes.yaml`, une par installation et par ref. Elles ne sont pas dans `flattrim.yaml`, que l'onglet Configuration réécrit en entier. Désépingler masque une note sans l'effacer.

## Couche interface

Chaque onglet est une sous-classe de `Gtk.Box` :

| Fichier | Classe | Rôle |
|---|---|---|
| `ui/app.py` | `FlatTrimApp(Gtk.Application)` | Fenêtre principale, Notebook à 8 onglets |
| `ui/dashboard.py` | `Dashboard(Gtk.Box)` | TreeView hiérarchique apps/runtimes |
| `ui/update.py` | `UpdatePanel(Gtk.Box)` | Bouton MAJ + log temps réel |
| `ui/purge.py` | `PurgePanel(Gtk.Box)` | Liste orphelins avec cases à cocher |
| `ui/leftovers.py` | `LeftoversPanel(Gtk.Box)` | Données d'applications désinstallées, mises à la corbeille sur demande |
| `ui/pins.py` | `PinsPanel(Gtk.Box)` | Protection via `flatpak pin` et `flatpak mask` |
| `ui/history.py` | `HistoryPanel(Gtk.Box)` | Opérations enregistrées, filtrées par nom et par type |
| `ui/config_panel.py` | `ConfigPanel(Gtk.Box)` | Timer, lanceurs, mintupdate, purge |
| `ui/help.py` | `HelpPanel(Gtk.Box)` | Texte d'aide statique, une section par onglet |
| `ui/widgets.py` | `make_log_view()` | Vue de journal partagée avec boutons Copier/Vider |
| `ui/widgets.py` | `SearchEntry`, `filter_listbox()` | Filtre par nom partagé par six onglets ; une ligne masquée ne fait jamais partie de la sélection |
| `ui/dashboard.py` (méthode) | `_on_row_activated` | Double-clic → fenêtre de détails `flatpak info` |

**Threading** : les opérations longues (`flatpak list`, `update`, `uninstall`) tournent dans un `threading.Thread` et remontent les résultats à GTK via `GLib.idle_add`. Ça évite de figer l'UI.

## Flux de données

**Chargement du dashboard** :

```
Dashboard.refresh_async()
  -> threading.Thread(_worker)
    -> flatpak.find_orphans()
      -> subprocess.run("flatpak list --app ...")
      -> subprocess.run("flatpak list --runtime ...")
      -> subprocess.run("flatpak mask")
      -> subprocess.run("flatpak uninstall --unused") sans -y : liste seule
    -> retourne Usage
  -> GLib.idle_add(_render, usage)
    -> store.clear()
    -> remplit le TreeStore
  -> flatpak.list_usage() : plus lent, un `flatpak info` par application et par runtime utilisé
  -> GLib.idle_add(_show_usage, ...) : remplit la colonne « Utilisé par »
```

**Purge** :

```
PurgePanel._on_purge_clicked()
  -> dialogue de confirmation
  -> threading.Thread(_worker_purge)
    -> flatpak.find_orphans() à nouveau : écarte les refs qui ne sont plus inutilisées
    -> subprocess.Popen("flatpak uninstall -y --no-related <refs cochées>")
    -> lecture stdout ligne par ligne -> GLib.idle_add(_log, line)
  -> refresh_async() à la fin
```

## Décisions de conception

**Pourquoi pas `flatpak uninstall --unused -y` ?**
Cette commande supprime tout ce que flatpak juge inutilisé, quelles que soient les cases cochées. FlatTrim laisse toujours flatpak décider de ce qui est inutilisé, mais ne supprime que les refs cochées. `--no-related` conserve les extensions non cochées.

**Pourquoi garder les SDK par défaut ?**
Un SDK (`org.*.Sdk`) est un outil de développement, jamais référencé par une app. Sans le filtre `keep_dev_tools`, il apparaîtrait comme orphelin. Le filtre évite de proposer à la purge des outils nécessaires au développement.

**Pourquoi à la fois `flatpak pin` et `flatpak mask` ?**
`pin` empêche `--unused` de supprimer un runtime, `mask` empêche les mises à jour. Aucun ne fait le travail de l'autre, donc l'utilisateur choisit pour chaque runtime : `pin` seul garde les correctifs de sécurité, les deux figent la version. Les deux sont officiels, donc la protection vaut aussi en dehors de FlatTrim.

**Pourquoi Python + PyGObject plutôt que Go + gotk3 ?**
`gotk3` est mal maintenu (versions cassées, API instable). PyGObject est le binding officiel maintenu par le projet GNOME. Le passage à Python a éliminé toute une classe de problèmes de compilation.

## Tests

La CI actuelle (`ci.yaml`) fait un **smoke test** : elle vérifie que chaque module Python s'importe sans erreur sur Ubuntu 24.04 avec le Python système. Ce n'est pas exhaustif, mais ça garantit que le code compile et que les dépendances sont correctement déclarées.

Elle exécute aussi `python3 -m flattrim.i18n` pour vérifier que les dictionnaires de traduction EN et FR ont le même ensemble de clés.

Les tests unitaires sont dans `tests/` : `test_flatpak.py` (couche métier, avec des sorties flatpak enregistrées), `test_config.py` (fichier de configuration), `test_notify.py` (ce qui est signalé et quand), `test_updater.py` (résultat d'une mise à jour), `test_history.py` (ce qui est gardé), `test_leftovers.py` (données oubliées, dans un dossier personnel temporaire), `test_notes.py` (fichier des notes) et `test_ui.py` (onglets, nécessite un affichage) :

    xvfb-run -a python3 -m unittest discover -s tests -t .

**Tests unitaires à ajouter** (backlog) : `_is_auth_cancelled()`.
