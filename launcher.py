import ctypes as c
from ctypes.wintypes import MSG, HWND
import os
import shutil
import hashlib
import html
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Qt, QTimer, QSettings, QEvent, QMimeData
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QCheckBox, QFileDialog, QTreeWidget, QTreeWidgetItem,
    QHeaderView, QStackedWidget, QKeySequenceEdit)
from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QKeySequence
import windows_user
import vault

win = c.windll.user32
wts = c.windll.wtsapi32
pool = ThreadPoolExecutor(2)
DEFAULT_SHORTCUT = "Ctrl+Alt+J"
PRIVATE_CLIPBOARD = 'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"'
COPY_SECONDS = 30


def windows_shortcut(sequence):
    if sequence.count() != 1:
        return None
    chord = sequence[0]
    key, mods = chord.key(), chord.keyboardModifiers()
    flags = sum(bit for modifier, bit in ((Qt.AltModifier, 1), (Qt.ControlModifier, 2),
                                         (Qt.ShiftModifier, 4), (Qt.MetaModifier, 8))
                if mods & modifier)
    if key == Qt.Key_F12:
        return None
    if mods & Qt.KeypadModifier:
        if flags & (1 | 2 | 8) and Qt.Key_0 <= key <= Qt.Key_9:
            return flags | 0x4000, 0x60 + int(key) - int(Qt.Key_0)
        return None
    if Qt.Key_F1 <= key <= Qt.Key_F24:
        vk = 0x70 + int(key) - int(Qt.Key_F1)
    elif not flags & (1 | 2 | 8):
        return None  # Never take over ordinary typing or Shift + letter.
    elif Qt.Key_A <= key <= Qt.Key_Z or Qt.Key_0 <= key <= Qt.Key_9:
        vk = int(key)
    else:
        vk = {Qt.Key_Space: 0x20, Qt.Key_PageUp: 0x21, Qt.Key_PageDown: 0x22,
              Qt.Key_End: 0x23, Qt.Key_Home: 0x24, Qt.Key_Left: 0x25, Qt.Key_Up: 0x26,
              Qt.Key_Right: 0x27, Qt.Key_Down: 0x28, Qt.Key_Insert: 0x2D,
              Qt.Key_Delete: 0x2E, Qt.Key_Return: 0x0D, Qt.Key_Backspace: 0x08}.get(key)
        if not vk:
            return None
    return flags | 0x4000, vk  # MOD_NOREPEAT


def initial_read(source, *args):
    session = (vault.KeePassSession if source == "KeePass" else vault.bitwarden_session)(*args)
    return session, session.read()


def row(layout, *controls):
    line = QHBoxLayout()
    for control in controls:
        line.addWidget(control)
    layout.addLayout(line)


def button(text, action):
    b = QPushButton(text)
    b.clicked.connect(action)
    return b


