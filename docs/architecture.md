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
- `find_orphans(keep_dev_tools=True)` — returns a `Usage` with the orphans offered for purge.
- `list_unused(runtimes)` — runtimes flatpak considers unused, per installation and architecture.
- `uninstall_commands(refs)` — commands that remove exactly those refs.
- `protect(ref)` / `unprotect(ref)` — `flatpak pin` (purge) + `flatpak mask` (updates).
- `allow_updates(ref)` — pinned but not masked: never purged, still updated.
- `list_protection(runtimes)` — "full" (pinned and masked), "purge" (pinned only, which flatpak also does itself for explicitly installed runtimes), "mask" (masked only, so a cleanup can still remove it) or none.
- `list_usage(runtimes)` — apps that use each runtime: their runtime, their extensions, and the extensions of those. Nvidia runtimes that do not match the loaded driver are ignored.
- `list_unused_pins()` — pinned runtimes that seem unused.
- `list_updates()` — available updates without the masked refs, and the error if the check failed.
- `list_history()` — operations still in the system log, by any tool, from `flatpak history`.

**Orphan detection**:

    unused  = list printed by `flatpak uninstall --unused` (no -y, no stdin: nothing is removed)
    orphans = unused - masked refs - SDKs (if keep_dev_tools)

**Cancellation handling**: `_is_auth_cancelled()` detects messages like "cancelled", "authentication failed", etc., and raises `AuthCancelled` instead of `RuntimeError`.

### `config.py`

Dataclasses `Config`, `AutoUpdate`, `Purge`, `Notifications`, `History` serialized to YAML in `~/.config/flattrim/flattrim.yaml`.

### `distro.py`

Detection via `/etc/os-release`. Mint integration: read/write `com.linuxmint.updates show-flatpak-updates` and `auto-update-flatpaks` via `gsettings`.

`mint_purge_schedule()` detects when mintupdate runs `flatpak uninstall --unused -y`: at each login (`"login"`, in `/usr/bin/mintupdate-launcher`), or every day since mintupdate 7.1.6 (`"daily"`, in `session_automatic_upgrades.py`). `mint_purge_active()` also reads the settings: the daily purge only runs if Flatpaks or Cinnamon spices are updated automatically. Orphans can therefore disappear without FlatTrim.

`mintupdate.restart()` stops mintupdate and starts `mintUpdate.py` directly: the launcher would purge first. It refuses if mintupdate is working (session inhibitor, aptkit transaction or `flatpak-update-worker`).

### `launcher.py`

Generates `.desktop` files in `~/.local/share/applications/` (menu) and `~/Bureau/` or `~/Desktop/` (desktop). Includes `StartupWMClass` so the window icon is associated with the launcher.

### `timer.py`

Generates `flattrim-update.service` and `flattrim-update.timer` in `~/.config/systemd/user/`. Activates via `systemctl --user enable --now`. The service calls `flatpak update` directly, or `run.py --update` if `notifications.update_result` is enabled. It first waits for a default route, because a user service cannot depend on `network-online.target`; `refresh()` upgrades a service written by an older version when FlatTrim opens. `next_run()` asks systemd for the date of the next update, shown in the Configuration tab.

`flattrim-notify.service` and `flattrim-notify.timer` run `run.py --check` once a day. `KillMode=process` lets the window opened by a click outlive the service.

### `notify.py`

`check()` looks for unused pinned runtimes and available updates, and only returns what was not reported yet (state in `~/.local/state/flattrim/notified.json`). `Notifier` talks to `org.freedesktop.Notifications` through Gio, without GTK or libnotify. A click only reaches a living process, so `run_check()` waits up to 6 hours, then starts `run.py --tab <tab>`. If FlatTrim is already open, that second launch asks it, with the `show-tab` action, to come to the front.

`run_update()` is the automatic update: it retries up to 3 times, 10 minutes apart, then reports what changed or the error. It says nothing if there was nothing to update.

### `updater.py`

`run()` runs an update for the Update tab and `run.py --update`. What changed is found by comparing the installed commits before and after, not by reading flatpak's output. When a remote cannot be reached, `flatpak update` only prints a warning and returns 0: in that case `flatpak.list_updates()` tells whether it is a real failure.

### `history.py`

`flatpak history` reads the system log, which drops its oldest entries. `sync()` copies installs, updates and removals into `~/.local/state/flattrim/history.db` (SQLite). Dates are stored in UTC, so the same operation is never recorded twice. `sync()` also stores the size of each installed ref: flatpak no longer knows it after a removal, and this is how the freed space is found. It runs when the window opens, when the History tab is shown, after a purge, and in `run.py --check` if `history.daily` is enabled.

### `leftovers.py`

`find()` lists the folders of `~/.var/app` whose name matches no installed ref, in any installation. Symbolic links are skipped: flatpak leaves one when an app is renamed. Sizes are the space used on disk. The uninstall date comes from the history, when known. `trash()` checks again that the app is not installed, then uses the trash (Gio); there is no fallback to deletion.

