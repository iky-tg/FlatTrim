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
- `find_orphans(keep_dev_tools=True)` — construit le graphe de dépendances et retourne un `Usage`.
- `mask(ref)` / `unmask(ref)` — épinglage via `flatpak mask`.
- `_list_masked_patterns()` — liste les motifs épinglés.
- `_list_all_referenced_extensions()` — parcourt chaque app et collecte ses extensions déclarées.

**Détection des orphelins (algorithme)** :

```
used = set()
used |= runtimes référencés par les apps (flatpak list --app)
used |= extensions déclarées par chaque app (flatpak info --show-extensions <app>)
used |= addons d'apps installées (ex: PeaZip.Addon pour PeaZip)
used |= refs épinglées (flatpak mask)

orphelins = runtimes - used
orphelins -= SDK (si keep_dev_tools)
```

**Gestion des annulations** : `_is_auth_cancelled()` détecte les messages « cancelled », « authentication failed », etc. et lève `AuthCancelled` au lieu de `RuntimeError`.

### `config.py`

Dataclasses `Config`, `AutoUpdate`, `Purge` sérialisées en YAML dans `~/.config/flattrim/flattrim.yaml`.

### `distro.py`

Détection via `/etc/os-release`. Intégration Mint : lecture/écriture de `com.linuxmint.updates show-flatpak-updates` et `auto-update-flatpaks` via `gsettings`.

### `launcher.py`

Génère des fichiers `.desktop` dans `~/.local/share/applications/` (menu) et `~/Bureau/` ou `~/Desktop/` (bureau). Inclut `StartupWMClass` pour que l'icône de fenêtre soit associée au lanceur.

### `timer.py`

Génère `flattrim-update.service` et `flattrim-update.timer` dans `~/.config/systemd/user/`. Active via `systemctl --user enable --now`.

## Couche interface

Chaque onglet est une sous-classe de `Gtk.Box` :

| Fichier | Classe | Rôle |
|---|---|---|
| `ui/app.py` | `FlatTrimApp(Gtk.Application)` | Fenêtre principale, Notebook à 5 onglets |
| `ui/dashboard.py` | `Dashboard(Gtk.Box)` | TreeView hiérarchique apps/runtimes |
| `ui/update.py` | `UpdatePanel(Gtk.Box)` | Bouton MAJ + log temps réel |
| `ui/purge.py` | `PurgePanel(Gtk.Box)` | Liste orphelins avec cases à cocher |
| `ui/pins.py` | `PinsPanel(Gtk.Box)` | Protection via `flatpak mask` |
| `ui/config_panel.py` | `ConfigPanel(Gtk.Box)` | Timer, lanceurs, mintupdate, purge |
| `ui/widgets.py` | `make_log_view()` | Vue de journal partagée avec boutons Copier/Vider |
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
      -> subprocess.run("flatpak list --app --columns=runtime")
      -> subprocess.run("flatpak info --show-extensions <app>") pour chaque app
      -> subprocess.run("flatpak mask")
    -> retourne Usage
  -> GLib.idle_add(_render, usage)
    -> store.clear()
    -> remplit le TreeStore
```

**Purge** :

```
PurgePanel._on_purge_clicked()
  -> dialogue de confirmation
  -> threading.Thread(_worker_purge)
    -> subprocess.Popen("flatpak uninstall --unused -y")
    -> lecture stdout ligne par ligne -> GLib.idle_add(_log, line)
  -> refresh_async() à la fin
```

## Décisions de conception

**Pourquoi `flatpak uninstall --unused` et pas `flatpak uninstall <ref>` ?**
`--unused` laisse flatpak décider ce qui est réellement inutilisé. C'est la seule méthode qui évite de casser des dépendances cachées. La liste des orphelins n'est qu'une **estimation** pour l'affichage.

**Pourquoi garder les SDK par défaut ?**
Un SDK (`org.*.Sdk`) est un outil de développement, jamais référencé par une app. Sans le filtre `keep_dev_tools`, il apparaîtrait comme orphelin. Le filtre évite de proposer à la purge des outils nécessaires au développement.

**Pourquoi `flatpak mask` et pas une liste custom dans la config ?**
`flatpak mask` est officiel, portable, et empêche aussi les mises à jour. Une liste custom dans la config n'aurait pas cet effet. C'est l'utilisateur qui décide explicitement de protéger un runtime.

**Pourquoi Python + PyGObject plutôt que Go + gotk3 ?**
`gotk3` est mal maintenu (versions cassées, API instable). PyGObject est le binding officiel maintenu par le projet GNOME. Le passage à Python a éliminé toute une classe de problèmes de compilation.

## Tests

La CI actuelle (`ci.yaml`) fait un **smoke test** : elle vérifie que chaque module Python s'importe sans erreur sur Ubuntu 24.04 avec le Python système. Ce n'est pas exhaustif, mais ça garantit que le code compile et que les dépendances sont correctement déclarées.

Elle exécute aussi `python3 -m flattrim.i18n` pour vérifier que les dictionnaires de traduction EN et FR ont le même ensemble de clés.

**Tests unitaires à ajouter** (backlog) :
- `parse_size()` avec différentes locales et unités.
- `find_orphans()` avec des jeux de données mockés.
- `_is_auth_cancelled()` avec différentes sorties flatpak.