class Launcher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vault Launcher")
        self.resize(850, 480)
        self.settings = QSettings("Tresorsuche", "Launcher")
        self.tray = None
        self.manual = False
        self.suspended = None
        self.editing = None
        self.staged = {}
        self.errors = []
        self.items = []
        self.pending = {}
        self.sessions = {}
        self.sync_errors = {}
        self.history_keys = {}
        self.last_success = {}
        self.manual_sync = set()
        self.force_after_check = False
        self.timers = {}
        for source, interval in (("KeePass", 3000), ("Vaultwarden", 60000)):
            timer = QTimer(self, interval=interval, singleShot=True)
            timer.timeout.connect(lambda name=source: self.sync(name))
            self.timers[source] = timer
        self.exiting = False
        self.idle = QTimer(self, singleShot=True, interval=300000)
        self.idle.timeout.connect(self.lock)
        self.clipboard_token = None
        self.clipboard_timer = QTimer(self, singleShot=True, interval=COPY_SECONDS * 1000)
        self.clipboard_timer.timeout.connect(self.clear_copied_password)
        self.poll = QTimer(self, interval=100)
        self.poll.timeout.connect(self.collect)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 18, 22, 18)
        title = QLabel("Tresorsuche")
        title.setStyleSheet("font-size:23px;font-weight:600")
        self.shortcut_label = QLabel()
        row(outer, title, self.shortcut_label, button("Sperren", self.lock),
            button("Beenden", self.exit_app))
        self.pages = QStackedWidget()
        outer.addWidget(self.pages)
        setup, main = QWidget(), QWidget()
        self.pages.addWidget(setup)
        self.pages.addWidget(main)
        form = QVBoxLayout(setup)
        self.shortcut = QKeySequenceEdit()
        self.shortcut.setMaximumSequenceLength(1)
        self.shortcut.setClearButtonEnabled(True)
        self.shortcut.setToolTip("Kombination drücken oder zum Deaktivieren leeren")
        row(form, QLabel("Globaler Shortcut"), self.shortcut, button("Shortcut übernehmen", self.apply_shortcut))
        self.kp = QCheckBox("KeePass")
        self.kp.setChecked(self.settings.value("kp", False, bool))
        form.addWidget(self.kp)
        self.db = self.pathfield(form, "db", "KeePass-Datenbank", "*.kdbx")
        self.key = self.pathfield(form, "key", "Schlüsseldatei (optional)", "*")
        self.kpass = QLineEdit(placeholderText="KeePass-Masterpasswort", echoMode=QLineEdit.Password)
        form.addWidget(self.kpass)
        self.bw = QCheckBox("Vaultwarden")
        self.bw.setChecked(self.settings.value("bw", False, bool))
        form.addWidget(self.bw)
        self.bpass = QLineEdit(placeholderText="Vaultwarden-Masterpasswort", echoMode=QLineEdit.Password)
        self.server = QLineEdit(self.settings.value("server", ""), placeholderText="https://vault.example.org")
        self.email = QLineEdit(self.settings.value("email", ""), placeholderText="E-Mail")
        for source in self.timers:
            self.restore_history(source)
        self.otp = QLineEdit(placeholderText="Authenticator-Code (optional)", echoMode=QLineEdit.Password)
        row(form, self.server, self.email)
        row(form, self.bpass, self.otp)
        self.bw.toggled.connect(self.account_enabled)
        self.account_enabled(self.bw.isChecked())
        form.addWidget(QLabel("SAP GUI  ·  sapshcut.exe"))
        self.sap = self.pathfield(form, "sap", "SAP-Programm auswählen", "sapshcut.exe")
        if not self.sap.text():
            for env in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
                if not os.getenv(env):
                    continue
                path = Path(os.environ[env]) / "SAP/FrontEnd/SAPgui/sapshcut.exe"
                if path.is_file():
                    self.sap.setText(str(path))
                    break
        self.pw = QCheckBox("SAP-Passwort übergeben (in der Prozessbefehlszeile sichtbar)")
        self.pw.setChecked(self.settings.value("pw", False, bool))
        form.addWidget(self.pw)
        self.autostart = QCheckBox("Mit Windows starten")
        self.autostart.setChecked(self.settings.value("autostart", True, bool))
        self.autostart.toggled.connect(self.update_startup)
        self.auto = QCheckBox("Passwörter für Windows-Anmeldung speichern und automatisch entsperren")
        self.auto.setChecked(self.settings.value("auto", True, bool))
        self.auto.toggled.connect(self.remember_changed)
        form.addWidget(self.autostart)
        form.addWidget(self.auto)
        self.unlock = button("Speichern und entsperren", self.load)
        self.cancel = button("Zurück zur Suche", self.cancel_settings)
        self.cancel.hide()
        row(form, self.cancel, self.unlock)
        for edit in (self.bpass, self.kpass, self.otp):
            edit.returnPressed.connect(self.unlock.click)
        content = QVBoxLayout(main)
        self.query = QLineEdit(placeholderText="Titel, Benutzer, Domain oder SAP-System suchen …")
        self.query.setStyleSheet("font-size:18px;padding:10px")
        self.query.textChanged.connect(self.refresh)
        self.query.returnPressed.connect(self.open_item)
        self.query.installEventFilter(self)
        content.addWidget(self.query)
        self.table = QTreeWidget()
        self.table.setHeaderLabels(["Eintrag", "Benutzer", "Ziel", "Quelle"])
        self.table.setRootIsDecorated(False)
        self.table.header().setStretchLastSection(False)
        self.table.header().setSectionResizeMode(2, QHeaderView.Stretch)
        for column, width in ((0, 170), (1, 145), (3, 110)):
            self.table.setColumnWidth(column, width)
        self.table.itemActivated.connect(self.open_item)
        content.addWidget(self.table)
        self.copy_button = button("Passwort kopieren  (Strg+Umschalt+C)", self.copy_password)
        self.copy_button.setShortcut(QKeySequence("Ctrl+Shift+C"))
        self.copy_button.setEnabled(False)
        self.table.currentItemChanged.connect(self.update_copy_button)
        row(content, QLabel("↑ ↓  Auswählen     ↵  Öffnen     Esc  Ausblenden"), self.copy_button)
        self.status = QLabel()
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.handle = HWND(int(self.winId()))
        self.hot = 0
        self.sequence = QKeySequence(self.settings.value("shortcut", DEFAULT_SHORTCUT, str))
        self.shortcut.setKeySequence(self.sequence)
        binding = windows_shortcut(self.sequence)
        if binding and win.RegisterHotKey(self.handle, 1, *binding):
            self.hot = 1
        self.show_shortcut()
        self.watch = wts.WTSRegisterSessionNotification(self.handle, 0)
        if not self.watch:
            self.status.setText("Windows-Sitzungssperre nicht verfügbar. Bitte manuell sperren.")

    def show_shortcut(self):
        text = self.sequence.toString().replace("Ctrl+", "Strg+").replace("Meta+", "Win+")
        if not self.hot:
            text = text + " nicht verfügbar" if text else "Shortcut deaktiviert"
        self.shortcut_label.setText(text)
        if self.tray:
            self.tray.setToolTip("Tresorsuche · " + text)

    def apply_shortcut(self):
        sequence = self.shortcut.keySequence()
        if sequence == self.sequence and self.hot:
            self.status.setText("Shortcut bereits aktiv.")
            return True
        new_id = 0
        if not sequence.isEmpty():
            binding = windows_shortcut(sequence)
            if not binding:
                self.status.setText("Bitte Strg, Alt oder Win mit Buchstabe, Zahl oder Leertaste kombinieren "
                                    "oder eine Funktionstaste außer F12 wählen.")
                return False
            # Keep the active shortcut until Windows accepts the replacement.
            new_id = 2 if self.hot == 1 else 1
            if not win.RegisterHotKey(self.handle, new_id, *binding):
                self.status.setText("Shortcut belegt oder von Windows reserviert. Bitte eine andere Kombination wählen.")
                return False
        if self.hot:
            win.UnregisterHotKey(self.handle, self.hot)
        self.hot, self.sequence = new_id, sequence
        self.settings.setValue("shortcut", sequence.toString())
        self.settings.sync()
        self.show_shortcut()
        self.status.setText("Shortcut gespeichert." if new_id else "Shortcut deaktiviert. Öffnen über das Tray-Symbol.")
        return True

    def update_startup(self, enabled):
        if self.editing is not None:
            return
        try:
            windows_user.startup(enabled)
            self.settings.setValue("autostart", enabled)
        except OSError:
            self.status.setText("Autostart konnte nicht geändert werden. Windows-Richtlinien und Pfadlänge prüfen.")

    def remember_changed(self, enabled):
        if self.editing is not None:
            return
        self.settings.setValue("auto", enabled)
        if not enabled:
            self.settings.remove("protected")
            self.settings.sync()
            self.status.setText("Gespeicherte Masterpasswörter entfernt.")

    def start(self, background, event):
        self.update_startup(self.autostart.isChecked())
        icon = QIcon(str(Path(__file__).with_name("vault.ico")))
        QApplication.instance().setWindowIcon(icon)
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.show_shortcut()
        menu = QMenu(self)
        menu.addAction("Öffnen", self.reveal)
        self.sap_result = menu.addAction("SAP Shortcut · noch nicht gestartet")
        self.sap_result.setEnabled(False)
        self.sync_action = menu.addAction("Jetzt aktualisieren", self.sync_now)
        menu.addSection("Zuletzt erfolgreich aktualisiert")
        self.history_actions = {}
        for source in self.timers:
            action = menu.addAction(source)
            action.setEnabled(False)
            self.history_actions[source] = action
        menu.addSeparator()
        menu.aboutToShow.connect(self.update_menu)
        self.update_menu()
        menu.addAction("Einstellungen", self.configure)
        menu.addAction("Sperren", self.lock)
        menu.addSeparator()
        menu.addAction("Beenden", self.exit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_click)
        self.tray.show()
        self.signal_timer = QTimer(self, interval=400)
        self.signal_timer.timeout.connect(lambda: self.reveal() if
            c.windll.kernel32.WaitForSingleObject(event, 0) == 0 else None)
        self.signal_timer.start()
        self.resume()
        if not background or (not self.hot and not QSystemTrayIcon.isSystemTrayAvailable()):
            self.reveal()

    def update_menu(self):
        if not self.tray:
            return
        self.sync_action.setEnabled(bool(self.sessions) and not self.manual_sync)
        self.sync_action.setText("Aktualisierung läuft …" if self.manual_sync else "Jetzt aktualisieren")
        for name, toggle in (("KeePass", self.kp), ("Vaultwarden", self.bw)):
            value = self.last_success.get(name, "noch nie")
            if not toggle.isChecked():
                value = "deaktiviert"
            elif name in self.pending:
                value += " · lädt …"
            elif name not in self.sessions:
                value += " · gesperrt"
            elif name in self.sync_errors:
                value += " · Fehler"
            self.history_actions[name].setText(f"{name}   {value}")

    def restore_history(self, source):
        if source == "KeePass":
            identity = self.db.text() + "\0" + self.key.text()
        else:
            identity = self.server.text().strip().rstrip("/") + "\0" + self.email.text().strip().casefold()
        context = source + "\0" + identity
        history = "lastUpdate/" + hashlib.sha256(context.encode()).hexdigest()
        self.history_keys[source] = history
        self.last_success[source] = self.settings.value(history, "noch nie")
        return context

    def record_success(self, source):
        stamp = datetime.now().astimezone().strftime("%d.%m.%Y %H:%M:%S")
        self.last_success[source] = stamp
        self.settings.setValue(self.history_keys[source], stamp)

    def sync_now(self):
        if not self.sessions or self.manual_sync:
            return
        self.manual_sync = set(self.sessions)
        for source in self.sessions:
            if source == "KeePass" and source in self.pending:
                self.force_after_check = True
            else:
                self.sync(source, force=True)
        self.update_menu()

    def tray_click(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.reveal()

    def reveal(self, checked=False, *, settings=False):
        if not settings:
            self.cancel_settings()
        self.showNormal()
        # A Windows SW_HIDE startup hint can swallow Qt's first show request.
        # In that case Qt already thinks the window is visible.
        if self.isVisible() and (not win.IsWindowVisible(self.handle) or win.IsIconic(self.handle)):
            win.ShowWindow(self.handle, 9)  # SW_RESTORE
        if not any(screen.availableGeometry().intersects(self.frameGeometry())
                   for screen in QApplication.screens()):
            screen = QApplication.primaryScreen()
            if screen:
                self.move(screen.availableGeometry().center() - self.rect().center())
        self.raise_()
        self.activateWindow()
        win.SetForegroundWindow(self.handle)
        self.focus_input()

    def configure(self):
        if self.sessions and self.editing is None and not (self.pending.keys() - self.sessions.keys()):
            self.editing = {box: box.isChecked() for box in
                            (self.kp, self.bw, self.pw, self.auto, self.autostart)}
            self.editing.update({edit: edit.text() for edit in
                                 (self.db, self.key, self.server, self.email, self.sap)})
            self.pages.setCurrentIndex(0)
            self.cancel.show()
            self.unlock.setText("Speichern")
            self.status.setText("Offene Tresore bleiben aktiv. Passwortfelder für unveränderte Zugänge leer lassen.")
        self.reveal(settings=True)

    def finish_settings(self):
        self.editing = None
        self.cancel.hide()
        self.unlock.setText("Speichern und entsperren")

    def target_count(self):
        return "1 Ziel" if len(self.items) == 1 else f"{len(self.items)} Ziele"

    def cancel_settings(self):
        self.shortcut.setKeySequence(self.sequence)
        if self.editing is None:
            return
        for widget, value in self.editing.items():
            if isinstance(widget, QCheckBox):
                widget.setChecked(value)
            else:
                widget.setText(value)
        for edit in (self.kpass, self.bpass, self.otp):
            edit.clear()
        self.finish_settings()
        self.pages.setCurrentIndex(1)
        self.refresh(preserve=True)
        self.status.setText(" · ".join([self.target_count(), *self.sync_errors.values()]))
        self.focus_input()

    def suspend(self):
        self.hide()
        self.cancel_settings()
        if self.suspended is not None:
            return
        saved = None
        if self.auto.isChecked() and self.sessions and not self.manual:
            try:
                payload = json.dumps([asdict(item) for item in self.items]).encode()
                saved = (dict(self.sessions), windows_user.transform(payload, "VaultLauncher/Lock"))
            except OSError:
                pass  # Fall back to the normal Windows-protected credentials.
        self.clear_session()
        self.suspended = saved

    def resume(self):
        if self.manual or not self.auto.isChecked():
            return
        if self.suspended is not None:
            sessions, protected = self.suspended
            self.suspended = None
            try:
                data = json.loads(windows_user.transform(protected, "VaultLauncher/Lock", True))
                for item in data:
                    item["sap"] = tuple(item["sap"])
                self.items = [vault.Login(**item) for item in data]
            except (OSError, ValueError):
                self.items.clear()
            else:
                self.sessions = sessions
                self.pages.setCurrentIndex(1)
                self.refresh()
                self.status.setText("Sitzung fortgesetzt · Aktualisierung läuft …")
                for name in self.sessions:
                    self.sync(name, force=True)
                self.update_menu()
        if self.kp.isChecked() or self.bw.isChecked():
            self.load(automatic=True)

    def account_enabled(self, enabled):
        for edit in (self.server, self.email, self.bpass, self.otp):
            edit.setEnabled(enabled)

    def pathfield(self, layout, key, hint, pattern):
        edit = QLineEdit(self.settings.value(key, ""), placeholderText=hint)
        def select():
            name = QFileDialog.getOpenFileName(self, hint, "", pattern)[0]
            if name:
                edit.setText(name)
                if key != "sap":
                    self.kp.setChecked(True)
        row(layout, edit, button("Auswählen", select))
        return edit

    def nativeEvent(self, kind, message):
        msg = MSG.from_address(int(message))
        if msg.message == 0x312 and self.hot and msg.wParam == self.hot:
            self.reveal()
            return True, 0
        if msg.message == 0x2B1 and msg.wParam in (2, 4, 7):
            self.suspend()
        elif msg.message == 0x2B1 and msg.wParam == 8:
            self.resume()
        return super().nativeEvent(kind, message)

    def focus_input(self):
        edit = self.query if self.pages.currentIndex() else (self.kpass if self.kp.isChecked() else self.bpass)
        edit.setFocus()
        edit.selectAll()

    def exit_app(self):
        self.exiting = True
        if self.tray:
            self.tray.hide()
            QApplication.instance().quit()
        self.close()

    def closeEvent(self, event):
        if (self.hot or self.tray) and not self.exiting:
            event.ignore()
            self.dismiss()
        else:
            self.lock()
            if self.hot:
                win.UnregisterHotKey(self.handle, self.hot)
                self.hot = 0
            if self.watch:
                wts.WTSUnRegisterSessionNotification(self.handle)
            event.accept()

    def dismiss(self):
        self.cancel_settings()
        self.query.clear()
        self.kpass.clear()
        self.otp.clear()
        self.bpass.clear()
        if self.hot or self.tray:
            self.hide()
        else:
            self.showMinimized()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            if self.editing is not None:
                self.cancel_settings()
            else:
                self.dismiss()
        else:
            super().keyPressEvent(event)

    def eventFilter(self, obj, event):
        if obj is self.query and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Down, Qt.Key_Up):
            index = self.table.indexOfTopLevelItem(self.table.currentItem())
            index += 1 if event.key() == Qt.Key_Down else -1
            if 0 <= index < self.table.topLevelItemCount():
                self.table.setCurrentItem(self.table.topLevelItem(index))
            if not self.auto.isChecked():
                self.idle.start()
            return True
        return super().eventFilter(obj, event)

    def lock(self):
        self.manual = True
        self.clear_session()
        self.status.setText("Manuell gesperrt. Zum Entsperren Masterpasswort erneut eingeben.")

    def clear_session(self):
        self.clear_copied_password()
        self.cancel_settings()
        self.suspended = None
        self.manual_sync.clear()
        self.force_after_check = False
        self.staged.clear()
        for timer in self.timers.values():
            timer.stop()
        self.sessions.clear()
        self.sync_errors.clear()
        for task in self.pending.values():
            task.cancel()
        self.pending.clear()
        self.update_menu()
        self.poll.stop()
        self.idle.stop()
        self.items.clear()
        self.table.clear()
        self.pages.setCurrentIndex(0)
        self.pages.widget(0).setEnabled(True)
        for edit in (self.query, self.kpass, self.bpass, self.otp):
            edit.clear()
        self.status.setText("Gesperrt")
        self.focus_input()

    def load(self, checked=False, *, automatic=False):
        if self.pending.keys() - self.sessions.keys() or self.suspended is not None:
            return
        if not automatic and self.shortcut.keySequence() != self.sequence and not self.apply_shortcut():
            return
        if self.editing is not None:
            if automatic:
                return
            previous = self.editing
            self.finish_settings()
            if previous[self.auto] != self.auto.isChecked():
                self.remember_changed(self.auto.isChecked())
            if previous[self.autostart] != self.autostart.isChecked():
                self.update_startup(self.autostart.isChecked())
        elif self.sessions and not automatic:
            return
        if not automatic:
            for key in ("kp", "bw", "pw", "auto"):
                self.settings.setValue(key, getattr(self, key).isChecked())
            for key in ("db", "key", "sap", "server", "email"):
                self.settings.setValue(key, getattr(self, key).text())
        self.errors = []
        self.staged.clear()
        server, email = self.server.text().strip(), self.email.text().strip()
        db, key = self.db.text(), self.key.text()
        for source, toggle, edit in (
            ("KeePass", self.kp, self.kpass),
            ("Vaultwarden", self.bw, self.bpass)):
            storage = "protected/" + source
            if source in self.sessions:
                if automatic:
                    continue
                previous_key = self.history_keys[source]
                self.restore_history(source)
                if (toggle.isChecked() and previous_key == self.history_keys[source] and not edit.text()
                        and not (source == "Vaultwarden" and self.otp.text())):
                    continue
                self.sessions.pop(source)
                self.timers[source].stop()
                self.sync_errors.pop(source, None)
                self.manual_sync.discard(source)
                if source == "KeePass":
                    self.force_after_check = False
                task = self.pending.pop(source, None)
                if task:
                    task.cancel()
                self.items = [item for item in self.items if item.source != source]
                if previous_key != self.history_keys[source]:
                    self.settings.remove(storage)
            if not toggle.isChecked():
                if not automatic:
                    self.settings.remove(storage)
                continue
            context = self.restore_history(source)
            password = edit.text()
            if self.auto.isChecked() and not password and not self.manual:
                cached = self.settings.value(storage, "")
                if cached:
                    try:
                        password = windows_user.transform(bytes.fromhex(cached), context, True).decode()
                    except (ValueError, OSError):
                        self.errors.append(source + " – Passwort erneut eingeben.")
                        continue
                elif automatic:
                    self.errors.append(source + " – einmal manuell entsperren.")
                    continue
            if source == "Vaultwarden" and (not vault.valid_account(server, email) or not password):
                self.errors.append("Vaultwarden – HTTPS-Adresse, E-Mail und Passwort prüfen.")
                continue
            if source == "KeePass" and (not db or (not password and not key)):
                self.errors.append("KeePass – Datei und Passwort oder Schlüsseldatei angeben.")
                continue
            if self.auto.isChecked() and not automatic:
                try:
                    self.staged[source] = windows_user.transform(password.encode(), context).hex()
                except OSError:
                    self.errors.append(source + " – Passwort konnte nicht gespeichert werden.")
            if source == "KeePass":
                self.pending[source] = pool.submit(initial_read, source, db, key, password)
            else:
                self.pending[source] = pool.submit(initial_read, source, password, server, email, self.otp.text().strip())
        for edit in (self.kpass, self.otp, self.bpass):
            edit.clear()
        self.update_menu()
        if self.sessions:
            self.pages.setCurrentIndex(1)
            self.refresh(preserve=True)
            self.focus_input()
            self.status.setText(" ".join(self.errors) or self.target_count())
            if not self.auto.isChecked():
                self.idle.start()
            else:
                self.idle.stop()
        else:
            self.table.clear()
        if not self.pending:
            self.poll.stop()
        if not (self.pending.keys() - self.sessions.keys()):
            if not self.sessions:
                self.status.setText(" ".join(self.errors) or "Bitte mindestens einen Tresor auswählen.")
            return
        self.pages.widget(0).setEnabled(False)
        self.status.setText("Tresore werden geöffnet …")
        self.poll.start()

    def sync(self, source, *, force=False):
        if source in self.sessions and source not in self.pending:
            self.timers[source].stop()
            options = {"force": True} if force and source == "KeePass" else {}
            self.pending[source] = pool.submit(self.sessions[source].read, **options)
            self.poll.start()

    def collect(self):
        ready = [source for source, f in self.pending.items() if f.done()]
        if not ready:
            return
        first = not self.pages.currentIndex()
        changed = False
        manual_before = bool(self.manual_sync)
        for source in ready:
            future = self.pending.pop(source)
            protected = self.staged.pop(source, None)
            if source in self.sessions:
                if source == "KeePass" and self.force_after_check:
                    self.force_after_check = False
                    self.sync(source, force=True)
                else:
                    self.manual_sync.discard(source)
                    self.timers[source].start()
                if future.exception():
                    self.sync_errors[source] = source + " – Aktualisierung fehlgeschlagen, letzter Stand wird angezeigt."
                    continue
                self.sync_errors.pop(source, None)
                updated = future.result()
                if updated is not None:
                    self.record_success(source)
                if updated is not None and updated != [i for i in self.items if i.source == source]:
                    self.items = [i for i in self.items if i.source != source] + updated
                    changed = True
                continue
            if isinstance(future.exception(), vault.VaultError):
                self.errors.append(str(future.exception()))
            elif future.exception():
                self.errors.append(source + " konnte nicht geladen werden.")
            else:
                self.manual = False
                session, logins = future.result()
                self.sessions[source] = session
                self.record_success(source)
                self.timers[source].start()
                self.items.extend(logins)
                changed = True
                if protected:
                    self.settings.setValue("protected/" + source, protected)
                    self.settings.sync()
                    if self.settings.status() != QSettings.NoError:
                        self.errors.append("Windows-Einstellungen konnten nicht gespeichert werden.")
        if not self.pending:
            self.poll.stop()
            self.pages.widget(0).setEnabled(True)
        self.update_menu()
        if manual_before and not self.manual_sync and self.tray:
            report = [name + " · " + ("Fehler" if name in self.sync_errors else self.last_success[name])
                      for name in self.sessions]
            self.tray.showMessage("Tresorsuche", "\n".join(report))
        if self.editing is not None:
            return
        summary = self.target_count()
        if self.pending:
            summary += " · Lade " + ", ".join(self.pending)
        self.status.setText(" · ".join([summary, *self.errors, *self.sync_errors.values()]))
        if changed:
            self.pages.setCurrentIndex(1)
            self.refresh(preserve=not first)
        if first:
            self.focus_input()

    def refresh(self, text="", *, preserve=False):
        selected = self.table.currentItem() if preserve else None
        previous = selected.login if selected is not None else None
        self.table.clear()
        if not self.pages.currentIndex():
            return
        if not preserve and not self.auto.isChecked():
            self.idle.start()
        current = None
        for item in vault.search(self.items, self.query.text())[:100]:
            target = item.display_target
            line = QTreeWidgetItem([item.title, item.user, target, item.source])
            line.setToolTip(2, "<qt>" + html.escape(target) + "</qt>")
            line.login = item
            self.table.addTopLevelItem(line)
            if previous and item.source == previous.source and (
                    (item.uid and item.uid == previous.uid and item.target_key == previous.target_key)
                    or item == previous):
                current = line
        if self.table.topLevelItemCount():
            self.table.setCurrentItem(current or self.table.topLevelItem(0))

    def update_copy_button(self, line, _previous):
        self.copy_button.setEnabled(bool(line and line.login.protected_password))

    def copy_password(self):
        line = self.table.currentItem()
        if self.pages.currentIndex() != 1 or not line or not line.login.protected_password:
            return
        data = QMimeData()
        try:
            data.setText(line.login.reveal_password())
        except (OSError, ValueError):
            self.status.setText("Passwort konnte nicht entschlüsselt werden.")
            return
        # A fresh marker identifies this copy without retaining or reading back the password.
        token = os.urandom(16)
        data.setData(PRIVATE_CLIPBOARD, token)
        clipboard = QApplication.clipboard()
        clipboard.setMimeData(data)
        if not self.owns_password(clipboard, token):
            self.status.setText("Passwort konnte nicht kopiert werden.")
            return
        self.clipboard_token = token
        self.clipboard_timer.start()
        if not self.auto.isChecked():
            self.idle.start()
        self.status.setText(f"Passwort kopiert · Zwischenablage wird nach {COPY_SECONDS} Sekunden geleert.")

    @staticmethod
    def owns_password(clipboard, token):
        data = clipboard.mimeData() if clipboard.ownsClipboard() else None
        return data is not None and bytes(data.data(PRIVATE_CLIPBOARD)) == token

    def clear_copied_password(self):
        if self.clipboard_token is None:
            return
        self.clipboard_timer.stop()
        clipboard = QApplication.clipboard()
        if self.owns_password(clipboard, self.clipboard_token):
            clipboard.clear()
        self.clipboard_token = None
        if self.status.text().startswith("Passwort kopiert"):
            self.status.setText(self.target_count())

    def open_item(self, *_):
        line = self.table.currentItem()
        if line is None:
            return
        item = line.login
        executable = self.sap.text()
        if item.sap and (not Path(executable).is_file() or Path(executable).name.lower() != "sapshcut.exe"):
            # PATH is a hint for the picker, never an implicit recipient of credentials.
            hint = shutil.which("sapshcut.exe") or os.getenv("ProgramFiles", "")
            executable = QFileDialog.getOpenFileName(
                self, "SAP GUI – installierte sapshcut.exe auswählen", hint, "SAP GUI (sapshcut.exe)")[0]
            if not executable or Path(executable).name.lower() != "sapshcut.exe":
                self.status.setText("Für den SAP-Start bitte die installierte sapshcut.exe in den Einstellungen auswählen.")
                return
            if self.pages.currentIndex() != 1 or self.table.currentItem() is not line:
                return
            self.sap.setText(executable)
            self.settings.setValue("sap", executable)
        try:
            process = vault.launch(item, executable, self.pw.isChecked())
        except FileNotFoundError:
            self.status.setText("sapshcut.exe fehlt. Bitte den Programmpfad in den Einstellungen prüfen.")
        except (ValueError, OSError):
            self.status.setText("Start fehlgeschlagen. Webadresse oder SAP-Zugangsdaten prüfen.")
        else:
            self.dismiss()
            if item.sap and process is not None and self.tray:
                self.sap_result.setText("SAP Shortcut · gestartet")
                self.sap_process = process
                QTimer.singleShot(300, lambda: self.check_sap(process))

    def check_sap(self, process, remaining=40):
        if self.exiting or process is not self.sap_process:
            return
        code = process.poll()
        if code is None:
            if remaining:
                QTimer.singleShot(500, lambda: self.check_sap(process, remaining - 1))
            else:
                self.sap_result.setText("SAP Shortcut · nach 20 s noch aktiv")
                self.sap_process = None
            return
        self.sap_process = None
        text = f"SAP Shortcut · Exitcode {code}"
        self.sap_result.setText(text)
        if code != 0:
            self.status.setText(text)
            self.tray.showMessage("Vault Launcher", text, QSystemTrayIcon.Warning)