### `notes.py`

Notes on pinned runtimes, in `~/.config/flattrim/notes.yaml`, one per installation and ref. They are not in `flattrim.yaml` because the Configuration tab rewrites that file as a whole. Unpinning hides a note without deleting it.

## UI layer

Each tab is a subclass of `Gtk.Box`:

| File | Class | Role |
|---|---|---|
| `ui/app.py` | `FlatTrimApp(Gtk.Application)` | Main window, 8-tab Notebook |
| `ui/dashboard.py` | `Dashboard(Gtk.Box)` | Hierarchical TreeView of apps/runtimes |
| `ui/update.py` | `UpdatePanel(Gtk.Box)` | Update list with checkboxes + real-time log |
| `ui/purge.py` | `PurgePanel(Gtk.Box)` | Orphan list with checkboxes |
| `ui/leftovers.py` | `LeftoversPanel(Gtk.Box)` | Data of uninstalled apps, moved to the trash on request |
| `ui/pins.py` | `PinsPanel(Gtk.Box)` | Protection via `flatpak pin` and `flatpak mask` |
| `ui/history.py` | `HistoryPanel(Gtk.Box)` | Recorded operations, filtered by name and type |
| `ui/config_panel.py` | `ConfigPanel(Gtk.Box)` | Timer, launchers, mintupdate, purge |
| `ui/help.py` | `HelpPanel(Gtk.Box)` | Static help text, one section per tab |
| `ui/widgets.py` | `make_log_view()` | Shared log view with Copy/Clear buttons |
| `ui/widgets.py` | `SearchEntry`, `filter_listbox()` | Name filter shared by six tabs; a hidden row is never part of the selection |
| `ui/dashboard.py` (method) | `_on_row_activated` | Double-click → `flatpak info` details dialog |

**Threading**: long operations (`flatpak list`, `update`, `uninstall`) run in a `threading.Thread` and push results back to GTK via `GLib.idle_add`. This avoids freezing the UI.

## Data flows

**Dashboard load**:

    Dashboard.refresh_async()
      -> threading.Thread(_worker)
        -> flatpak.find_orphans()
          -> subprocess.run("flatpak list --app ...")
          -> subprocess.run("flatpak list --runtime ...")
          -> subprocess.run("flatpak mask")
          -> subprocess.run("flatpak uninstall --unused") without -y: list only
        -> returns Usage
      -> GLib.idle_add(_render, usage)
        -> store.clear()
        -> fills the TreeStore
      -> flatpak.list_usage(): slower, one `flatpak info` per app and per used runtime
      -> GLib.idle_add(_show_usage, ...): fills the "Used by" column

**Purge**:

    PurgePanel._on_purge_clicked()
      -> confirmation dialog
      -> threading.Thread(_worker_purge)
        -> flatpak.find_orphans() again: drop refs that are no longer unused
        -> subprocess.Popen("flatpak uninstall -y --no-related <checked refs>")
        -> read stdout line by line -> GLib.idle_add(_log, line)
      -> refresh_async() at the end

## Design decisions

**Why not `flatpak uninstall --unused -y`?**
It removes everything flatpak considers unused, whatever the user checked. FlatTrim still lets flatpak decide what is unused, but only removes the checked refs. `--no-related` keeps unchecked extensions.

**Why keep SDKs by default?**
A SDK (`org.*.Sdk`) is a development tool, never referenced by an app. Without the `keep_dev_tools` filter, it would appear as an orphan. The filter avoids proposing to purge tools needed for development.

**Why both `flatpak pin` and `flatpak mask`?**
`pin` prevents `--unused` from removing a runtime, and `mask` prevents updates. Neither does the other's job, so the user chooses for each runtime: `pin` alone keeps the security fixes, both freeze the version. Both are official, so the protection also applies outside FlatTrim.

**Why Python + PyGObject rather than Go + gotk3?**
`gotk3` is poorly maintained (broken versions, unstable API). PyGObject is the official binding maintained by the GNOME project. Switching to Python eliminated a whole class of compilation problems.

## Tests

The current CI (`ci.yaml`) does a **smoke test**: it verifies that each Python module imports without error on Ubuntu 24.04 with the system Python. It is not exhaustive, but it ensures that the code compiles and that dependencies are correctly declared.

It also runs `python3 -m flattrim.i18n` to verify that the EN and FR translation dictionaries have the same set of keys.

Unit tests are in `tests/`: `test_flatpak.py` (business layer, with recorded flatpak output), `test_config.py` (settings file), `test_notify.py` (what is reported and when), `test_updater.py` (result of an update), `test_history.py` (what is kept), `test_leftovers.py` (forgotten data, in a temporary home), `test_notes.py` (notes file) and `test_ui.py` (panels, needs a display):

    xvfb-run -a python3 -m unittest discover -s tests -t .

**Unit tests to add** (backlog): `_is_auth_cancelled()`.
