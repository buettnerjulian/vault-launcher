import tempfile
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch
from pathlib import Path
import launcher as ui
import windows_user as user
from vault import Login


class Session(unittest.TestCase):
    def test_sap_status(self):
        w = self.w
        with patch.object(ui.QSystemTrayIcon, "show"):
            w.start(True, None)
        process = Mock()
        process.poll.side_effect = [None, 7]
        w.sap_process = process
        with patch.object(w.tray, "showMessage") as notify, patch.object(ui.QTimer, "singleShot") as timer:
            w.check_sap(process)
            notify.assert_not_called()
            timer.call_args.args[1]()
            self.assertIn("Exitcode 7", w.sap_result.text())
            notify.assert_called_once()
            notify.reset_mock()
            w.sap_process = Mock()
            w.sap_process.poll.return_value = 0
            w.check_sap(w.sap_process)
            self.assertIn("Exitcode 0", w.sap_result.text())
            notify.assert_not_called()

    def test_shortcut(self):
        from PySide6.QtGui import QKeyEvent
        w = self.w
        with patch.object(ui.QSystemTrayIcon, "show"):
            w.start(True, None)
        self.save(True, False)
        original = dict(w.sessions)
        with patch.object(w, "showNormal"), patch.object(w, "raise_"):
            w.configure()
        for kind in (ui.QEvent.KeyPress, ui.QEvent.KeyRelease):
            self.app.sendEvent(w.shortcut, QKeyEvent(kind, ui.Qt.Key_F9,
                                                    ui.Qt.ControlModifier | ui.Qt.ShiftModifier))
        self.assertEqual(w.shortcut.keySequence().toString(), "Ctrl+Shift+F9")
        self.assertTrue(w.apply_shortcut(), w.status.text())
        self.assertEqual(self.store.value("shortcut"), "Ctrl+Shift+F9")
        self.assertIn("Strg+Shift+F9", w.tray.toolTip())
        self.assertEqual(w.sessions, original)
        active = w.hot
        w.shortcut.setKeySequence(ui.QKeySequence("J"))
        self.assertFalse(w.apply_shortcut())
        w.shortcut.setKeySequence(ui.QKeySequence("Ctrl+Alt+9"))
        with patch.object(ui.win, "RegisterHotKey", return_value=0):
            w.unlock.click()
        self.assertIn("belegt", w.status.text())
        self.assertEqual(w.hot, active)
        self.assertEqual(w.sessions, original)
        w.cancel.click()
        self.assertEqual(w.shortcut.keySequence().toString(), "Ctrl+Shift+F9")
        with patch.object(w, "reveal") as show:
            ui.win.SendMessageW(w.handle, 0x312, active, 0)
            show.assert_called_once()
        w.exit_app()
        other = ui.Launcher()
        self.addCleanup(other.exit_app)
        self.assertTrue(other.hot)
        self.assertEqual(other.sequence.toString(), "Ctrl+Shift+F9")
        other.shortcut.clear()
        self.assertTrue(other.apply_shortcut())
        self.assertFalse(other.hot)
        self.assertEqual(self.store.value("shortcut"), "")

    def test_sap_picker(self):
        w = self.w
        w.sap.clear()
        item = Login("Vaultwarden", "Demo", "user", sap=("Q40", "100"))
        w.items = [item]
        w.pages.setCurrentIndex(1)
        w.refresh()
        with tempfile.TemporaryDirectory() as folder, patch("launcher.vault.launch") as launch, \
                patch.object(ui.QFileDialog, "getOpenFileName") as choose:
            path = Path(folder) / "sapshcut.exe"
            path.touch()
            choose.return_value = ("", "")
            w.open_item()
            launch.assert_not_called()
            choose.return_value = (str(path), "")
            w.open_item()
            launch.assert_called_once_with(item, str(path), False)
            self.assertEqual(self.store.value("sap"), str(path))
            w.open_item()
            self.assertEqual(choose.call_count, 2)

    def test_scoop_startup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "apps/vault-launcher/1.0.2.1/runtime/windows_user.py"
            updater = root / "apps/vault-launcher/current/Update.ps1"
            updater.parent.mkdir(parents=True)
            updater.touch()
            with patch.object(user, "__file__", str(script)), patch.object(user, "winreg") as reg:
                # Exercise the actual startup command without writing to the registry.
                self.startup_patch.stop()
                user.startup(True)
                self.assertIn(str(updater.resolve()), reg.SetValueEx.call_args.args[-1])
                self.assertIn(" -File ", reg.SetValueEx.call_args.args[-1])

    @classmethod
    def setUpClass(cls):
        cls.app = ui.QApplication.instance() or ui.QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = ui.QSettings(str(Path(temp.name) / "demo.ini"), ui.QSettings.IniFormat)
        factory = patch("launcher.QSettings", return_value=self.store)
        factory.start().NoError = self.store.Status.NoError
        self.addCleanup(factory.stop)
        startup = patch("windows_user.startup")
        self.startup_patch = startup
        self.startup = startup.start()
        self.addCleanup(startup.stop)
        for name, factory, source in (("keepass", "KeePassSession", "KeePass"),
                                      ("bitwarden", "bitwarden_session", "Vaultwarden")):
            mock = patch("vault." + factory)
            setattr(self, name, mock.start())
            getattr(self, name).return_value.read.return_value = [Login(source, "Demo", "Test")]
            self.addCleanup(mock.stop)
        self.w = ui.Launcher()
        self.addCleanup(self.w.exit_app)

    def finish(self):
        for f in self.w.pending.values():
            f.exception(timeout=3)
        self.w.collect()

    def save(self, kp, bw):
        w = self.w
        w.kp.setChecked(kp)
        w.bw.setChecked(bw)
        w.db.setText("test.kdbx")
        w.server.setText("https://vault.example.org")
        w.email.setText("user@example.org")
        w.kpass.setText("demo-kp")
        w.bpass.setText("demo-bw")
        w.otp.setText("123456")
        w.unlock.click()
        self.finish()

    def test_keepass(self):
        self.save(True, False)
        w = self.w
        self.assertNotIn("demo-kp", str(self.store.value("protected/KeePass")))
        ui.win.SendMessageW(w.handle, 0x2B1, 7, 0)
        self.assertFalse(w.items)
        ui.win.SendMessageW(w.handle, 0x2B1, 8, 0)
        self.finish()
        self.assertEqual(len(w.items), 1)
        self.keepass.assert_called_with("test.kdbx", "", "demo-kp")
        self.bitwarden.assert_not_called()
        w.lock()
        w.resume()
        self.assertFalse(w.pending)
        w.auto.setChecked(False)
        self.assertFalse(self.store.contains("protected/KeePass"))

    def test_windows_unlock_offline(self):
        w = self.w
        login = Login("Vaultwarden", "SAP", "demo", sap=("PRD", "100"), password="dummy")
        self.bitwarden.return_value.read.return_value = [login]
        self.save(False, True)
        session = w.sessions["Vaultwarden"]
        session.read.side_effect = OSError("offline")
        for event in (7, 4, 7):
            ui.win.SendMessageW(w.handle, 0x2B1, event, 0)
        self.assertFalse(w.items)
        self.assertFalse(w.sessions)
        self.assertNotIn(b"dummy", w.suspended[1])
        ui.win.SendMessageW(w.handle, 0x2B1, 8, 0)
        self.assertEqual(w.table.currentItem().login, login)
        self.finish()
        self.assertEqual(w.items, [login])
        self.assertIs(w.sessions["Vaultwarden"], session)
        self.bitwarden.assert_called_once()
        w.lock()
        w.suspend()
        w.resume()
        self.assertFalse(w.sessions or w.pending or w.items)

    def test_settings_keeps_sessions(self):
        self.save(True, True)
        w = self.w
        original = dict(w.sessions)
        w.query.setText("test")
        with patch.object(w, "showNormal"), patch.object(w, "raise_"):
            w.configure()
            w.server.setText("https://changed.example.org")
            w.auto.setChecked(False)
            w.sync("Vaultwarden")
            self.finish()
            self.assertEqual(w.pages.currentIndex(), 0)
            self.assertEqual(w.sessions, original)
            w.cancel.click()
            self.assertEqual(w.server.text(), "https://vault.example.org")
            self.assertTrue(w.auto.isChecked())
            self.assertTrue(self.store.contains("protected/Vaultwarden"))
            self.assertEqual(w.query.text(), "test")
            w.configure()
            w.pw.setChecked(True)
            w.unlock.click()
            self.assertEqual(w.pages.currentIndex(), 1)
            self.assertEqual(w.sessions, original)
            w.configure()
            w.kp.setChecked(False)
            w.unlock.click()
            self.assertEqual(set(w.sessions), {"Vaultwarden"})
            self.assertEqual(len(w.items), 1)
            self.bitwarden.assert_called_once()
            self.keepass.assert_called_once()

    def test_lock_during_settings(self):
        self.save(False, True)
        w = self.w
        with patch.object(w, "showNormal"), patch.object(w, "raise_"):
            w.configure()
        w.bpass.setText("discard")
        w.bw.setChecked(False)
        w.suspend()
        self.assertEqual(w.bpass.text(), "")
        w.resume()
        self.finish()
        self.assertEqual(w.pages.currentIndex(), 1)
        self.assertTrue(w.bw.isChecked())
        self.bitwarden.assert_called_once()

    def test_vaultwarden(self):
        self.save(False, True)
        window = ui.Launcher()
        self.addCleanup(window.exit_app)
        window.resume()
        window.pending["Vaultwarden"].result(timeout=3)
        window.collect()
        self.bitwarden.assert_called_with("demo-bw", "https://vault.example.org", "user@example.org", "")
        self.keepass.assert_not_called()
        window.clear_session()
        window.server.setText("https://other.example.org")
        window.resume()
        self.assertFalse(window.pending)

    def test_both(self):
        self.save(True, True)
        self.assertEqual(len(self.w.items), 2)
        self.assertFalse(self.w.idle.isActive())
        self.w.clear_session()
        self.bitwarden.side_effect = OSError()
        self.w.resume()
        self.finish()
        self.assertEqual(len(self.w.items), 1)
        self.assertIn("Vaultwarden", self.w.status.text())

    def test_refresh_preserves_target_for_shared_id(self):
        self.save(False, True)
        w = self.w
        for index in range(4):
            w.items = [Login("Vaultwarden", "Portal", "demo", "https://example.org", uid="both"),
                       Login("Vaultwarden", "Portal", "demo", "https://example.org/other", uid="both"),
                       Login("Vaultwarden", "Portal", "demo", sap=("PRD", "100"), uid="both"),
                       Login("Vaultwarden", "Portal", "demo", sap=("PRD", "100"), sysname="ERP", uid="both")]
            w.refresh()
            self.assertEqual(w.table.topLevelItemCount(), 4)
            w.table.setCurrentItem(w.table.topLevelItem(index))
            previous = w.table.currentItem().login
            w.items = [replace(item, title="Renamed") for item in reversed(w.items)]
            w.refresh(preserve=True)
            self.assertEqual(w.table.currentItem().login.target_key, previous.target_key)
            self.assertEqual(w.table.currentItem().login.title, "Renamed")

    def mock_clipboard(self):
        factory = patch("launcher.QApplication.clipboard")
        clipboard = factory.start().return_value
        self.addCleanup(factory.stop)
        self.addCleanup(self.w.clear_copied_password)
        clipboard.ownsClipboard.return_value = True
        clipboard.setMimeData.side_effect = lambda data: setattr(clipboard.mimeData, "return_value", data)
        return clipboard

    def test_copy_password_and_timeout(self):
        w = self.w
        clipboard = self.mock_clipboard()
        self.assertFalse(w.copy_button.isEnabled())
        self.assertEqual(w.copy_button.shortcut().toString(), "Ctrl+Shift+C")
        w.items = [Login("Vaultwarden", "Portal", "demo", "https://example.org", password="Päss & $"),
                   Login("KeePass", "SAP", "demo", sap=("EK1", "100"), password="secret2"),
                   Login("KeePass", "Test", "demo")]
        w.pages.setCurrentIndex(1)
        w.refresh()
        self.assertTrue(w.copy_button.isEnabled())
        with patch("launcher.vault.launch") as launch:
            w.copy_button.click()
            launch.assert_not_called()
        data = clipboard.mimeData()
        self.assertEqual(data.text(), "Päss & $")
        self.assertTrue(data.hasFormat(ui.PRIVATE_CLIPBOARD))
        self.assertNotIn(data.text(), w.status.text())
        self.assertTrue(w.clipboard_timer.isActive())
        self.assertEqual(w.clipboard_timer.interval(), 30000)
        w.table.setCurrentItem(w.table.topLevelItem(1))
        w.copy_button.click()
        self.assertEqual(clipboard.mimeData().text(), "secret2")
        self.assertNotEqual(data.data(ui.PRIVATE_CLIPBOARD), clipboard.mimeData().data(ui.PRIVATE_CLIPBOARD))
        w.clipboard_timer.timeout.emit()
        clipboard.clear.assert_called_once()
        self.assertFalse(w.clipboard_timer.isActive())
        w.table.setCurrentItem(w.table.topLevelItem(2))
        self.assertFalse(w.copy_button.isEnabled())
        w.query.setText("missing")
        self.assertFalse(w.copy_button.isEnabled())
        w.copy_password()
        self.assertEqual(clipboard.setMimeData.call_count, 2)

    def test_clipboard_replaced_and_locked(self):
        w = self.w
        clipboard = self.mock_clipboard()
        self.bitwarden.return_value.read.return_value = [Login("Vaultwarden", "Demo", "Test", password="secret")]
        self.save(False, True)
        w.copy_button.click()
        clipboard.ownsClipboard.return_value = False
        w.clipboard_timer.timeout.emit()
        clipboard.clear.assert_not_called()
        clipboard.ownsClipboard.return_value = True
        w.copy_button.click()
        clipboard.mimeData.return_value = ui.QMimeData()
        w.clear_copied_password()
        clipboard.clear.assert_not_called()
        w.copy_button.click()
        w.suspend()
        clipboard.clear.assert_called_once()
        self.assertFalse(w.copy_button.isEnabled())
        w.resume()
        self.finish()
        w.copy_button.click()
        self.assertEqual(clipboard.mimeData().text(), "secret")
        w.lock()
        self.assertEqual(clipboard.clear.call_count, 2)
        self.assertFalse(w.clipboard_timer.isActive())
        self.assertFalse(w.copy_button.isEnabled())

    def test_copy_failed(self):
        w = self.w
        clipboard = self.mock_clipboard()
        w.items = [Login("Vaultwarden", "Demo", "Test", password="secret")]
        w.pages.setCurrentIndex(1)
        w.refresh()
        with patch("windows_user.transform", side_effect=OSError()):
            w.copy_button.click()
        clipboard.setMimeData.assert_not_called()
        self.assertIn("entschlüsselt", w.status.text())
        clipboard.ownsClipboard.return_value = False
        w.copy_button.click()
        self.assertIn("nicht kopiert", w.status.text())
        self.assertFalse(w.clipboard_timer.isActive())

    def test_refresh(self):
        self.save(True, True)
        w = self.w
        self.assertTrue(all(timer.isActive() for timer in w.timers.values()))
        w.query.setText("test")
        selected = w.table.currentItem().login
        reader = self.bitwarden.return_value.read
        reader.side_effect = OSError()
        w.timers["Vaultwarden"].timeout.emit()
        self.finish()
        self.assertEqual(len(w.items), 2)
        self.assertIn("fehlgeschlagen", w.status.text())
        reader.side_effect = None
        reader.return_value = [Login("Vaultwarden", "A", "Test"), Login("Vaultwarden", "Demo", "Test")]
        w.timers["Vaultwarden"].timeout.emit()
        self.finish()
        self.assertEqual(w.query.text(), "test")
        self.assertEqual(w.table.currentItem().login, selected)
        self.assertEqual(w.table.topLevelItemCount(), 3)
        self.assertNotIn("fehlgeschlagen", w.status.text())
        reader.return_value = []
        w.sync("Vaultwarden")
        self.finish()
        self.assertEqual([i.source for i in w.items], ["KeePass"])
        w.sync("KeePass")
        w.lock()
        self.finish()
        self.assertFalse(w.items)
        self.assertFalse(w.sessions)
        self.assertFalse(any(timer.isActive() for timer in w.timers.values()))

    def test_no_idle_reset(self):
        self.w.auto.setChecked(False)
        self.save(True, False)
        with patch.object(self.w.idle, "start") as reset:
            self.keepass.return_value.read.return_value = []
            self.w.sync("KeePass")
            self.finish()
            reset.assert_not_called()
        self.assertFalse(self.w.items)

    def test_tray(self):
        with patch.object(ui.QSystemTrayIcon, "show"):
            self.w.start(True, None)
        self.startup.assert_called_once_with(True)
        self.assertFalse(self.w.tray.icon().pixmap(16, 16).isNull())
        self.assertFalse(self.w.windowIcon().pixmap(48, 48).isNull())
        self.assertFalse(self.w.sync_action.isEnabled())
        self.assertIn("deaktiviert", self.w.history_actions["KeePass"].text())
        self.assertTrue(self.w.isHidden())
        self.w.autostart.setChecked(False)
        self.startup.assert_called_with(False)

    def test_manual_update(self):
        w = self.w
        with patch.object(ui.QSystemTrayIcon, "show"):
            w.start(True, None)
        self.save(True, True)
        previous = w.last_success.copy()
        self.assertEqual(set(previous), {"KeePass", "Vaultwarden"})
        self.assertTrue(w.sync_action.isEnabled())
        self.bitwarden.return_value.read.side_effect = OSError()
        with patch.object(ui.QSystemTrayIcon, "showMessage") as message, patch("launcher.datetime") as clock:
            clock.now.return_value.astimezone.return_value.strftime.return_value = "01.01.2030 12:34:56"
            w.sync_action.trigger()
            self.assertFalse(w.sync_action.isEnabled())
            self.finish()
            message.assert_called_once()
        self.keepass.return_value.read.assert_called_with(force=True)
        self.assertIn("12:34:56", w.history_actions["KeePass"].text())
        self.assertEqual(w.last_success["Vaultwarden"], previous["Vaultwarden"])
        reopened = ui.Launcher()
        self.addCleanup(reopened.exit_app)
        self.assertEqual(w.last_success, reopened.last_success)
        self.assertIn("Fehler", w.history_actions["Vaultwarden"].text())
        self.assertTrue(w.sync_action.isEnabled())
        w.lock()
        self.assertFalse(w.sync_action.isEnabled())
        self.assertIn("12:34:56", w.history_actions["KeePass"].text())

    def test_manual_during_check(self):
        w = self.w
        self.save(True, False)
        self.keepass.return_value.read.return_value = None
        before = w.last_success.copy()
        w.sync("KeePass")
        w.sync_now()
        self.finish()
        self.assertEqual(before, w.last_success)
        self.assertIn("KeePass", w.pending)
        self.finish()
        self.keepass.return_value.read.assert_called_with(force=True)
        self.assertFalse(w.manual_sync)
        self.bitwarden.assert_not_called()