if __name__ == "__main__":
    c.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Buettner.VaultLauncher")
    app = QApplication([])
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("vault.ico"))))
    app.setStyle("Fusion")
    app.setStyleSheet("""
        QWidget {background:#121c2c;color:#edf4ff;font:10pt 'Segoe UI'}
        QLineEdit,QTreeWidget,QHeaderView::section {background:#1d2b40;border:1px solid #34465f;
            border-radius:5px;padding:6px;selection-background-color:#175c78}
        QPushButton {background:#244262;border:0;border-radius:5px;padding:7px 12px}
        QPushButton:hover {background:#315880}
        QPushButton:disabled {background:#1d2b40;color:#91a5bd}
        QTreeWidget::item {padding:6px}
        QTreeWidget::item:selected {background:#175c78;color:white}
    """)
    import sys
    if sys.argv[1:] == ["--self-test"]:
        if app.windowIcon().pixmap(32, 32).isNull():
            sys.exit(4)
        import tempfile
        from pykeepass import create_database
        with tempfile.TemporaryDirectory() as folder:
            filename = str(Path(folder) / "demo.kdbx")
            db = create_database(filename, password="demo")
            db.add_entry(db.root_group, "Test", "Demo", "Test", url="https://example.org")
            db.save()
            window = Launcher()
            window.items = vault.keepass(filename, "", "demo")
            window.pages.setCurrentIndex(1)
            window.refresh()
            if window.table.topLevelItemCount() != 1:
                sys.exit(2)
            if not vault.bw("--version", BITWARDENCLI_APPDATA_DIR=folder).strip():
                sys.exit(3)
            window.exit_app()
        sys.exit(0)
    background = "--tray" in sys.argv
    event = windows_user.instance(background)
    if event is None:
        sys.exit(0)
    app.setQuitOnLastWindowClosed(False)
    window = Launcher()
    window.unlock.setStyleSheet("background:#65dec4;color:#102334;font-weight:bold")
    window.start(background, event)
    app.exec()
