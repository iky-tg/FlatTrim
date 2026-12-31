"""Onglet Configuration : timer systemd, lanceurs, préférences."""
from __future__ import annotations

import pathlib

import subprocess
import threading
from datetime import datetime

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

from flattrim import config, distro, launcher, mintupdate, notify, timer  # noqa: E402
from flattrim.i18n import tr


def _next_run_text(when: datetime) -> str:
    """Date en toutes lettres, dans la langue de l'interface et non du système."""
    return tr("cfg_timer_next",
              weekday=tr("cfg_weekdays").split()[when.weekday()],
              day=tr("cfg_first_day") if when.day == 1 else when.day,
              month=tr("cfg_months").split()[when.month - 1],
              hour=when.hour)


class ConfigPanel(Gtk.Box):
    """Panneau de configuration."""

    def __init__(self, on_purge_pref_changed=None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_margin_top(12)
        self.set_margin_bottom(12)
        self.set_margin_start(12)
        self.set_margin_end(12)

        self._on_purge_pref_changed = on_purge_pref_changed
        self.cfg = config.load()
        self._building = True  # pour ne pas déclencher les sauvegardes pendant la construction

        # Les réglages défilent ; le message du bas reste visible
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(content)
        self.pack_start(scrolled, True, True, 0)

        # --- Section Timer systemd
        frame_timer = Gtk.Frame(label=tr("cfg_title_autoupdate"))
        box_timer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_timer.set_margin_top(8)
        box_timer.set_margin_bottom(8)
        box_timer.set_margin_start(8)
        box_timer.set_margin_end(8)

        self.check_auto = Gtk.CheckButton(label=tr("cfg_check_autoupdate"))
        self.check_auto.set_active(self.cfg.auto_update.enabled)
        self.check_auto.connect("toggled", self._on_auto_toggled)
        box_timer.pack_start(self.check_auto, False, False, 0)

        # Fréquence + heure
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hbox.pack_start(Gtk.Label(label=tr("cfg_frequency")), False, False, 0)
        self.combo_freq = Gtk.ComboBoxText()
        for key in ("daily", "weekly", "monthly"):
            self.combo_freq.append(key, tr(f"cfg_{key}"))
        self.combo_freq.set_active_id(self.cfg.auto_update.schedule)
        self.combo_freq.connect("changed", self._on_schedule_changed)
        hbox.pack_start(self.combo_freq, False, False, 0)

        hbox.pack_start(Gtk.Label(label=tr("cfg_hour")), False, False, 0)
        self.spin_hour = Gtk.SpinButton.new_with_range(0, 23, 1)
        self.spin_hour.set_value(self.cfg.auto_update.hour)
        self.spin_hour.connect("value-changed", self._on_hour_changed)
        hbox.pack_start(self.spin_hour, False, False, 0)
        box_timer.pack_start(hbox, False, False, 0)

        self.status_timer = Gtk.Label(label="")
        self.status_timer.set_xalign(0)
        box_timer.pack_start(self.status_timer, False, False, 0)
        self._status_refresh = 0  # relecture prévue pendant une mise à jour

        hint_timer = Gtk.Label()
        hint_timer.set_markup(
            f"<small>{GLib.markup_escape_text(tr('cfg_autoupdate_hint'))}</small>")
        hint_timer.set_xalign(0)
        hint_timer.set_line_wrap(True)
        box_timer.pack_start(hint_timer, False, False, 0)

        frame_timer.add(box_timer)
        content.pack_start(frame_timer, False, False, 0)

        # --- Section Notifications
        frame_notify = Gtk.Frame(label=tr("cfg_notify_title"))
        box_notify = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_notify.set_margin_top(8)
        box_notify.set_margin_bottom(8)
        box_notify.set_margin_start(8)
        box_notify.set_margin_end(8)

        self.check_notify_pins = Gtk.CheckButton(label=tr("cfg_check_notify_pins"))
        self.check_notify_pins.set_active(self.cfg.notifications.unused_pins)
        self.check_notify_pins.connect(
            "toggled", self._on_daily_toggled, self.cfg.notifications, "unused_pins")
        box_notify.pack_start(self.check_notify_pins, False, False, 0)

        row_notify = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.check_notify_updates = Gtk.CheckButton(label=tr("cfg_check_notify_updates"))
        self.check_notify_updates.set_active(self.cfg.notifications.updates)
        self.check_notify_updates.connect(
            "toggled", self._on_daily_toggled, self.cfg.notifications, "updates")
        row_notify.pack_start(self.check_notify_updates, True, True, 0)
        self.btn_notify_now = Gtk.Button(label=tr("cfg_notify_now"))
        self.btn_notify_now.set_tooltip_text(tr("cfg_notify_now_tooltip"))
        self.btn_notify_now.connect("clicked", self._on_notify_now_clicked)
        row_notify.pack_end(self.btn_notify_now, False, False, 0)
        box_notify.pack_start(row_notify, False, False, 0)

        self.check_notify_result = Gtk.CheckButton(label=tr("cfg_check_notify_result"))
        self.check_notify_result.set_active(self.cfg.notifications.update_result)
        self.check_notify_result.set_tooltip_text(tr("cfg_check_notify_result_tooltip"))
        self.check_notify_result.connect("toggled", self._on_notify_result_toggled)
        self._notifier: notify.Notifier | None = None
        self._update_notify_button()

        hint_notify = Gtk.Label()
        hint_notify.set_markup(
            f"<small>{GLib.markup_escape_text(tr('cfg_notify_hint'))}</small>")
        hint_notify.set_xalign(0)
        hint_notify.set_line_wrap(True)
        box_notify.pack_start(hint_notify, False, False, 0)
        box_notify.pack_start(self.check_notify_result, False, False, 0)

        frame_notify.add(box_notify)
        content.pack_start(frame_notify, False, False, 0)

        # --- Section Historique
        frame_history = Gtk.Frame(label=tr("cfg_history_title"))
        box_history = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_history.set_margin_top(8)
        box_history.set_margin_bottom(8)
        box_history.set_margin_start(8)
        box_history.set_margin_end(8)

        self.check_history = Gtk.CheckButton(label=tr("cfg_check_history"))
        self.check_history.set_active(self.cfg.history.daily)
        self.check_history.connect(
            "toggled", self._on_daily_toggled, self.cfg.history, "daily")
        box_history.pack_start(self.check_history, False, False, 0)

        hint_history = Gtk.Label()
        hint_history.set_markup(
            f"<small>{GLib.markup_escape_text(tr('cfg_history_hint'))}</small>")
        hint_history.set_xalign(0)
        hint_history.set_line_wrap(True)
        box_history.pack_start(hint_history, False, False, 0)

        frame_history.add(box_history)
        content.pack_start(frame_history, False, False, 0)

        # --- Section Purge
        frame_purge = Gtk.Frame(label=tr("cfg_purge_title"))
        box_purge = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_purge.set_margin_top(8)
        box_purge.set_margin_bottom(8)
        box_purge.set_margin_start(8)
        box_purge.set_margin_end(8)

        self.check_keep_dev = Gtk.CheckButton(label=tr("cfg_check_keep_dev"))
        self.check_keep_dev.set_active(self.cfg.purge.keep_dev_tools)
        self.check_keep_dev.connect("toggled", self._on_keep_dev_toggled)
        box_purge.pack_start(self.check_keep_dev, False, False, 0)

        frame_purge.add(box_purge)
        content.pack_start(frame_purge, False, False, 0)

        # --- Section intégration Gestionnaire de mises à jour
        frame_mint = Gtk.Frame(label=tr("cfg_mint_title"))
        box_mint = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_mint.set_margin_top(8)
        box_mint.set_margin_bottom(8)
        box_mint.set_margin_start(8)
        box_mint.set_margin_end(8)

        if distro.is_mint():
            self.check_mintupdate = Gtk.CheckButton(
                label=tr("cfg_check_mint")
            )
            current = distro.mint_flatpak_updates_enabled()
            self.check_mintupdate.set_active(bool(current))
            self.check_mintupdate.connect("toggled", self._on_mintupdate_toggled)
            row_mint = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row_mint.pack_start(self.check_mintupdate, True, True, 0)
            self.btn_mint_restart = Gtk.Button(label=tr("cfg_mint_restart"))
            self.btn_mint_restart.set_tooltip_text(tr("cfg_mint_restart_tooltip"))
            self.btn_mint_restart.connect("clicked", self._on_mint_restart_clicked)
            row_mint.pack_end(self.btn_mint_restart, False, False, 0)
            box_mint.pack_start(row_mint, False, False, 0)
            hint = Gtk.Label()
            text = tr("cfg_mint_hint")
            schedule = distro.mint_purge_schedule()
            if schedule:
                text += "\n" + tr(f"cfg_mint_purge_{schedule}")
            hint.set_markup(f"<small>{GLib.markup_escape_text(text)}</small>")
            hint.set_xalign(0)
            hint.set_line_wrap(True)
            box_mint.pack_start(hint, False, False, 0)
        else:
            self.check_mintupdate = None
            info = Gtk.Label()
            info.set_markup(f"<small>{tr('cfg_mint_other_distro')}</small>")
            info.set_xalign(0)
            info.set_line_wrap(True)
            box_mint.pack_start(info, False, False, 0)

        frame_mint.add(box_mint)
        content.pack_start(frame_mint, False, False, 0)

        # --- Section Lanceurs
        frame_launchers = Gtk.Frame(label=tr("cfg_launchers_title"))
        box_launchers = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_launchers.set_margin_top(8)
        box_launchers.set_margin_bottom(8)
        box_launchers.set_margin_start(8)
        box_launchers.set_margin_end(8)

        self.check_menu = Gtk.CheckButton(label=tr("cfg_check_menu"))
        self.check_menu.set_active(launcher.is_menu_installed())
        if launcher.is_packaged():
            self.check_menu.set_sensitive(False)
            self.check_menu.set_tooltip_text(tr("cfg_menu_packaged"))
        self.check_menu.connect("toggled", self._on_menu_toggled)
        box_launchers.pack_start(self.check_menu, False, False, 0)

        self.check_desktop = Gtk.CheckButton(label=tr("cfg_check_desktop"))
        self.check_desktop.set_active(launcher.is_desktop_installed())
        self.check_desktop.connect("toggled", self._on_desktop_toggled)
        box_launchers.pack_start(self.check_desktop, False, False, 0)

        frame_launchers.add(box_launchers)
        content.pack_start(frame_launchers, False, False, 0)

        # --- Section Langue
        frame_language = Gtk.Frame(label=tr("cfg_language_title"))
        box_language = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_language.set_margin_top(8)
        box_language.set_margin_bottom(8)
        box_language.set_margin_start(8)
        box_language.set_margin_end(8)

        hbox_lang = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hbox_lang.pack_start(Gtk.Label(label=tr("cfg_language_label")), False, False, 0)
        self.combo_language = Gtk.ComboBoxText()
        self.combo_language.append("auto", tr("cfg_language_auto"))
        self.combo_language.append("fr", tr("cfg_language_fr"))
        self.combo_language.append("en", tr("cfg_language_en"))
        self.combo_language.set_active_id(self.cfg.language or "auto")
        self.combo_language.connect("changed", self._on_language_changed)
        hbox_lang.pack_start(self.combo_language, False, False, 0)
        box_language.pack_start(hbox_lang, False, False, 0)

        hint_lang = Gtk.Label()
        hint_lang.set_markup(
            f"<small>{tr('cfg_flash_language_changed')}</small>"
        )
        hint_lang.set_xalign(0)
        hint_lang.set_line_wrap(True)
        box_language.pack_start(hint_lang, False, False, 0)

        frame_language.add(box_language)
        content.pack_start(frame_language, False, False, 0)

        # --- Crédits
        frame_credits = Gtk.Frame(label=tr("cfg_credits_title"))
        box_credits = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box_credits.set_margin_top(10)
        box_credits.set_margin_bottom(10)
        box_credits.set_margin_start(10)
        box_credits.set_margin_end(10)

        # Images côte à côte
        img_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        img_row.set_halign(Gtk.Align.CENTER)

        data_dir = pathlib.Path(__file__).parent.parent / "data"
        app_icon_path = data_dir / "flattrim.png"
        avatar_path = data_dir / "avatar.png"

        if app_icon_path.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(str(app_icon_path), 64, 64)
                img_app = Gtk.Image.new_from_pixbuf(pixbuf)
                img_row.pack_start(img_app, False, False, 0)
            except Exception as e:  # noqa: BLE001
                print("Erreur chargement icône crédits:", e)

        if avatar_path.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(str(avatar_path), 64, 64)
                img_avatar = Gtk.Image.new_from_pixbuf(pixbuf)
                img_row.pack_start(img_avatar, False, False, 0)
            except Exception as e:  # noqa: BLE001
                print("Erreur chargement avatar:", e)

        box_credits.pack_start(img_row, False, False, 0)

        lbl_credit = Gtk.Label()
        lbl_credit.set_markup(
            f"<small>{tr('cfg_credits_author')}</small>"
        )
        lbl_credit.set_justify(Gtk.Justification.CENTER)
        box_credits.pack_start(lbl_credit, False, False, 0)

        lbl_license = Gtk.Label()
        lbl_license.set_markup(
            f"<small>{tr('cfg_credits_license')}</small>"
        )
        lbl_license.set_justify(Gtk.Justification.CENTER)
        lbl_license.set_line_wrap(True)
        box_credits.pack_start(lbl_license, False, False, 0)

        lbl_link = Gtk.Label()
        lbl_link.set_markup(
            '<small><a href="https://github.com/iky-tg/FlatTrim">https://github.com/iky-tg/FlatTrim</a></small>'
        )
        lbl_link.set_justify(Gtk.Justification.CENTER)
        box_credits.pack_start(lbl_link, False, False, 0)

        frame_credits.add(box_credits)
        content.pack_start(frame_credits, False, False, 0)

        # --- Zone de log / message
        self.info_label = Gtk.Label(label="")
        self.info_label.set_xalign(0)
        self.pack_start(self.info_label, False, False, 0)

        # --- État initial du timer
        self._building = False
        try:
            timer.refresh(self.cfg)
        except Exception as e:  # noqa: BLE001
            print("Service de mise à jour non mis à niveau :", e)
        self._update_timer_status()
        # La date a pu passer depuis : la relire quand l'onglet s'affiche
        self.connect("map", lambda _panel: self._update_timer_status())

    # ------------------------------------------------------------------ helpers

    def _save(self) -> None:
        config.save(self.cfg)
        self._update_timer_status()

    def _update_timer_status(self) -> None:
        if self.cfg.auto_update.enabled:
            try:
                if not timer.is_active():
                    self.status_timer.set_text(tr("cfg_timer_inactive"))
                elif when := timer.next_run():
                    self.status_timer.set_text(_next_run_text(when))
                else:
                    waiting = timer.is_waiting_for_network()
                    self.status_timer.set_text(
                        tr("cfg_timer_waiting" if waiting else "cfg_timer_running"))
                    if not self._status_refresh:
                        self._status_refresh = GLib.timeout_add_seconds(
                            5, self._refresh_timer_status)
            except Exception as e:  # noqa: BLE001
                self.status_timer.set_text(tr("cfg_timer_error", error=str(e)))
        else:
            self.status_timer.set_text(tr("cfg_timer_disabled"))

    def _refresh_timer_status(self) -> bool:
        self._status_refresh = 0
        if self.get_mapped():  # sinon, relu au prochain affichage
            self._update_timer_status()
        return False

    def _on_language_changed(self, combo: Gtk.ComboBoxText) -> None:
        if self._building:
            return
        new_lang = combo.get_active_id() or "auto"
        self.cfg.language = new_lang
        self._save()
        self._flash(tr("cfg_flash_language_changed"))

    def _flash(self, msg: str, is_error: bool = False) -> None:
        self.info_label.set_markup(
            f"<span color='{'red' if is_error else 'green'}'>"
            f"{GLib.markup_escape_text(msg)}</span>"
        )
        # Effacer après 5 s
        GLib.timeout_add_seconds(5, lambda: (self.info_label.set_text(""), False)[1])

    # ---------------------------------------------------------------- callbacks

    def _on_auto_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building:
            return
        enabled = btn.get_active()
        self.cfg.auto_update.enabled = enabled
        try:
            if enabled:
                timer.install(self.cfg)
            else:
                timer.remove()
            self._save()
            self._flash(tr("cfg_flash_timer_updated") if enabled else tr("cfg_flash_timer_disabled"))
        except subprocess.CalledProcessError as e:
            self._flash(tr("cfg_flash_timer_error", error=str(e.stderr or e)), is_error=True)
            self._rollback_auto(btn, not enabled)
        except Exception as e:  # noqa: BLE001
            self._flash(tr("cfg_flash_error", error=str(e)), is_error=True)
            self._rollback_auto(btn, not enabled)
        self._update_timer_status()

    def _rollback_auto(self, btn: Gtk.CheckButton, previous: bool) -> None:
        """Après un échec, aligne la case et la config sur l'état réel du timer."""
        try:
            state = timer.is_active()
        except Exception:  # noqa: BLE001
            state = previous
        self.cfg.auto_update.enabled = state
        config.save(self.cfg)
        self._set_active_silently(btn, state)

    def _set_active_silently(self, btn: Gtk.CheckButton, active: bool) -> None:
        """Change une case sans relancer son callback (sinon boucle sans fin)."""
        self._building = True
        try:
            btn.set_active(active)
        finally:
            self._building = False

    def _on_schedule_changed(self, combo: Gtk.ComboBoxText) -> None:
        if self._building:
            return
        new = combo.get_active_id() or "weekly"
        self.cfg.auto_update.schedule = new
        config.save(self.cfg)
        if self.cfg.auto_update.enabled:
            try:
                timer.install(self.cfg)
                self._flash(tr("cfg_flash_schedule_updated"))
            except Exception as e:  # noqa: BLE001
                self._flash(tr("cfg_flash_error", error=str(e)), is_error=True)
            self._update_timer_status()

    def _on_hour_changed(self, spin: Gtk.SpinButton) -> None:
        if self._building:
            return
        self.cfg.auto_update.hour = int(spin.get_value())
        config.save(self.cfg)
        if self.cfg.auto_update.enabled:
            try:
                timer.install(self.cfg)
            except Exception as e:  # noqa: BLE001
                self._flash(tr("cfg_flash_error", error=str(e)), is_error=True)
            self._update_timer_status()

    def _update_notify_button(self) -> None:
        wanted = self.cfg.notifications
        self.btn_notify_now.set_sensitive(wanted.unused_pins or wanted.updates)

    def _on_daily_toggled(self, btn: Gtk.CheckButton, section, name: str) -> None:
        """Réglage `section.name`, qui dépend de la vérification quotidienne."""
        if self._building:
            return
        setattr(section, name, btn.get_active())
        try:
            if config.needs_daily_check(self.cfg):
                timer.install_notify()
            else:
                timer.remove_notify()
        except Exception as e:  # noqa: BLE001
            setattr(section, name, not btn.get_active())
            self._set_active_silently(btn, not btn.get_active())
            error = getattr(e, "stderr", None) or e
            self._flash(tr("cfg_flash_timer_error", error=str(error)), is_error=True)
        else:
            self._save()
            self._flash(tr("cfg_flash_pref_saved"))
        self._update_notify_button()

    def _on_notify_result_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building:
            return
        self.cfg.notifications.update_result = btn.get_active()
        try:
            if self.cfg.auto_update.enabled:  # la commande du service change
                timer.install(self.cfg)
        except Exception as e:  # noqa: BLE001
            self.cfg.notifications.update_result = not btn.get_active()
            self._set_active_silently(btn, not btn.get_active())
            error = getattr(e, "stderr", None) or e
            self._flash(tr("cfg_flash_timer_error", error=str(error)), is_error=True)
        else:
            self._save()
            self._flash(tr("cfg_flash_pref_saved"))

    def _on_notify_now_clicked(self, _btn: Gtk.Button) -> None:
        self.btn_notify_now.set_sensitive(False)
        threading.Thread(target=self._worker_notify_now, daemon=True).start()

    def _worker_notify_now(self) -> None:
        GLib.idle_add(self._notify_now_done, *notify.check(self.cfg, everything=True))

    def _notify_now_done(self, messages, state, errors) -> bool:
        self._update_notify_button()
        if not messages and not errors:
            messages = [notify.Message(tr("notify_nothing_title"),
                                       tr("notify_nothing_body"))]
        try:
            if self._notifier is None:
                self._notifier = notify.Notifier()
            for message in messages:
                self._notifier.send(message)
            notify.save_state(state)
        except Exception as e:  # noqa: BLE001
            errors = [*errors, str(e)]
        if errors:
            self._flash(tr("cfg_flash_error", error=errors[0]), is_error=True)
        return False

    def _on_keep_dev_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building:
            return
        self.cfg.purge.keep_dev_tools = btn.get_active()
        self._save()
        self._flash(tr("cfg_flash_pref_saved"))
        if self._on_purge_pref_changed is not None:
            self._on_purge_pref_changed()

    def _on_menu_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building:
            return
        try:
            if btn.get_active():
                path = launcher.install_menu()
                self._flash(tr("cfg_flash_launcher_installed", path=str(path)))
            else:
                launcher.remove_menu()
                self._flash(tr("cfg_flash_launcher_menu_removed"))
        except Exception as e:  # noqa: BLE001
            self._flash(tr("cfg_flash_error", error=str(e)), is_error=True)
            self._set_active_silently(btn, not btn.get_active())

    def _on_desktop_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building:
            return
        try:
            if btn.get_active():
                path = launcher.install_desktop()
                self._flash(tr("cfg_flash_launcher_desktop_created", path=str(path)))
            else:
                launcher.remove_desktop()
                self._flash(tr("cfg_flash_launcher_desktop_removed"))
        except Exception as e:  # noqa: BLE001
            self._flash(tr("cfg_flash_error", error=str(e)), is_error=True)
            self._set_active_silently(btn, not btn.get_active())

    def _on_mint_restart_clicked(self, _btn: Gtk.Button) -> None:
        self.btn_mint_restart.set_sensitive(False)
        threading.Thread(target=self._worker_mint_restart, daemon=True).start()

    def _worker_mint_restart(self) -> None:
        error = False
        try:
            mintupdate.restart()
            message = tr("cfg_flash_mint_restarted")
        except mintupdate.NotRunning:
            message = tr("cfg_flash_mint_not_running")
        except mintupdate.Busy:
            message, error = tr("cfg_flash_mint_busy"), True
        except Exception as e:  # noqa: BLE001
            message, error = tr("cfg_flash_error", error=str(e)), True
        GLib.idle_add(self._mint_restart_done, message, error)

    def _mint_restart_done(self, message: str, error: bool) -> bool:
        self.btn_mint_restart.set_sensitive(True)
        self._flash(message, is_error=error)
        return False

    def _on_mintupdate_toggled(self, btn: Gtk.CheckButton) -> None:
        if self._building or self.check_mintupdate is None:
            return
        want_enabled = btn.get_active()
        ok = distro.set_mint_flatpak_updates(want_enabled)
        if ok:
            self._flash(tr("cfg_flash_mint_enabled" if want_enabled else "cfg_flash_mint_disabled"))
        else:
            self._flash(tr("cfg_flash_mint_error"), is_error=True)
            self._set_active_silently(btn, not want_enabled)

