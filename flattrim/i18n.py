"""Internationalisation (i18n) pour FlatTrim.

Système simple basé sur un dictionnaire Python. La langue courante est
déterminée par (par ordre de priorité) :
1. Le champ `language` de la config (si != "auto")
2. La variable d'environnement LANG / LC_ALL (si elle commence par "fr" ou "en")
3. Fallback sur "en"

Usage :
    from flattrim.i18n import tr
    label = tr("tab_dashboard")  # -> "Tableau de bord" en FR, "Dashboard" en EN
"""
from __future__ import annotations

import os
import threading

# Langue courante (thread-safe pour le rechargement dynamique)
_current_language: str = "en"
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Dictionnaire de traduction
# ---------------------------------------------------------------------------

_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        # Onglets
        "tab_dashboard": "Dashboard",
        "tab_update": "Update",
        "tab_purge": "Purge",
        "tab_data": "Data",
        "tab_pins": "Protection",
        "tab_history": "History",
        "tab_config": "Configuration",
        "tab_help": "Help",
        # Recherche
        "search_placeholder": "Filter by name (Ctrl+F)",
        "search_no_match": "No name matches this search.",
        # Tailles
        "size_units": "B kB MB GB TB",
        "size_decimal": ".",
        # Onglet Tableau de bord
        "dash_total": "Total flatpaks : {size}",
        "dash_recoverable": "Recoverable (estimate) : {size} — {count} orphans",
        "dash_refresh": "⟳ Refresh",
        "dash_runtimes": "▾ Runtimes / Extensions",
        "dash_apps": "▾ Applications",
        "dash_orphan_suffix": "⚠ {name}  (orphan)",
        "dash_error": "Error : {error}",
        "dash_size": "Size",
        "dash_details_title": "Details",
        "dash_details_version": "Version",
        "dash_details_arch": "Architecture",
        "dash_details_branch": "Branch",
        "dash_details_size": "Size",
        "dash_details_kind": "Kind",
        "dash_details_kind_app": "Application",
        "dash_details_kind_runtime": "Runtime",
        "dash_details_used_by": "Used by",
        "dash_details_used_by_none": "No application uses this runtime.",
        "dash_details_used_by_list": "{count} application(s)",
        "dash_details_ref": "Reference",
        "dash_version": "Version",
        "dash_arch": "Arch",
        "dash_used_by": "Used by",
        "dash_used_by_searching": "Searching…",
        "dash_used_by_none": "No application",
        "dash_used_by_dev_tool": "No application (used to build apps)",
        "dash_used_by_unknown": "Unknown (error)",
        # Onglet Mise à jour
        "upd_title": "Flatpak updates",
        "upd_check": "Check for updates",
        "upd_update_all": "Update all",
        "upd_update_selected": "Update selected",
        "upd_select_all": "Check all",
        "upd_select_none": "Uncheck all",
        "upd_status_ready": "Ready",
        "upd_status_checking": "Checking…",
        "upd_status_updating": "Updating…",
        "upd_status_up_to_date": "Up to date",
        "upd_status_available": "{count} update(s) available",
        "upd_status_error": "Error (code {code})",
        "upd_status_check_failed": "Check failed (see log)",
        "upd_no_updates": "No updates available.",
        "upd_frame_title": "Available updates",
        "upd_refresh_meta": "⟳ Refresh metadata",
        "upd_log_appstream": "→ flatpak update --appstream",
        "upd_log_remote_ls": "→ flatpak remote-ls --updates",
        "upd_log_update_cmd": "→ flatpak update -y {refs}",
        "upd_log_update_all_cmd": "→ flatpak update -y --noninteractive",
        "upd_log_done": "✓ Update complete.",
        "upd_log_failed": "✗ Failed: {error}",
        # Onglet Purge
        "purge_title": "Purge orphan runtimes",
        "purge_explanation": "Orphan runtimes are not referenced by any installed application. You can select them to remove them. To protect a specific runtime, use the 'Protection' tab.",
        "purge_frame_title": "Detected orphan runtimes",
        "purge_no_orphans": "No orphans detected.",
        "purge_selection": "Selection : {count} runtime(s) — {size}",
        "purge_select_all": "Check all",
        "purge_select_none": "Uncheck all",
        "purge_button": "Purge selection",
        "purge_confirm_title": "Confirm purge",
        "purge_confirm_text": "{count} runtime(s) will be removed.\nOnly the checked rows will be removed.",
        "purge_log_start": "→ Purge requested ({count} ref(s) checked)…",
        "purge_log_done": "✓ Purge complete.",
        "purge_log_failed": "✗ Purge incomplete (see above).",
        "purge_log_skipped": "Skipped, no longer unused: {ref}",
        "purge_removals_title": "Recent removals",
        "purge_removals_hint": "Apps and runtimes removed by any tool, not only FlatTrim.",
        "purge_removals_mint_login": "The Linux Mint Update Manager removes unused runtimes each time you log in: an orphan can therefore disappear by itself.",
        "purge_removals_mint_daily": "With its automatic updates enabled, the Linux Mint Update Manager removes unused runtimes every day: an orphan can therefore disappear by itself.",
        "purge_removals_pin": "Pinning a runtime in the Protection tab usually prevents this, except for an extension removed along with its runtime.",
        "purge_removals_none": "Nothing was removed.",
        "purge_removals_since": "The available history starts on {date}.",
        "purge_removals_unavailable": "The Flatpak history cannot be read on this system.",
        "purge_removals_date": "%Y-%m-%d %H:%M",
        # Onglet Données
        "data_title": "Data left by uninstalled apps",
        "data_explanation": "Uninstalling an app usually keeps its settings and files, in ~/.var/app. These folders belong to no installed app. They may hold documents, saved games or accounts: open a folder to check before removing it. An app that you build or run without installing it can also appear here.",
        "data_searching": "Searching…",
        "data_none": "No forgotten data: every folder belongs to an installed app.",
        "data_error": "The folders could not be checked: {error}",
        "data_modified": "last changed on {date}",
        "data_removed": "uninstalled on {date}",
        "data_date": "%Y-%m-%d",
        "data_open": "Open folder",
        "data_trash": "Move to trash",
        "data_cancel": "Cancel",
        "data_selection": "Selection : {count} of {total} folder(s) — {size} of {total_size}",
        "data_confirm_title": "Move {count} folder(s) to the trash? ({size})",
        "data_confirm_more": "and {count} more",
        "data_confirm_text": "The settings and files of these apps will leave their place. You can restore them until you empty the trash.",
        "data_trashed": "{count} folder(s) moved to the trash. The space will be freed when you empty it.",
        "data_skipped": "Kept, the app is installed again: {name}",
        "data_trash_failed": "Kept, could not be moved to the trash: {name} ({error})",
        # Onglet Protection
        "pins_title": "Runtime protection",
        "pins_refresh": "⟳ Refresh",
        "pins_explanation": "A pinned runtime (🔒) is never removed by a cleanup. For each one, choose whether it still receives its updates. Prefer “never purged”: without updates, a runtime no longer gets security fixes either. Pin the runtimes that are not detected as used by FlatTrim but are necessary for applications installed outside Flatpak (e.g. via APT).",
        "pins_frame_title": "Installed runtimes",
        "pins_no_runtimes": "No runtime installed.",
        "pins_btn_pin": "📌 Pin ▾",
        "pins_btn_pinned": "🔒 Pinned ▾",
        "pins_tooltip_level": "Choose the protection of this runtime",
        "pins_level_none": "not protected",
        "pins_level_purge": "never purged",
        "pins_level_full": "never purged nor updated",
        "pins_purge_only": "never purged, still updated",
        "pins_mask_only": "no longer updated, but can be purged",
        "pins_note_add": "Add a note",
        "pins_note_edit": "Edit note",
        "pins_note_tooltip": "Remember why this runtime is pinned",
        "pins_note_placeholder": "For example: used to build my app",
        "pins_note_save": "Save",
        "pins_usage_searching": "Looking for apps that use it…",
        "pins_used_by": "Used by: {apps}",
        "pins_used_by_more": "{apps} and {count} more",
        "pins_no_app": "Not used by any installed Flatpak app",
        "pins_dev_tool": "Development tool: only used to build apps",
        "pins_seems_unused": "⚠ Seems unused, but pinned",
        "pins_unused_summary": "⚠ {count} pinned runtime(s) seem unused — {size}. Unpin them if you no longer need them: they will then be offered in the Purge tab.",
        "pins_log_purge": "🔒 Never purged, still updated: {ref}",
        "pins_log_full": "🔒 Never purged nor updated: {ref}",
        "pins_log_unpinned": "🔓 Protection removed : {ref}",
        "pins_log_cancel": "Cancelled.",
        # Onglet Historique
        "hist_title": "Flatpak operations",
        "hist_explanation": "Installs, updates and removals made by any tool, not only FlatTrim. The system log forgets them after a while; FlatTrim keeps them.",
        "hist_all": "All operations",
        "hist_install": "Install",
        "hist_update": "Update",
        "hist_remove": "Removal",
        "hist_only_install": "Installs",
        "hist_only_update": "Updates",
        "hist_only_remove": "Removals",
        "hist_col_date": "Date",
        "hist_col_kind": "Operation",
        "hist_col_ref": "Application / Runtime",
        "hist_col_size": "Space freed",
        "hist_summary": "{count} operation(s) shown",
        "hist_freed": "about {size} freed",
        "hist_since": "history starts on {date}",
        "hist_empty": "No operation recorded yet.",
        "hist_no_match": "No operation matches these filters.",
        "hist_error": "The history could not be updated: {error}",
        # Onglet Configuration
        "cfg_title_autoupdate": "Automatic update",
        "cfg_check_autoupdate": "Enable automatic update (systemd timer)",
        "cfg_frequency": "Frequency :",
        "cfg_daily": "Daily",
        "cfg_weekly": "Weekly (on Monday)",
        "cfg_monthly": "Monthly (on the 1st)",
        "cfg_hour": "Hour :",
        "cfg_timer_disabled": "No update scheduled",
        "cfg_timer_next": "Next update: {weekday}, {month} {day} at {hour}:00",
        "cfg_timer_running": "Update in progress…",
        "cfg_timer_waiting": "Update waiting for the network…",
        "cfg_timer_inactive": "The schedule is not running: uncheck then check the box above.",
        "cfg_weekdays": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday",
        "cfg_months": "January February March April May June July August September October November December",
        "cfg_first_day": "1",
        "cfg_autoupdate_hint": "Works even when FlatTrim is closed. If the computer is off or asleep at the chosen time, the update runs the next time you log in or when it wakes up.",
        "cfg_timer_error": "Timer : error ({error})",
        "cfg_notify_title": "Notifications",
        "cfg_check_notify_pins": "Tell me when a pinned runtime seems unused",
        "cfg_check_notify_updates": "Tell me when updates are available",
        "cfg_check_notify_result": "Tell me when an update ends, with its result",
        "cfg_check_notify_result_tooltip": "After every automatic update that changed something or failed, and after an update started here if you moved to another window",
        "cfg_notify_hint": "Checked once a day, even when FlatTrim is closed. The same thing is only reported once.",
        "cfg_notify_now": "Check now",
        "cfg_notify_now_tooltip": "Shows everything there is to report, even if already reported",
        "cfg_history_title": "History",
        "cfg_check_history": "Also record operations when FlatTrim is closed",
        "cfg_history_hint": "Once a day. Otherwise, operations are only recorded when FlatTrim is open, and those the system log has already forgotten are lost.",
        "cfg_purge_title": "Purge",
        "cfg_check_keep_dev": "Never propose SDKs (org.*.Sdk) for purge",
        "cfg_mint_title": "Update Manager",
        "cfg_check_mint": "Let mintupdate handle Flatpak updates",
        "cfg_mint_hint": "If checked, mintupdate shows Flatpak updates and installs them automatically. If unchecked, only FlatTrim updates Flatpaks (via the button or the timer).",
        "cfg_mint_purge_login": "Checked or not, mintupdate removes unused runtimes each time you log in.",
        "cfg_mint_purge_daily": "mintupdate also removes unused runtimes every day when it updates Flatpaks or Cinnamon spices automatically.",
        "cfg_mint_restart": "Restart mintupdate",
        "cfg_mint_restart_tooltip": "mintupdate only reads this option when it starts",
        "cfg_flash_mint_restarted": "mintupdate restarted.",
        "cfg_flash_mint_not_running": "mintupdate is not running: it will read the option next time it starts.",
        "cfg_flash_mint_busy": "mintupdate is checking for or installing updates. Try again when it is done.",
        "cfg_mint_other_distro": "On this distribution, there is no centralized Flatpak update manager. If you use GNOME Software or KDE Discover, check their settings manually.",
        "cfg_launchers_title": "Launchers",
        "cfg_check_menu": "Install launcher in applications menu",
        "cfg_check_desktop": "Install launcher on desktop",
        "cfg_menu_packaged": "The installed package already adds FlatTrim to the menu",
        "cfg_language_title": "Language",
        "cfg_language_label": "Interface language :",
        "cfg_language_auto": "Auto (system)",
        "cfg_language_fr": "Français",
        "cfg_language_en": "English",
        "cfg_credits_title": "Credits",
        "cfg_credits_author": "Created by <b>iky_tg</b>. Code written with the help of Claude (Anthropic).",
        "cfg_credits_license": "MIT License: free to use, modify and share, provided you keep the author and license notice.",
        "cfg_flash_timer_updated": "Timer updated.",
        "cfg_flash_timer_disabled": "Timer disabled.",
        "cfg_flash_timer_error": "Systemd error : {error}",
        "cfg_flash_error": "Error : {error}",
        "cfg_flash_schedule_updated": "Schedule updated.",
        "cfg_flash_pref_saved": "Preference saved.",
        "cfg_flash_launcher_installed": "Launcher installed : {path}",
        "cfg_flash_launcher_menu_removed": "Menu launcher removed.",
        "cfg_flash_launcher_desktop_created": "Launcher created on desktop : {path}",
        "cfg_flash_launcher_desktop_removed": "Desktop launcher removed.",
        "cfg_flash_mint_enabled": "Flatpak handling in mintupdate : enabled. Restart mintupdate to apply it now.",
        "cfg_flash_mint_disabled": "Flatpak handling in mintupdate : disabled. Restart mintupdate to apply it now.",
        "cfg_flash_mint_error": "Unable to modify mintupdate setting.",
        "cfg_flash_language_changed": "Language changed. Restart to apply fully.",
        # Onglet Aide
        "help_intro": "FlatTrim helps you understand and protect your Flatpaks: what each runtime is for, what takes up space, what can be removed and what must be kept.",
        "help_words_title": "Useful words",
        "help_words": (
            "• Runtime: a shared base that apps need to run. Several apps can use the same one.\n"
            "• Orphan: a runtime that Flatpak considers unused. It can be removed.\n"
            "• Pinned: a runtime that Flatpak keeps even if nothing uses it. Flatpak pins by itself the runtimes you install explicitly."
        ),
        "help_search_title": "Finding a row",
        "help_search": "In the Dashboard, Update, Purge, Data, Protection and History tabs, type part of a name to filter the list (Ctrl+F goes to the field, Esc clears it). In Purge, Data and Update, the selection only covers the rows shown: a row hidden by the filter is never removed, moved to the trash or updated.",
        "help_space_title": "Where to find space to recover",
        "help_space": "Automatic cleanups only remove orphans. A pinned runtime is never one of them, even if nothing uses it any more: an old graphics driver can stay for months. The Protection tab reports these pinned runtimes that seem unused. Unpin them if you no longer need them, then remove them in the Purge tab. Uninstalled apps also leave their data behind: the Data tab lists it.",
        "help_dashboard": (
            "• Lists your apps and runtimes, with their size and version. Orphans are shown in red.\n"
            "• “Used by” shows which apps need each runtime or extension. Hover over a row to see them all.\n"
            "• Double-click a row to see its details."
        ),
        "help_update": (
            "• “Check for updates” lists what is available. Check what you want, then “Update selected”, or use “Update all”.\n"
            "• “Refresh metadata” downloads the information about available apps again. Use it if an expected update does not show up."
        ),
        "help_purge": (
            "• Lists the orphans. Only the checked rows are removed, after confirmation.\n"
            "• “Recent removals” shows what was removed and when, by any tool."
        ),
        "help_data": (
            "• Lists the folders left by apps that are no longer installed, with the space they take. It is not the apps themselves but your settings and files: check before removing anything.\n"
            "• Nothing is checked in advance. The checked folders go to the trash after confirmation, so you can restore them. The space is freed when you empty the trash.\n"
            "• If you may install an app again, keep its folder: it will find its settings there."
        ),
        "help_pins": (
            "• Shows which apps use each runtime.\n"
            "• “Pin” opens a choice. “Never purged” keeps the runtime and still updates it. “Never purged nor updated” also freezes its version, so it no longer gets security fixes: keep this for the cases that need it. “Not protected” removes the pin.\n"
            "• Flatpak pins by itself the runtimes you install explicitly: they show as “never purged, still updated”. FlatTrim reports those that seem unused, even if you pinned them yourself.\n"
            "• “Add a note” on a pinned runtime helps you remember why you keep it. The search also looks in the notes. If you unpin the runtime, its note is hidden, and comes back if you pin it again."
        ),
        "help_history": (
            "• Lists installs, updates and removals, by any tool, even those the system log has forgotten.\n"
            "• Filter by name or by type of operation. “Space freed” is an estimate, known only for what FlatTrim saw installed before the removal.\n"
            "• To miss nothing, enable the daily recording in the Configuration tab."
        ),
        "help_config": (
            "• Automatic update: updates your Flatpaks every day, every Monday or on the 1st of the month, at the chosen hour.\n"
            "• Notifications: once a day, tells you when a pinned runtime seems unused or when updates are available. FlatTrim can also tell you when an update ends, with its result. Click the notification to open the right tab.\n"
            "• SDKs: these development tools are not offered for purge, unless you uncheck the option.\n"
            "• Update Manager: on Linux Mint, chooses whether it also handles Flatpak updates. Restart it to apply the change now.\n"
            "• Launchers and language: adds FlatTrim to the menu or the desktop, and changes the interface language after a restart."
        ),
        "help_license": "MIT License",
        # Notifications
        "notify_pins_title": "Pinned runtimes that seem unused: {count}",
        "notify_pins_body": "{names} ({size}). If you no longer need them, unpin them in FlatTrim.",
        "notify_updates_title": "Flatpak updates available: {count}",
        "notify_update_done_title": "Flatpak update complete",
        "notify_update_updated": "Updated: {names}",
        "notify_update_installed": "Added: {names}",
        "notify_update_failed_title": "Flatpak update failed",
        "notify_update_partial_title": "Flatpak update incomplete",
        "notify_open": "Open FlatTrim",
        "notify_nothing_title": "Nothing to report",
        "notify_nothing_body": "Notifications work. A notification will appear when there is something new.",
        # Journal (widgets)
        "log_title": "Log",
        "log_copy": "Copy",
        "log_clear": "Clear",
        # Erreurs génériques
        "err_flatpak_list": "flatpak list failed: {error}",
    },
    "fr": {
        # Onglets
        "tab_dashboard": "Tableau de bord",
        "tab_update": "Mise à jour",
        "tab_purge": "Purge",
        "tab_data": "Données",
        "tab_pins": "Protection",
        "tab_history": "Historique",
        "tab_config": "Configuration",
        "tab_help": "Aide",
        # Recherche
        "search_placeholder": "Filtrer par nom (Ctrl+F)",
        "search_no_match": "Aucun nom ne correspond à cette recherche.",
        # Tailles
        "size_units": "o ko Mo Go To",
        "size_decimal": ",",
        # Onglet Tableau de bord
        "dash_total": "Total flatpaks : {size}",
        "dash_recoverable": "Récupérable (estimation) : {size} — {count} orphelins",
        "dash_refresh": "⟳ Rafraîchir",
        "dash_runtimes": "▾ Runtimes / Extensions",
        "dash_apps": "▾ Applications",
        "dash_orphan_suffix": "⚠ {name}  (orphelin)",
        "dash_error": "Erreur : {error}",
        "dash_size": "Taille",
        "dash_details_title": "Détails",
        "dash_details_version": "Version",
        "dash_details_arch": "Architecture",
        "dash_details_branch": "Branche",
        "dash_details_size": "Taille",
        "dash_details_kind": "Type",
        "dash_details_kind_app": "Application",
        "dash_details_kind_runtime": "Runtime",
        "dash_details_used_by": "Utilisé par",
        "dash_details_used_by_none": "Aucune application n'utilise ce runtime.",
        "dash_details_used_by_list": "{count} application(s)",
        "dash_details_ref": "Référence",
        "dash_version": "Version",
        "dash_arch": "Arch",
        "dash_used_by": "Utilisé par",
        "dash_used_by_searching": "Recherche…",
        "dash_used_by_none": "Aucune application",
        "dash_used_by_dev_tool": "Aucune application (sert à compiler)",
        "dash_used_by_unknown": "Inconnu (erreur)",
        # Onglet Mise à jour
        "upd_title": "Mise à jour des flatpaks",
        "upd_check": "Vérifier les mises à jour",
        "upd_update_all": "Tout mettre à jour",
        "upd_update_selected": "Mettre à jour la sélection",
        "upd_select_all": "Tout cocher",
        "upd_select_none": "Tout décocher",
        "upd_status_ready": "Prêt",
        "upd_status_checking": "Vérification…",
        "upd_status_updating": "Mise à jour en cours…",
        "upd_status_up_to_date": "À jour",
        "upd_status_available": "{count} mise(s) à jour disponible(s)",
        "upd_status_error": "Erreur (code {code})",
        "upd_status_check_failed": "Échec de la vérification (voir le journal)",
        "upd_no_updates": "Aucune mise à jour disponible.",
        "upd_frame_title": "Mises à jour disponibles",
        "upd_refresh_meta": "⟳ Rafraîchir les métadonnées",
        "upd_log_appstream": "→ flatpak update --appstream",
        "upd_log_remote_ls": "→ flatpak remote-ls --updates",
        "upd_log_update_cmd": "→ flatpak update -y {refs}",
        "upd_log_update_all_cmd": "→ flatpak update -y --noninteractive",
        "upd_log_done": "✓ Mise à jour terminée.",
        "upd_log_failed": "✗ Échec : {error}",
        # Onglet Purge
        "purge_title": "Purge des runtimes orphelins",
        "purge_explanation": "Les runtimes orphelins ne sont référencés par aucune application installée. Vous pouvez les sélectionner pour les supprimer. Pour protéger un runtime spécifique, utilisez l'onglet « Protection ».",
        "purge_frame_title": "Runtimes orphelins détectés",
        "purge_no_orphans": "Aucun orphelin détecté.",
        "purge_selection": "Sélection : {count} runtime(s) — {size}",
        "purge_select_all": "Tout cocher",
        "purge_select_none": "Tout décocher",
        "purge_button": "Purger la sélection",
        "purge_confirm_title": "Confirmer la purge",
        "purge_confirm_text": "{count} runtime(s) seront supprimés.\nSeules les lignes cochées seront supprimées.",
        "purge_log_start": "→ Purge demandée ({count} ref(s) cochée(s))…",
        "purge_log_done": "✓ Purge terminée.",
        "purge_log_failed": "✗ Purge incomplète (voir ci-dessus).",
        "purge_log_skipped": "Ignoré, n'est plus orphelin : {ref}",
        "purge_removals_title": "Suppressions récentes",
        "purge_removals_hint": "Applications et runtimes supprimés par n'importe quel outil, pas seulement FlatTrim.",
        "purge_removals_mint_login": "Le gestionnaire de mises à jour de Linux Mint supprime les runtimes inutilisés à chaque ouverture de session : un orphelin peut donc disparaître tout seul.",
        "purge_removals_mint_daily": "Quand ses mises à jour automatiques sont activées, le gestionnaire de mises à jour de Linux Mint supprime les runtimes inutilisés chaque jour : un orphelin peut donc disparaître tout seul.",
        "purge_removals_pin": "L'épingler dans l'onglet Protection l'évite en général, sauf pour une extension supprimée avec son runtime.",
        "purge_removals_none": "Aucune suppression.",
        "purge_removals_since": "L'historique disponible commence le {date}.",
        "purge_removals_unavailable": "L'historique de Flatpak n'est pas lisible sur ce système.",
        "purge_removals_date": "%d/%m/%Y %H:%M",
        # Onglet Données
        "data_title": "Données laissées par des applications désinstallées",
        "data_explanation": "Désinstaller une application garde en général ses réglages et ses fichiers, dans ~/.var/app. Ces dossiers n'appartiennent à aucune application installée. Ils peuvent contenir des documents, des parties sauvegardées ou des comptes : ouvrez un dossier pour vérifier avant de le retirer. Une application que vous compilez ou lancez sans l'installer peut aussi apparaître ici.",
        "data_searching": "Recherche en cours…",
        "data_none": "Aucune donnée oubliée : chaque dossier appartient à une application installée.",
        "data_error": "Les dossiers n'ont pas pu être vérifiés : {error}",
        "data_modified": "dernière modification le {date}",
        "data_removed": "désinstallée le {date}",
        "data_date": "%d/%m/%Y",
        "data_open": "Ouvrir le dossier",
        "data_trash": "Mettre à la corbeille",
        "data_cancel": "Annuler",
        "data_selection": "Sélection : {count} dossier(s) sur {total} — {size} sur {total_size}",
        "data_confirm_title": "Mettre {count} dossier(s) à la corbeille ? ({size})",
        "data_confirm_more": "et {count} autre(s)",
        "data_confirm_text": "Les réglages et les fichiers de ces applications quitteront leur place. Vous pourrez les restaurer tant que la corbeille n'est pas vidée.",
        "data_trashed": "{count} dossier(s) mis à la corbeille. La place sera libérée quand vous la viderez.",
        "data_skipped": "Gardé, l'application est de nouveau installée : {name}",
        "data_trash_failed": "Gardé, impossible de le mettre à la corbeille : {name} ({error})",
        # Onglet Protection
        "pins_title": "Protection des runtimes",
        "pins_refresh": "⟳ Rafraîchir",
        "pins_explanation": "Un runtime épinglé (🔒) n'est jamais supprimé par un nettoyage. Pour chacun, choisissez s'il reçoit encore ses mises à jour. Préférez « jamais purgé » : sans mises à jour, un runtime ne reçoit plus non plus de correctifs de sécurité. Épinglez les runtimes qui ne sont pas détectés comme utilisés par FlatTrim mais qui sont nécessaires à des applications installées hors Flatpak (par exemple via APT).",
        "pins_frame_title": "Runtimes installés",
        "pins_no_runtimes": "Aucun runtime installé.",
        "pins_btn_pin": "📌 Épingler ▾",
        "pins_btn_pinned": "🔒 Épinglé ▾",
        "pins_tooltip_level": "Choisir la protection de ce runtime",
        "pins_level_none": "non protégé",
        "pins_level_purge": "jamais purgé",
        "pins_level_full": "jamais purgé ni mis à jour",
        "pins_purge_only": "jamais purgé, mais mis à jour",
        "pins_mask_only": "plus mis à jour, mais peut être purgé",
        "pins_note_add": "Ajouter une note",
        "pins_note_edit": "Modifier la note",
        "pins_note_tooltip": "Pour se rappeler pourquoi ce runtime est épinglé",
        "pins_note_placeholder": "Par exemple : sert à compiler mon application",
        "pins_note_save": "Enregistrer",
        "pins_usage_searching": "Recherche des applications qui l'utilisent…",
        "pins_used_by": "Utilisé par : {apps}",
        "pins_used_by_more": "{apps} et {count} autre(s)",
        "pins_no_app": "Utilisé par aucune application Flatpak installée",
        "pins_dev_tool": "Outil de développement : sert seulement à compiler",
        "pins_seems_unused": "⚠ Semble inutilisé, mais épinglé",
        "pins_unused_summary": "⚠ {count} runtime(s) épinglé(s) semblent inutilisés — {size}. Désépinglez-les si vous n'en avez plus besoin : ils seront alors proposés dans l'onglet Purge.",
        "pins_log_purge": "🔒 Jamais purgé, mais mis à jour : {ref}",
        "pins_log_full": "🔒 Jamais purgé ni mis à jour : {ref}",
        "pins_log_unpinned": "🔓 Protection retirée : {ref}",
        "pins_log_cancel": "Annulation.",
        # Onglet Historique
        "hist_title": "Opérations Flatpak",
        "hist_explanation": "Installations, mises à jour et suppressions faites par n'importe quel outil, pas seulement FlatTrim. Le journal du système finit par les oublier ; FlatTrim les garde.",
        "hist_all": "Toutes les opérations",
        "hist_install": "Installation",
        "hist_update": "Mise à jour",
        "hist_remove": "Suppression",
        "hist_only_install": "Installations",
        "hist_only_update": "Mises à jour",
        "hist_only_remove": "Suppressions",
        "hist_col_date": "Date",
        "hist_col_kind": "Opération",
        "hist_col_ref": "Application / Runtime",
        "hist_col_size": "Place libérée",
        "hist_summary": "{count} opération(s) affichée(s)",
        "hist_freed": "environ {size} libérés",
        "hist_since": "l'historique commence le {date}",
        "hist_empty": "Aucune opération enregistrée pour l'instant.",
        "hist_no_match": "Aucune opération ne correspond à ces filtres.",
        "hist_error": "L'historique n'a pas pu être mis à jour : {error}",
        # Onglet Configuration
        "cfg_title_autoupdate": "Mise à jour automatique",
        "cfg_check_autoupdate": "Activer la mise à jour automatique (timer systemd)",
        "cfg_frequency": "Fréquence :",
        "cfg_daily": "Quotidien",
        "cfg_weekly": "Hebdomadaire (le lundi)",
        "cfg_monthly": "Mensuel (le 1er)",
        "cfg_hour": "Heure :",
        "cfg_timer_disabled": "Aucune mise à jour programmée",
        "cfg_timer_next": "Prochaine mise à jour : {weekday} {day} {month} à {hour} h",
        "cfg_timer_running": "Mise à jour en cours…",
        "cfg_timer_waiting": "Mise à jour en attente du réseau…",
        "cfg_timer_inactive": "La programmation ne tourne pas : décochez puis recochez la case ci-dessus.",
        "cfg_weekdays": "lundi mardi mercredi jeudi vendredi samedi dimanche",
        "cfg_months": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
        "cfg_first_day": "1er",
        "cfg_autoupdate_hint": "Fonctionne même quand FlatTrim est fermé. Si l'ordinateur est éteint ou en veille à l'heure choisie, la mise à jour se fait à la prochaine ouverture de session ou à la sortie de veille.",
        "cfg_timer_error": "Timer : erreur ({error})",
        "cfg_notify_title": "Notifications",
        "cfg_check_notify_pins": "Me prévenir quand un runtime épinglé semble inutilisé",
        "cfg_check_notify_updates": "Me prévenir quand des mises à jour sont disponibles",
        "cfg_check_notify_result": "Me prévenir à la fin d'une mise à jour, avec son résultat",
        "cfg_check_notify_result_tooltip": "Après chaque mise à jour automatique qui a changé quelque chose ou échoué, et après une mise à jour lancée ici si vous êtes passé à une autre fenêtre",
        "cfg_notify_hint": "Vérification une fois par jour, même quand FlatTrim est fermé. Une même chose n'est signalée qu'une fois.",
        "cfg_notify_now": "Vérifier maintenant",
        "cfg_notify_now_tooltip": "Affiche tout ce qu'il y a à signaler, même ce qui l'a déjà été",
        "cfg_history_title": "Historique",
        "cfg_check_history": "Enregistrer aussi les opérations quand FlatTrim est fermé",
        "cfg_history_hint": "Une fois par jour. Sinon, les opérations ne sont enregistrées que quand FlatTrim est ouvert, et celles que le journal du système a déjà oubliées sont perdues.",
        "cfg_purge_title": "Purge",
        "cfg_check_keep_dev": "Ne jamais proposer les SDK (org.*.Sdk) à la purge",
        "cfg_mint_title": "Gestionnaire de mises à jour",
        "cfg_check_mint": "Laisser mintupdate gérer les mises à jour Flatpak",
        "cfg_mint_hint": "Si coché, mintupdate affiche les mises à jour Flatpak et les installe automatiquement. Si décoché, FlatTrim est seul à mettre à jour les Flatpak (via le bouton ou le timer).",
        "cfg_mint_purge_login": "Coché ou non, mintupdate supprime les runtimes inutilisés à chaque ouverture de session.",
        "cfg_mint_purge_daily": "mintupdate supprime aussi les runtimes inutilisés chaque jour quand il met à jour automatiquement les Flatpak ou les extensions Cinnamon.",
        "cfg_mint_restart": "Redémarrer mintupdate",
        "cfg_mint_restart_tooltip": "mintupdate ne lit cette option qu'à son démarrage",
        "cfg_flash_mint_restarted": "mintupdate redémarré.",
        "cfg_flash_mint_not_running": "mintupdate n'est pas lancé : il lira l'option à son prochain démarrage.",
        "cfg_flash_mint_busy": "mintupdate cherche ou installe des mises à jour. Réessayez quand il aura fini.",
        "cfg_mint_other_distro": "Sur cette distribution, il n'y a pas de gestionnaire centralisé des mises à jour Flatpak. Si vous utilisez GNOME Software ou KDE Discover, vérifiez leurs réglages manuellement.",
        "cfg_launchers_title": "Lanceurs",
        "cfg_check_menu": "Installer le lanceur dans le menu des applications",
        "cfg_check_desktop": "Installer le lanceur sur le bureau",
        "cfg_menu_packaged": "Le paquet installé ajoute déjà FlatTrim au menu",
        "cfg_language_title": "Langue",
        "cfg_language_label": "Langue de l'interface :",
        "cfg_language_auto": "Auto (système)",
        "cfg_language_fr": "Français",
        "cfg_language_en": "English",
        "cfg_credits_title": "Crédits",
        "cfg_credits_author": "Créé par <b>iky_tg</b>. Code écrit avec l'aide de Claude (Anthropic).",
        "cfg_credits_license": "Licence MIT : libre d'utiliser, modifier et partager, à condition de garder la mention de l'auteur et de la licence.",
        "cfg_flash_timer_updated": "Timer mis à jour.",
        "cfg_flash_timer_disabled": "Timer désactivé.",
        "cfg_flash_timer_error": "Erreur systemd : {error}",
        "cfg_flash_error": "Erreur : {error}",
        "cfg_flash_schedule_updated": "Planification mise à jour.",
        "cfg_flash_pref_saved": "Préférence enregistrée.",
        "cfg_flash_launcher_installed": "Lanceur installé : {path}",
        "cfg_flash_launcher_menu_removed": "Lanceur du menu retiré.",
        "cfg_flash_launcher_desktop_created": "Lanceur créé sur le bureau : {path}",
        "cfg_flash_launcher_desktop_removed": "Lanceur du bureau retiré.",
        "cfg_flash_mint_enabled": "Gestion Flatpak dans mintupdate : activé. Redémarrez mintupdate pour l'appliquer tout de suite.",
        "cfg_flash_mint_disabled": "Gestion Flatpak dans mintupdate : désactivé. Redémarrez mintupdate pour l'appliquer tout de suite.",
        "cfg_flash_mint_error": "Impossible de modifier le réglage mintupdate.",
        "cfg_flash_language_changed": "Langue changée. Redémarrez pour appliquer complètement.",
        # Onglet Aide
        "help_intro": "FlatTrim vous aide à comprendre et à protéger vos Flatpak : à quoi sert chaque runtime, ce qui prend de la place, ce qui peut être supprimé et ce qu'il faut garder.",
        "help_words_title": "Les mots utiles",
        "help_words": (
            "• Runtime : une base commune dont les applications ont besoin pour fonctionner. Plusieurs applications peuvent utiliser le même.\n"
            "• Orphelin : un runtime que Flatpak juge inutilisé. Il peut être supprimé.\n"
            "• Épinglé : un runtime que Flatpak garde même si rien ne l'utilise. Flatpak épingle de lui-même les runtimes que vous installez explicitement."
        ),
        "help_search_title": "Retrouver une ligne",
        "help_search": "Dans les onglets Tableau de bord, Mise à jour, Purge, Données, Protection et Historique, tapez une partie d'un nom pour filtrer la liste (Ctrl+F va au champ, Échap l'efface). Dans Purge, Données et Mise à jour, la sélection ne porte que sur les lignes affichées : une ligne masquée par le filtre n'est jamais supprimée, mise à la corbeille ni mise à jour.",
        "help_space_title": "Où trouver de la place à récupérer",
        "help_space": "Les nettoyages automatiques ne suppriment que les orphelins. Un runtime épinglé n'en fait jamais partie, même si plus rien ne l'utilise : un ancien pilote graphique peut ainsi rester des mois. L'onglet Protection signale ces runtimes épinglés qui semblent inutilisés. Désépinglez-les si vous n'en avez plus besoin, puis supprimez-les dans l'onglet Purge. Les applications désinstallées laissent aussi leurs données : l'onglet Données les liste.",
        "help_dashboard": (
            "• Liste vos applications et vos runtimes, avec leur taille et leur version. Les orphelins sont en rouge.\n"
            "• « Utilisé par » indique les applications qui ont besoin de chaque runtime ou extension. Survolez une ligne pour les voir toutes.\n"
            "• Double-cliquez sur une ligne pour voir ses détails."
        ),
        "help_update": (
            "• « Vérifier les mises à jour » liste ce qui est disponible. Cochez ce que vous voulez, puis « Mettre à jour la sélection », ou utilisez « Tout mettre à jour ».\n"
            "• « Rafraîchir les métadonnées » télécharge à nouveau les informations sur les applications disponibles. Utile si une mise à jour attendue n'apparaît pas."
        ),
        "help_purge": (
            "• Liste les orphelins. Seules les lignes cochées sont supprimées, après confirmation.\n"
            "• « Suppressions récentes » montre ce qui a été supprimé et quand, par n'importe quel outil."
        ),
        "help_data": (
            "• Liste les dossiers laissés par des applications qui ne sont plus installées, avec la place qu'ils prennent. Ce ne sont pas les applications mais vos réglages et vos fichiers : vérifiez avant de retirer quoi que ce soit.\n"
            "• Rien n'est coché d'avance. Les dossiers cochés vont à la corbeille après confirmation, vous pouvez donc les restaurer. La place est libérée quand vous videz la corbeille.\n"
            "• Si vous comptez réinstaller une application, gardez son dossier : elle y retrouvera ses réglages."
        ),
        "help_pins": (
            "• Indique quelles applications utilisent chaque runtime.\n"
            "• « Épingler » ouvre un choix. « Jamais purgé » garde le runtime et continue de le mettre à jour. « Jamais purgé ni mis à jour » fige aussi sa version, donc sans correctifs de sécurité : à réserver aux cas qui le demandent. « Non protégé » retire l'épingle.\n"
            "• Flatpak épingle de lui-même les runtimes que vous installez explicitement : ils apparaissent en « jamais purgé, mais mis à jour ». FlatTrim signale ceux qui semblent inutilisés, même si vous les avez épinglés vous-même.\n"
            "• « Ajouter une note » sur un runtime épinglé aide à se rappeler pourquoi vous le gardez. La recherche regarde aussi dans les notes. Si vous désépinglez le runtime, sa note est masquée, et revient si vous l'épinglez de nouveau."
        ),
        "help_history": (
            "• Liste les installations, mises à jour et suppressions, quel que soit l'outil, même celles que le journal du système a oubliées.\n"
            "• Filtrez par nom ou par type d'opération. « Place libérée » est une estimation, connue seulement pour ce que FlatTrim a vu installé avant la suppression.\n"
            "• Pour ne rien manquer, activez l'enregistrement quotidien dans l'onglet Configuration."
        ),
        "help_config": (
            "• Mise à jour automatique : met à jour vos Flatpak chaque jour, chaque lundi ou le 1er du mois, à l'heure choisie.\n"
            "• Notifications : une fois par jour, vous prévient quand un runtime épinglé semble inutilisé ou quand des mises à jour sont disponibles. FlatTrim peut aussi vous prévenir à la fin d'une mise à jour, avec son résultat. Cliquez sur la notification pour ouvrir le bon onglet.\n"
            "• SDK : ces outils de développement ne sont pas proposés à la purge, sauf si vous décochez l'option.\n"
            "• Gestionnaire de mises à jour : sur Linux Mint, choisit s'il s'occupe aussi des mises à jour Flatpak. Redémarrez-le pour appliquer le changement tout de suite.\n"
            "• Lanceurs et langue : ajoute FlatTrim au menu ou au bureau, et change la langue de l'interface après un redémarrage."
        ),
        "help_license": "Licence MIT",
        # Notifications
        "notify_pins_title": "Runtimes épinglés qui semblent inutilisés : {count}",
        "notify_pins_body": "{names} ({size}). Si vous n'en avez plus besoin, désépinglez-les dans FlatTrim.",
        "notify_updates_title": "Mises à jour Flatpak disponibles : {count}",
        "notify_update_done_title": "Mise à jour des Flatpak terminée",
        "notify_update_updated": "Mis à jour : {names}",
        "notify_update_installed": "Ajouté : {names}",
        "notify_update_failed_title": "Échec de la mise à jour des Flatpak",
        "notify_update_partial_title": "Mise à jour des Flatpak incomplète",
        "notify_open": "Ouvrir FlatTrim",
        "notify_nothing_title": "Rien à signaler",
        "notify_nothing_body": "Les notifications fonctionnent. Une notification apparaîtra quand il y aura du nouveau.",
        # Journal (widgets)
        "log_title": "Journal",
        "log_copy": "Copier",
        "log_clear": "Vider",
        # Erreurs génériques
        "err_flatpak_list": "échec de flatpak list : {error}",
    },
}


