"""Tests des onglets. Nécessitent un affichage (xvfb-run en CI)."""
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import config, flatpak, history, i18n, leftovers, updater  # noqa: E402
from flattrim.ui import config_panel, dashboard, help, pins, purge, update  # noqa: E402
from flattrim.ui import history as history_ui  # noqa: E402
from flattrim.ui import leftovers as leftovers_ui  # noqa: E402


def run_pending():
    while GLib.MainContext.default().iteration(False):
        pass


@unittest.skipUnless(Gtk.init_check()[0], "pas d'affichage")
class PanelTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name,
                                           "XDG_STATE_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def test_timer_failure_does_not_loop(self):
        panel = config_panel.ConfigPanel()
        boom = mock.Mock(side_effect=RuntimeError("no <systemd>"))
        with mock.patch.multiple(config_panel.timer, install=boom, remove=boom,
                                 is_active=lambda: False):
            panel.check_auto.set_active(True)
        self.assertEqual(boom.call_count, 1)
        self.assertFalse(panel.check_auto.get_active())
        self.assertFalse(config.load().auto_update.enabled)
        self.assertIn("no <systemd>", panel.info_label.get_text())

    def test_notification_timer_follows_the_two_boxes(self):
        panel = config_panel.ConfigPanel()
        self.assertFalse(panel.btn_notify_now.get_sensitive())
        with mock.patch.multiple(config_panel.timer, install_notify=mock.DEFAULT,
                                 remove_notify=mock.DEFAULT) as calls:
            panel.check_notify_pins.set_active(True)
            panel.check_notify_updates.set_active(True)
            self.assertTrue(panel.btn_notify_now.get_sensitive())
            panel.check_notify_pins.set_active(False)
            calls["remove_notify"].assert_not_called()
            self.assertTrue(config.load().notifications.updates)
            panel.check_notify_updates.set_active(False)
            calls["remove_notify"].assert_called_once_with()
            self.assertFalse(panel.btn_notify_now.get_sensitive())
            calls["install_notify"].side_effect = RuntimeError("no systemd")
            panel.check_notify_pins.set_active(True)
        self.assertFalse(panel.check_notify_pins.get_active())
        self.assertFalse(config.load().notifications.unused_pins)
        self.assertIn("no systemd", panel.info_label.get_text())

    def test_history_setting_keeps_the_daily_timer(self):
        panel = config_panel.ConfigPanel()
        with mock.patch.multiple(config_panel.timer, install_notify=mock.DEFAULT,
                                 remove_notify=mock.DEFAULT) as calls:
            panel.check_history.set_active(True)
            calls["install_notify"].assert_called_once_with()
            self.assertTrue(config.load().history.daily)
            self.assertFalse(panel.btn_notify_now.get_sensitive())
            panel.check_notify_pins.set_active(True)
            panel.check_notify_pins.set_active(False)
            calls["remove_notify"].assert_not_called()
            panel.check_history.set_active(False)
            calls["remove_notify"].assert_called_once_with()
        self.assertFalse(config.load().history.daily)

    def test_history_is_filtered_by_name_and_kind(self):
        def event(day, kind, name, size=None):
            return history.Event(datetime(2026, 12, day, 6, 24), kind,
                                 f"{name}/x86_64/1", "system", size)
        events = [event(28, "remove", "a.Mesa", 2000), event(27, "update", "a.Mesa"),
                  event(20, "remove", "a.Gimp")]
        panel = history_ui.HistoryPanel()
        panel._render([])
        self.assertTrue(panel.empty_label.get_visible())
        self.assertEqual(panel.empty_label.get_text(), i18n.tr("hist_empty"))
        panel._render(events)
        self.assertFalse(panel.empty_label.get_visible())
        self.assertEqual(list(panel.store[0]),
                         ["2026-12-28 06:24", "Removal", "a.Mesa/x86_64/1", "2.0 kB"])
        self.assertIn("starts on 2026-12-20", panel.summary_label.get_text())
        panel.combo_kind.set_active_id("remove")
        self.assertEqual([row[2] for row in panel.store],
                         ["a.Mesa/x86_64/1", "a.Gimp/x86_64/1"])
        panel.search.set_text("mesa")
        self.assertEqual(len(panel.store), 1)
        self.assertIn("2.0 kB", panel.summary_label.get_text())
        panel.combo_kind.set_active_id("install")
        self.assertEqual(panel.empty_label.get_text(), i18n.tr("hist_no_match"))
        panel._render(events, "no journal")  # déjà enregistré : reste affiché
        panel.combo_kind.set_active_id("all")
        self.assertEqual(len(panel.store), 2)
        self.assertIn("no journal", panel.error_label.get_text())

    def test_failed_check_is_not_up_to_date(self):
        panel = update.UpdatePanel()
        with mock.patch.object(flatpak, "list_updates", return_value=([], "no network")):
            panel._worker_check()
            run_pending()
        self.assertEqual(panel.status_label.get_text(), i18n.tr("upd_status_check_failed"))

    def test_purge_removes_only_checked_and_still_unused(self):
        refs = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
                for n in ("a.b.Keep", "a.b.Gone", "a.b.Purge")]
        panel = purge.PurgePanel()
        panel._render(flatpak.Usage(orphans=refs))
        panel._checks[0].set_active(False)
        now = flatpak.Usage(orphans=[refs[0], refs[2]])
        proc = mock.Mock(stdout=[], wait=lambda: 0)
        with mock.patch.object(flatpak, "find_orphans", return_value=now), \
                mock.patch.object(purge.subprocess, "Popen", return_value=proc) as popen:
            self.assertTrue(panel._purge(panel._selected_refs()))
        names = [a for a in popen.call_args.args[0] if a.startswith("runtime/")]
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(names, ["runtime/a.b.Purge/x86_64/1"])

    def test_runtime_pinned_by_flatpak_is_shown_protected(self):
        rt = flatpak.Ref("a.b.C/x86_64/1", "a.b.C", "x86_64", "1", 1, "runtime")
        panel = pins.PinsPanel()
        panel._render({(rt.ref, rt.installation): "purge"}, [rt])
        hbox = panel.listbox.get_children()[0].get_child()
        self.assertTrue(hbox.get_children()[0].get_active())
        labels = [w.get_text() for w in hbox.get_children() if isinstance(w, Gtk.Label)]
        self.assertIn(i18n.tr("pins_purge_only"), labels)

    def test_protection_level_is_chosen_in_the_menu(self):
        rt = flatpak.Ref("a.b.C/x86_64/1", "a.b.C", "x86_64", "1", 1, "runtime")
        actions = {"": "unprotect", "purge": "allow_updates", "full": "protect"}
        for state in ("", "purge", "full", "mask"):
            panel = pins.PinsPanel()
            panel._render({(rt.ref, rt.installation): state}, [rt])
            button = panel.listbox.get_children()[0].get_child().get_children()[0]
            self.assertEqual(button.get_active(), state in ("purge", "full"))
            items = button.menu.get_children()
            self.assertEqual([i.get_active() for i in items],
                             [level == state for level in actions])
            for item, (level, name) in zip(items, actions.items()):
                calls = []
                levels = tuple((lv, text, lambda _rt, lv=lv: calls.append(lv), msg)
                               for lv, text, _action, msg in pins._LEVELS)
                with self.subTest(state=state, level=level), \
                        mock.patch.object(pins, "_LEVELS", levels), \
                        mock.patch.object(panel, "refresh_async") as refresh:
                    item.activate()
                    self.assertEqual(calls, [] if level == state else [level])
                    self.assertEqual(refresh.called, level != state)
        self.assertEqual({lv: action.__name__ for lv, _t, action, _m in pins._LEVELS}, actions)

    def test_cancelled_level_is_refreshed(self):
        rt = flatpak.Ref("a.b.C/x86_64/1", "a.b.C", "x86_64", "1", 1, "runtime")
        panel = pins.PinsPanel()
        cancel = mock.Mock(side_effect=flatpak.AuthCancelled())
        with mock.patch.object(pins, "_LEVELS", (("purge", "", cancel, ""),)), \
                mock.patch.object(panel, "refresh_async") as refresh:
            panel._on_level_chosen(None, rt, "full", "purge")
        refresh.assert_called_once_with()
        text = panel.log_buf.get_text(*panel.log_buf.get_bounds(), False)
        self.assertIn(i18n.tr("pins_log_cancel"), text)

    def test_note_on_a_pinned_runtime(self):
        rts = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
               for n in ("a.Sdk", "a.Free")]
        states = {(rts[0].ref, "system"): "full"}

        def note_widgets(panel, index):
            hbox = panel.listbox.get_children()[index].get_child()
            names = next(w for w in hbox.get_children() if isinstance(w, Gtk.Box))
            buttons = [w for w in hbox.get_children() if type(w) is Gtk.Button]
            return buttons, names.get_children()[2:]

        panel = pins.PinsPanel()
        panel._render(states, rts)
        self.assertEqual(note_widgets(panel, 1), ([], []))
        (button,), (label,) = note_widgets(panel, 0)
        self.assertFalse(label.get_visible())

        def edit(text):
            button.clicked()
            entry = panel.note_popover.get_child().get_children()[0]
            entry.set_text(text)
            entry.activate()
            return entry

        edit(" pour <Errands> & co ")
        self.assertEqual(label.get_text(), "📝 pour <Errands> & co")
        self.assertTrue(label.get_visible())
        self.assertEqual(button.get_label(), i18n.tr("pins_note_edit"))
        panel.search.set_text("errands")
        self.assertEqual([r.get_child_visible() for r in panel.listbox.get_children()],
                         [True, False])
        # Masquée une fois désépinglé, retrouvée si on épingle de nouveau
        panel._render({}, rts)
        self.assertEqual(note_widgets(panel, 0), ([], []))
        panel._render(states, rts)
        (button,), (label,) = note_widgets(panel, 0)
        self.assertEqual(label.get_text(), "📝 pour <Errands> & co")
        with mock.patch.object(pins.notes, "save", side_effect=OSError("disk full")):
            edit("autre")
        self.assertEqual(label.get_text(), "📝 pour <Errands> & co")
        edit("")
        self.assertFalse(label.get_visible())
        self.assertEqual(pins.notes.load(), {})

    def test_usage_is_shown_and_unused_pins_are_reported(self):
        states = {"a.Used": "purge", "a.Idle": "purge", "a.Chosen": "full",
                  "a.Sdk": "purge", "a.Free": ""}
        rts = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1024, "runtime")
               for n in states]
        panel = pins.PinsPanel()
        panel._render({(r.ref, r.installation): states[r.id] for r in rts}, rts)
        usage = {r.ref: [] for r in rts}
        usage["a.Used/x86_64/1"] = ["A", "B", "C", "D & <E>"]
        panel._show_usage(usage)
        texts = {r.id: lbl.get_text() for r, _state, lbl in panel._usage_rows}
        self.assertEqual(texts, {
            "a.Used": "Used by: A, B, C and 1 more",
            "a.Idle": i18n.tr("pins_seems_unused"),
            "a.Chosen": i18n.tr("pins_no_app"),
            "a.Sdk": i18n.tr("pins_dev_tool"),
            "a.Free": i18n.tr("pins_no_app"),
        })
        self.assertTrue(panel.unused_label.get_visible())
        self.assertIn("1 pinned", panel.unused_label.get_text())
        panel._show_usage(None)
        self.assertFalse(panel.unused_label.get_visible())

    def test_unchecked_updates_stay_unchecked(self):
        panel = update.UpdatePanel()
        panel._render_updates([("a", "1", "2"), ("b", "1", "2")])
        panel._checks[0].set_active(False)
        panel._render_updates([("c", "1", "2"), ("a", "1", "3"), ("b", "1", "2")])
        self.assertEqual(panel._selected_refs(), ["c", "b"])

    def test_no_second_operation_while_updating(self):
        panel = update.UpdatePanel()
        panel._render_updates([("a", "1", "2")])
        buttons = (panel.check_btn, panel.refresh_meta_btn,
                   panel.update_all_btn, panel.update_selected_btn)
        with mock.patch.object(update.threading, "Thread") as thread:
            panel._run_update(["flatpak", "update"])
            panel.refresh_update_count()  # retour sur l'onglet
            panel._set_all(False)
            panel._set_all(True)
            self.assertEqual(thread.call_count, 1)
            self.assertFalse(any(b.get_sensitive() for b in buttons))
            panel._operation_finished()  # libère, puis revérifie
            self.assertEqual(thread.call_count, 2)
        panel._render_updates([("a", "1", "2")])
        self.assertTrue(all(b.get_sensitive() for b in buttons))

    def test_update_command_missing_does_not_block_the_panel(self):
        panel = update.UpdatePanel()
        panel._set_busy(True)
        with mock.patch.object(update.subprocess, "Popen", side_effect=FileNotFoundError("flatpak")), \
                mock.patch.object(panel, "_on_check_clicked"):
            panel._worker_run_update(["flatpak"])
            run_pending()
        self.assertTrue(panel.update_all_btn.get_sensitive())

    def test_update_result_is_notified_only_when_wanted(self):
        panel = update.UpdatePanel()
        done, nothing = updater.Result(["One"]), updater.Result()
        with mock.patch.object(update.notify, "Notifier") as notifier, \
                mock.patch.object(panel, "_on_check_clicked"):
            panel._update_finished(done)
            notifier.assert_not_called()  # réglage désactivé
            cfg = config.load()
            cfg.notifications.update_result = True
            config.save(cfg)
            panel._update_finished(nothing)
            notifier.assert_not_called()
            panel._update_finished(done)
            notifier.return_value.send.assert_called_once()
            window = mock.Mock(spec=Gtk.Window, is_active=lambda: True)
            with mock.patch.object(panel, "get_toplevel", return_value=window):
                panel._update_finished(done)  # l'utilisateur regarde FlatTrim
            notifier.return_value.send.assert_called_once()

    def test_result_setting_rewrites_the_active_timer(self):
        panel = config_panel.ConfigPanel()
        with mock.patch.multiple(config_panel.timer, install=mock.DEFAULT,
                                 is_active=lambda: True) as calls:
            panel.check_notify_result.set_active(True)
            calls["install"].assert_not_called()
            self.assertTrue(config.load().notifications.update_result)
            panel.cfg.auto_update.enabled = True
            panel.check_notify_result.set_active(False)
            calls["install"].assert_called_once_with(panel.cfg)
            calls["install"].side_effect = RuntimeError("no systemd")
            panel.check_notify_result.set_active(True)
        self.assertFalse(panel.check_notify_result.get_active())
        self.assertFalse(config.load().notifications.update_result)

    def test_next_update_is_shown_and_follows_the_settings(self):
        dates = {"weekly": datetime(2027, 1, 4, 3), "monthly": datetime(2027, 1, 1, 3)}
        shown = {}
        with mock.patch.multiple(
                config_panel.timer, is_active=lambda: True,
                install=lambda cfg: shown.update(when=dates[cfg.auto_update.schedule]),
                next_run=lambda: shown["when"],
                is_waiting_for_network=lambda: shown.get("waiting", False)):
            panel = config_panel.ConfigPanel()
            self.assertEqual(panel.status_timer.get_text(), "No update scheduled")
            panel.check_auto.set_active(True)
            self.assertEqual(panel.status_timer.get_text(),
                             "Next update: Monday, January 4 at 3:00")
            i18n.set_language("fr")
            panel.combo_freq.set_active_id("monthly")  # la date suit le réglage
            self.assertEqual(panel.status_timer.get_text(),
                             "Prochaine mise à jour : vendredi 1er janvier à 3 h")
            shown["when"] = None  # systemd n'a plus de date pendant l'exécution
            panel._update_timer_status()
            self.assertEqual(panel.status_timer.get_text(), "Mise à jour en cours…")
            shown["waiting"] = True
            panel._update_timer_status()
            self.assertEqual(panel.status_timer.get_text(),
                             "Mise à jour en attente du réseau…")
            GLib.source_remove(panel._status_refresh)

    def test_unchecked_orphans_stay_unchecked(self):
        refs = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
                for n in ("a.b.Keep", "a.b.Purge")]
        panel = purge.PurgePanel()
        panel._render(flatpak.Usage(orphans=refs))
        panel._checks[0].set_active(False)
        panel._render(flatpak.Usage(orphans=refs))
        self.assertEqual(panel._selected_refs(), [refs[1]])

    def _shown(self, listbox):
        return [r.search_name for r in listbox.get_children() if r.get_child_visible()]

    def test_purge_never_touches_a_row_hidden_by_the_search(self):
        refs = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
                for n in ("a.b.Nvidia", "a.b.Mesa", "a.b.NvidiaOld")]
        win = Gtk.Window()
        self.addCleanup(win.destroy)
        panel = purge.PurgePanel()
        win.add(panel)
        panel._render(flatpak.Usage(orphans=refs))
        win.show_all()
        panel.search.set_text("NVIDIA")
        self.assertEqual(self._shown(panel.listbox), [refs[0].ref, refs[2].ref])
        self.assertEqual(panel._selected_refs(), [refs[0], refs[2]])
        self.assertIn("2 runtime", panel.total_label.get_text())
        panel._set_all(False)
        self.assertFalse(panel.purge_btn.get_sensitive())
        panel._render(flatpak.Usage(orphans=refs))  # le filtre reste actif
        self.assertEqual(self._shown(panel.listbox), [refs[0].ref, refs[2].ref])
        panel.search.emit("stop-search")
        self.assertEqual(panel._selected_refs(), [refs[1]])
        self.assertTrue(panel.purge_btn.get_sensitive())
        panel._purging = True
        panel.search.set_text("mesa")
        self.assertFalse(panel.purge_btn.get_sensitive())
        panel._render(flatpak.Usage())  # « aucun orphelin » reste affiché
        self.assertTrue(panel.listbox.get_children()[0].get_child_visible())

    def test_leftovers_need_a_visible_check_and_a_confirmation(self):
        items = [leftovers.Leftover(n, Path("/nowhere") / n, 1000, datetime(2026, 12, 1))
                 for n in ("org.a.Game", "org.a.Mail", "org.b.Game")]
        panel = leftovers_ui.LeftoversPanel()
        panel._render(items)
        self.assertEqual(panel._selected(), [])  # rien n'est coché d'avance
        self.assertFalse(panel.trash_btn.get_sensitive())
        panel._checks[0].set_active(True)
        panel._checks[1].set_active(True)
        panel.search.set_text("game")
        self.assertEqual(panel._selected(), [items[0]])
        self.assertIn("1 of 2", panel.total_label.get_text())
        with mock.patch.object(leftovers_ui.threading, "Thread") as thread:
            with mock.patch.object(panel, "_confirm", return_value=False):
                panel.trash_btn.clicked()
            thread.assert_not_called()
            with mock.patch.object(panel, "_confirm", return_value=True):
                panel.trash_btn.clicked()
            self.assertEqual(thread.call_args.kwargs["args"], ([items[0]],))
            self.assertFalse(panel.trash_btn.get_sensitive())
            with mock.patch.object(leftovers, "trash",
                                   return_value=[(items[0], RuntimeError("full"))]):
                panel._worker_trash([items[0]])
                run_pending()
        self.assertIn("full", panel.status_label.get_text())
        panel._render(items)  # les autres choix sont gardés
        panel.search.set_text("")
        self.assertEqual(panel._selected(), items[:2])

    def test_leftovers_error_is_not_nothing_found(self):
        panel = leftovers_ui.LeftoversPanel()
        with mock.patch.object(leftovers, "find", side_effect=RuntimeError("<boom>")):
            panel._worker_refresh()
            run_pending()
        label = panel.listbox.get_children()[0].get_child()
        self.assertIn("<boom>", label.get_text())
        self.assertTrue(panel.refresh_btn.get_sensitive())

    def test_update_never_touches_a_row_hidden_by_the_search(self):
        panel = update.UpdatePanel()
        panel._render_updates([("org.Gimp", "1", "2"), ("org.Vlc", "1", "2")])
        panel.search.set_text("vlc")
        self.assertEqual(panel._selected_refs(), ["org.Vlc"])
        panel._set_all(False)
        self.assertFalse(panel.update_selected_btn.get_sensitive())
        panel.search.set_text("")
        self.assertEqual(panel._selected_refs(), ["org.Gimp"])

    def test_dashboard_search_keeps_only_matching_sections(self):
        rts = [flatpak.Ref(f"org.gnome.Platform/x86_64/{v}", "org.gnome.Platform",
                           "x86_64", v, 1, "runtime") for v in ("49", "50")]
        app = flatpak.Ref("org.Vlc/x86_64/stable", "org.Vlc", "x86_64", "stable", 1, "app")
        panel = dashboard.Dashboard()
        usage = flatpak.Usage(runtimes=rts, apps=[app])

        def shown():
            return [[row[6] for row in section.iterchildren()] for section in panel.filtered]

        panel._render(usage)
        self.assertEqual(shown(), [[r.ref for r in rts], [app.ref]])
        panel.search.set_text("Platform 50")
        self.assertEqual(shown(), [[rts[1].ref]])
        panel._render(usage)
        self.assertEqual(shown(), [[rts[1].ref]])
        self.assertFalse(panel.no_match.get_visible())
        panel.search.set_text("nothing")
        self.assertEqual(shown(), [])
        self.assertTrue(panel.no_match.get_visible())
        panel.search.set_text("")
        self.assertEqual(len(shown()), 2)
        self.assertFalse(panel.no_match.get_visible())

    def test_sdk_setting_is_used(self):
        cfg = config.Config()
        cfg.purge.keep_dev_tools = False
        config.save(cfg)
        for panel in (purge.PurgePanel(), dashboard.Dashboard()):
            worker = getattr(panel, "_worker_refresh", None) or panel._worker
            with mock.patch.object(flatpak, "find_orphans", return_value=flatpak.Usage()) as find, \
                    mock.patch.object(flatpak, "list_usage", return_value={}):
                worker()
                run_pending()
            find.assert_called_once_with(False)

    def test_sdk_setting_refreshes_the_lists(self):
        changed = mock.Mock()
        panel = config_panel.ConfigPanel(on_purge_pref_changed=changed)
        panel.check_keep_dev.set_active(False)
        changed.assert_called_once_with()
        self.assertFalse(config.load().purge.keep_dev_tools)

    def test_orphans_are_red_in_dashboard(self):
        used, orphan = (flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
                        for n in ("a.b.Used", "a.b.Orphan"))
        panel = dashboard.Dashboard()
        panel._render(flatpak.Usage(runtimes=[used, orphan], orphans=[orphan]))
        rows = [(row[4], row[5]) for row in panel.store[0].iterchildren()]
        self.assertEqual(rows, [(None, False), (dashboard._ORPHAN_COLOR, True)])

    def test_dashboard_shows_the_apps_using_each_runtime(self):
        rts = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
               for n in ("a.Used", "a.Idle", "a.Sdk", "a.New")]
        app = flatpak.Ref("a.App/x86_64/1", "a.App", "x86_64", "1", 1, "app")
        panel = dashboard.Dashboard()

        def column():
            return [row[7] for row in panel.store[0].iterchildren()]

        panel._show_usage(rts, {})  # rien d'affiché : sans effet
        panel._render(flatpak.Usage(runtimes=rts, apps=[app]))
        searching = i18n.tr("dash_used_by_searching")
        self.assertEqual(column(), [searching] * 4)
        # a.New vient d'un rafraîchissement plus récent : encore en recherche
        panel._show_usage(rts[:3], {rts[0].ref: ["A", "B", "C", "D & <E>"],
                                    rts[1].ref: [], rts[2].ref: []})
        self.assertEqual(column(), ["A, B, C and 1 more", i18n.tr("dash_used_by_none"),
                                    i18n.tr("dash_used_by_dev_tool"), searching])
        self.assertEqual(panel.store[0].iterchildren().__next__()[8],
                         "A\nB\nC\nD &amp; &lt;E&gt;")
        self.assertIsNone(panel.store[1].iterchildren().__next__()[7])
        with mock.patch.object(flatpak, "find_orphans",
                               return_value=flatpak.Usage(runtimes=rts)), \
                mock.patch.object(flatpak, "list_usage", side_effect=RuntimeError("<boom>")):
            panel._worker()
            run_pending()
        self.assertEqual(column(), [i18n.tr("dash_used_by_unknown")] * 4)

    def test_help_mentions_the_mint_purge_only_when_active(self):
        for schedule in ("", "login"):
            with self.subTest(schedule=schedule), \
                    mock.patch.object(help.distro, "mint_purge_active", return_value=schedule):
                panel = help.HelpPanel()
                text = "\n".join(w.get_text() for w in panel._content.get_children())
                self.assertIn(i18n.tr("help_space"), text)
                self.assertEqual(i18n.tr("purge_removals_mint_login") in text, bool(schedule))

    def test_mintupdate_restart_result_is_shown(self):
        with mock.patch.object(config_panel.distro, "is_mint", return_value=True):
            panel = config_panel.ConfigPanel()
        for effect, key in ((None, "cfg_flash_mint_restarted"),
                            (config_panel.mintupdate.NotRunning, "cfg_flash_mint_not_running"),
                            (config_panel.mintupdate.Busy, "cfg_flash_mint_busy")):
            with self.subTest(key=key), \
                    mock.patch.object(config_panel.mintupdate, "restart", side_effect=effect):
                panel.btn_mint_restart.set_sensitive(False)
                panel._worker_mint_restart()
                run_pending()
                self.assertIn(i18n.tr(key), panel.info_label.get_text())
                self.assertTrue(panel.btn_mint_restart.get_sensitive())

    def test_removals_are_listed(self):
        panel = purge.PurgePanel()
        panel._show_removals([(datetime(2026, 12, 27, 6, 24, 19), "a.b.Platform/x86_64/25.08")])
        self.assertEqual(panel.removals_label.get_text(),
                         "2026-12-27 06:24   a.b.Platform/x86_64/25.08")
        self.assertIn("(1)", panel.removals_expander.get_label())
        panel._show_removals([], datetime(2026, 12, 20, 13, 16))
        self.assertIn("starts on 2026-12-20 13:16", panel.removals_label.get_text())
        panel._show_removals([])
        self.assertEqual(panel.removals_label.get_text(), i18n.tr("purge_removals_none"))
        panel._show_removals(None)
        self.assertEqual(panel.removals_label.get_text(), i18n.tr("purge_removals_unavailable"))

    def test_purge_panel_is_translated(self):
        def texts(widget):
            if isinstance(widget, Gtk.Label):
                yield widget.get_text()
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    yield from texts(child)

        shown = {}
        for lang in ("en", "fr"):
            i18n.set_language(lang)
            panel = purge.PurgePanel()
            panel._render(flatpak.Usage())
            shown[lang] = set(texts(panel)) - {""}
            for key in ("purge_title", "purge_explanation", "purge_no_orphans",
                        "purge_select_all", "purge_select_none", "purge_button"):
                self.assertIn(i18n.tr(key), shown[lang])
        self.assertFalse(shown["en"] & shown["fr"])


if __name__ == "__main__":
    unittest.main()
