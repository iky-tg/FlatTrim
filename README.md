# FlatTrim

[![CI](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml/badge.svg)](https://github.com/iky-tg/FlatTrim/actions/workflows/ci.yaml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![GTK3](https://img.shields.io/badge/GTK-3.24-green.svg)](https://www.gtk.org/)
[![Platform](https://img.shields.io/badge/platform-Linux-lightgrey.svg)]()

> 🌐 **Language / Langue** : English | [Français](README.fr.md)

**Understand and protect your Flatpaks, and recover disk space.**

FlatTrim is a lightweight GTK3 application that shows what each Flatpak runtime is for, which apps use it and how much space it takes.

## Why FlatTrim?

Some systems already remove unused runtimes: Linux Mint does it at login or every day, depending on the version of its Update Manager. But that cleanup is silent and does not see everything. FlatTrim lets you:

- **Understand**: see which apps use each runtime, and what was removed recently, by any tool.
- **Protect**: pin a runtime that the system would remove without asking, such as an SDK.
- **Recover space**: spot pinned runtimes that seem unused, such as an old graphics driver. The automatic cleanup never touches them. Find the data left by uninstalled apps too.
- **Choose**: decide what to update and what to remove, row by row.

## Screenshots

*The apps and sizes shown are examples.*

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Purge
![Purge](docs/screenshots/purge.png)

### Forgotten data
![Data](docs/screenshots/data.png)

### Protection (pinning)
![Protection](docs/screenshots/protection.png)

### Update
![Update](docs/screenshots/update.png)

### History
![History](docs/screenshots/history.png)

### Configuration
![Configuration](docs/screenshots/config.png)

### Help
![Help](docs/screenshots/help.png)

## Features

- **Dashboard**: hierarchical list of apps and runtimes with size and version. A "Used by" column shows which apps need each runtime or extension. Orphan runtimes are highlighted in red. Double-click on a row to see `flatpak info` details.
- **Update**: "Check for updates" button, list with checkboxes, "Update selected" button, "Update all" button, and "Refresh metadata" button (`flatpak update --appstream`). Real-time log.
- **Safe purge**: list of orphan runtimes with checkboxes. The list is the one Flatpak itself considers unused, and only the checked rows are removed. The tab also lists recent removals made by any tool.
- **Forgotten data**: lists the folders that uninstalled apps left in `~/.var/app`, with their size and the date of their last change. Nothing is checked in advance, and the checked folders go to the trash: you can restore them.
- **Protection**: protect runtimes from the purge with `flatpak pin`. For each one, choose whether it is still updated or frozen at its version with `flatpak mask`. The tab shows which apps use each runtime and reports pinned runtimes that seem unused. You can add a note to a pinned runtime to remember why you keep it. Useful for runtimes needed by apps installed outside Flatpak (e.g. via APT).
- **Search**: filter by name in these five tabs and in the history (Ctrl+F). Rows hidden by the filter are not part of the selection.
- **History**: a tab keeps installs, updates and removals made by any tool, even after the system log has forgotten them, with the space freed when it is known. It can also be recorded once a day when the window is closed (in Configuration).
- **Automation**: generates a systemd user timer to update Flatpak at your chosen frequency (daily, weekly, monthly). The date of the next update is shown. See [Automatic updates](#automatic-updates).
- **Notifications**: once a day, even when the window is closed, tells you when a pinned runtime seems unused or when updates are available. It can also tell you when an update ends, automatic or not, with what changed or the error. A click opens the right tab. Enable them in Configuration.<br>
  ![FlatTrim notification, in French: one Flatpak update is available](docs/screenshots/fr/notification.png)
- **System integration**: install/uninstall launchers (application menu and desktop). On Linux Mint, can disable Flatpak update handling in the Update Manager and restart it. See [With the Linux Mint Update Manager](#with-the-linux-mint-update-manager).
- **Configuration**: YAML file in `~/.config/flattrim/flattrim.yaml`.
- **Help**: a tab explains the useful words and what each tab does.
- **Bilingual UI**: English / French, auto-detected from system locale (with manual override in Configuration).

## Installation

### .deb package (Linux Mint 22, Ubuntu 24.04 and later)

Download the `.deb` file from the [Releases](https://github.com/iky-tg/FlatTrim/releases) page, then open it, or run in the download folder:

    sudo apt install ./flattrim_*_all.deb

FlatTrim then appears in the applications menu. To remove it: `sudo apt remove flattrim`.

If you already used FlatTrim from source, uncheck its launchers in the **Configuration** tab first: otherwise the menu would keep opening the old version.

### From source

FlatTrim requires Python 3.12, GTK3 and PyGObject. On Debian/Ubuntu/Mint:

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-yaml

On Fedora:

    sudo dnf install python3-gobject gtk3 python3-pyyaml

On Arch Linux:

    sudo pacman -S python-gobject gtk3 python-yaml

Then:

    git clone https://github.com/iky-tg/FlatTrim.git
    cd FlatTrim
    python3 run.py

To install the launcher in the menu: open the **Configuration** tab and check **"Install launcher in applications menu"**.

## Usage

1. **Dashboard**: click "Refresh" to scan your Flatpaks. Double-click a row for details.
2. **Update**: click "Check for updates", select the ones you want, then "Update selected" (or "Update all"). Use "Refresh metadata" if an expected update does not show up.
3. **Purge**: check the orphans to remove, then click "Purge selection". You can verify the total first.
4. **Data**: look at what uninstalled apps left behind, and move what you no longer need to the trash.
5. **Protection**: see which apps use each runtime, and choose its protection: "never purged", "never purged nor updated" or "not protected".
6. **History**: look up what was installed, updated or removed, and when.
7. **Configuration**: enable automatic updates and notifications, install launchers, adjust purge preferences, change the interface language (Auto / Français / English — restart required).
8. **Help**: find these explanations inside the application.

## Automatic updates

Nothing is automatic until you ask for it. To turn it on, check **"Enable automatic update (systemd timer)"** in the **Configuration** tab.

| Setting | Effect |
|---|---|
| Frequency: daily | every day at the chosen hour |
| Frequency: weekly | every Monday |
| Frequency: monthly | on the 1st of each month |
| Hour | from 0 to 23: 3 means 3 a.m., 12 means noon |

- **What is updated**: all Flatpak apps and runtimes, except the runtimes set to "never purged nor updated".
- **FlatTrim can stay closed**: systemd, already part of your system, starts the update. You need to be logged in.
- **Computer off, asleep or logged out at the chosen hour**: the missed update runs the next time you log in or when the computer wakes up. If your computer is off at night, choose an hour when you use it.
- **No network yet**, for example if the Wi-Fi is not connected: the update waits for it. If you log out before that, it is put off to the next date.
- **Next date**: it is shown below the settings, for example "Next update: Monday, January 4 at 12:00".
- **After a pause**: if you check the box again and a date went by in the meantime, the missed update may start right away.
- **Result**: check "Tell me when an update ends, with its result" to get a notification when something changed or failed. The **History** tab keeps a record too.

## With the Linux Mint Update Manager

Linux Mint has its own Update Manager, `mintupdate`, which also handles Flatpaks. **Both can work together**: they use the same Flatpak, so what one has updated is no longer to be done by the other, and the protections chosen in FlatTrim apply to both.

A single automatic update is enough though, and easier to follow:

| You want | FlatTrim timer | "Let mintupdate handle Flatpak updates" |
|---|---|---|
| Not to think about it, with FlatTrim | checked | unchecked |
| Not to think about it, with Mint | unchecked | checked |
| To approve each update in FlatTrim | unchecked | unchecked |

Both boxes are in the **Configuration** tab. Good to know:

- **The mintupdate box sets two things at once**: showing Flatpak updates in Mint and installing them automatically. To have Mint show them without installing them by itself, use the preferences of `mintupdate`, where the two settings are separate.
- **mintupdate only reads the display setting when it starts**: use the "Restart mintupdate" button to apply the change now.
- **Mint may still show an update that FlatTrim already did**, until it refreshes its list.
- **FlatTrim notifications only cover its own updates.** The history also keeps those made by Mint.
- **Mint also removes unused runtimes**, without asking: each time you log in, or every day with recent versions of `mintupdate` if its automatic updates (Flatpaks or Cinnamon spices) are on. To keep a runtime, pin it in the **Protection** tab.

## Project structure

    FlatTrim/
    ├── flattrim/
    │   ├── flatpak.py       # flatpak list parsing, orphan detection, pinning
    │   ├── config.py        # YAML config file
    │   ├── distro.py        # distribution detection, Mint integration
    │   ├── mintupdate.py    # Mint Update Manager restart
    │   ├── notify.py        # Daily check and notifications
    │   ├── updater.py       # Runs an update and returns its result
    │   ├── history.py       # Operation history (SQLite)
    │   ├── leftovers.py     # Data left by uninstalled apps
    │   ├── notes.py         # Notes on pinned runtimes
    │   ├── launcher.py      # .desktop file creation
    │   ├── timer.py         # systemd timer
    │   └── ui/
    │       ├── app.py       # main window
    │       ├── dashboard.py # Dashboard tab
    │       ├── update.py    # Update tab
    │       ├── purge.py     # Purge tab
    │       ├── leftovers.py # Data tab
    │       ├── pins.py      # Protection tab
    │       ├── history.py   # History tab
    │       ├── config_panel.py # Configuration tab
    │       ├── help.py      # Help tab
    │       └── widgets.py   # shared widgets (log view, etc.)
    ├── packaging/           # .deb package
    ├── run.py               # entry point
    ├── requirements.txt
    └── README.md

## Documentation

- [Project context (CONTEXT.md)](CONTEXT.md) — entry point to understand FlatTrim in 2 minutes.
- [Architecture and technical decisions](docs/architecture.md) — details on modules, flows, and the "why" behind choices.
- French versions: [CONTEXT.fr.md](CONTEXT.fr.md), [docs/architecture.fr.md](docs/architecture.fr.md), [README.fr.md](README.fr.md).

## License

MIT. See `LICENSE`.