# ---------------------------------------------------------------------------
# API publique
# ---------------------------------------------------------------------------

def set_language(lang: str) -> None:
    """Définit la langue courante ('fr' ou 'en')."""
    global _current_language
    lang = (lang or "en").lower()
    if lang not in _TRANSLATIONS:
        lang = "en"
    with _lock:
        _current_language = lang


def get_language() -> str:
    """Retourne la langue courante."""
    with _lock:
        return _current_language


def detect_language_from_env() -> str:
    """Détecte la langue depuis LANG / LC_ALL / LC_MESSAGES."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "").lower()
        if val.startswith("fr"):
            return "fr"
        if val.startswith("en"):
            return "en"
    return "en"


def tr(key: str, **kwargs) -> str:
    """Traduit une clé dans la langue courante.

    Args:
        key: la clé de traduction (ex: "tab_dashboard")
        **kwargs: variables pour le formatage (ex: count=3, size="1.2 Go")

    Returns:
        La chaîne traduite. Si la clé n'existe pas, retourne la clé elle-même
        (pour faciliter le débogage).
    """
    with _lock:
        lang = _current_language
    table = _TRANSLATIONS.get(lang, _TRANSLATIONS["en"])
    template = table.get(key, _TRANSLATIONS["en"].get(key, key))
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError):
            return template
    return template


# ---------------------------------------------------------------------------
# Vérification CLI : `python3 -m flattrim.i18n`
# ---------------------------------------------------------------------------

def check_keys() -> int:
    """Vérifie que les dictionnaires EN et FR ont les mêmes clés.

    Retourne le nombre de clés manquantes (0 = tout est cohérent).
    """
    en = set(_TRANSLATIONS.get("en", {}).keys())
    fr = set(_TRANSLATIONS.get("fr", {}).keys())
    missing_fr = sorted(en - fr)
    missing_en = sorted(fr - en)

    if missing_fr:
        print("Clés manquantes en FR :")
        for k in missing_fr:
            print(f"  - {k}")
    if missing_en:
        print("Clés manquantes en EN :")
        for k in missing_en:
            print(f"  - {k}")
    if not missing_fr and not missing_en:
        print(f"OK : {len(en)} clés, cohérence EN/FR vérifiée.")
    return len(missing_fr) + len(missing_en)


if __name__ == "__main__":
    import sys
    sys.exit(0 if check_keys() == 0 else 1)
