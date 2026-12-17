# FlatTrim Architecture

> 🌐 **Language / Langue** : English | [Français](architecture.fr.md)

This document describes the technical architecture, modules, data flows, and design decisions. For a quick summary, see [`CONTEXT.md`](../CONTEXT.md) at the repository root.

## Overview

FlatTrim is a Python application made of three layers:

1. **Business layer** (`flattrim/*.py`) — GTK-independent, testable, reusable.
2. **UI layer** (`flattrim/ui/*.py`) — GTK3, one module per tab.
3. **Entry point** (`run.py`) — wires everything and starts the GTK loop.

## Business layer

### `flatpak.py`

The core of the project. Handles all interactions with `flatpak` via `subprocess`.

**Main functions**:
- `list_all()` — lists apps + runtimes with size (two separate calls).
- `find_orphans(keep_dev_tools=True)` — builds the dependency graph and returns a `Usage`.
- `mask(ref)` / `unmask(ref)` — pinning via `flatpak mask`.
- `_list_masked_patterns()` — lists pinned patterns.
- `_list_all_referenced_extensions()` — iterates each app and collects its declared extensions.

**Orphan detection (algorithm)**:

    used = set()
    used |= runtimes referenced by apps (flatpak list --app)
    used |= extensions declared by each app (flatpak info --show-extensions <app>)
    used |= addons of installed apps (e.g. PeaZip.Addon for PeaZip)
    used |= pinned refs (flatpak mask)

    orphans = runtimes - used
    orphans -= SDKs (if keep_dev_tools)

**Cancellation handling**: `_is_auth_cancelled()` detects messages like "cancelled", "authentication failed", etc., and raises `AuthCancelled` instead of `RuntimeError`.

### `config.py`

Dataclasses `Config`, `AutoUpdate`, `Purge` serialized to YAML in `~/.config/flattrim/flattrim.yaml`.

### `distro.py`

Detection via `/etc/os-release`. Mint integration: read/write `com.linuxmint.updates show-flatpak-updates` and `auto-update-flatpaks` via `gsettings`.

### `launcher.py`

Generates `.desktop` files in `~/.local/share/applications/` (menu) and `~/Bureau/` or `~/Desktop/` (desktop). Includes `StartupWMClass` so the window icon is associated with the launcher.

### `timer.py`

Generates `flattrim-update.service` and `flattrim-update.timer` in `~/.config/systemd/user/`. Activates via `systemctl --user enable --now`.

## UI layer

Each tab is a subclass of `Gtk.Box`:

| File | Class | Role |
|---|---|---|
| `ui/app.py` | `FlatTrimApp(Gtk.Application)` | Main window, 5-tab Notebook |
| `ui/dashboard.py` | `Dashboard(Gtk.Box)` | Hierarchical TreeView of apps/runtimes |
| `ui/update.py` | `UpdatePanel(Gtk.Box)` | Update list with checkboxes + real-time log |
| `ui/purge.py` | `PurgePanel(Gtk.Box)` | Orphan list with checkboxes |
| `ui/pins.py` | `PinsPanel(Gtk.Box)` | Protection via `flatpak mask` |
| `ui/config_panel.py` | `ConfigPanel(Gtk.Box)` | Timer, launchers, mintupdate, purge |
| `ui/widgets.py` | `make_log_view()` | Shared log view with Copy/Clear buttons |
| `ui/dashboard.py` (method) | `_on_row_activated` | Double-click → `flatpak info` details dialog |

**Threading**: long operations (`flatpak list`, `update`, `uninstall`) run in a `threading.Thread` and push results back to GTK via `GLib.idle_add`. This avoids freezing the UI.

## Data flows

**Dashboard load**:

    Dashboard.refresh_async()
      -> threading.Thread(_worker)
        -> flatpak.find_orphans()
          -> subprocess.run("flatpak list --app ...")
          -> subprocess.run("flatpak list --runtime ...")
          -> subprocess.run("flatpak list --app --columns=runtime")
          -> subprocess.run("flatpak info --show-extensions <app>") for each app
          -> subprocess.run("flatpak mask")
        -> returns Usage
      -> GLib.idle_add(_render, usage)
        -> store.clear()
        -> fills the TreeStore

**Purge**:

    PurgePanel._on_purge_clicked()
      -> confirmation dialog
      -> threading.Thread(_worker_purge)
        -> subprocess.Popen("flatpak uninstall --unused -y")
        -> read stdout line by line -> GLib.idle_add(_log, line)
      -> refresh_async() at the end

## Design decisions

**Why `flatpak uninstall --unused` and not `flatpak uninstall <ref>`?**
`--unused` lets flatpak decide what is truly unused. It is the only method that avoids breaking hidden dependencies. The orphan list is only an **estimate** for display.

**Why keep SDKs by default?**
A SDK (`org.*.Sdk`) is a development tool, never referenced by an app. Without the `keep_dev_tools` filter, it would appear as an orphan. The filter avoids proposing to purge tools needed for development.

**Why `flatpak mask` and not a custom list in the config?**
`flatpak mask` is official, portable, and also prevents updates. A custom list in the config would not have that effect. It is the user who explicitly decides to protect a runtime.

**Why Python + PyGObject rather than Go + gotk3?**
`gotk3` is poorly maintained (broken versions, unstable API). PyGObject is the official binding maintained by the GNOME project. Switching to Python eliminated a whole class of compilation problems.

## Tests

The current CI (`ci.yaml`) does a **smoke test**: it verifies that each Python module imports without error on Ubuntu 24.04 with the system Python. It is not exhaustive, but it ensures that the code compiles and that dependencies are correctly declared.

It also runs `python3 -m flattrim.i18n` to verify that the EN and FR translation dictionaries have the same set of keys.

**Unit tests to add** (backlog):
- `parse_size()` with different locales and units.
- `find_orphans()` with mocked datasets.
- `_is_auth_cancelled()` with different flatpak outputs.
