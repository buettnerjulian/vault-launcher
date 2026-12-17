"""Exercise the first show in a fresh Windows process, as on sign-in."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class Startup(unittest.TestCase):
    def test_hidden_start(self):
        for trigger in ("tray", "shortcut", "menu"):
            with self.subTest(trigger=trigger):
                startup = subprocess.STARTUPINFO()
                startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startup.wShowWindow = subprocess.SW_HIDE
                subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), trigger],
                               startupinfo=startup, check=True, timeout=30)


def check_first_open(trigger):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import launcher as ui

    app = ui.QApplication([])
    with tempfile.TemporaryDirectory() as folder:
        settings = ui.QSettings(str(Path(folder) / "test.ini"), ui.QSettings.IniFormat)
        # A running user instance may already own the default shortcut.
        settings.setValue("shortcut", "Ctrl+Shift+F23")
        with patch.object(ui, "QSettings", return_value=settings), \
                patch.object(ui.windows_user, "startup"), \
                patch.object(ui.QSystemTrayIcon, "show"), \
                patch.object(ui.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
            window = ui.Launcher()
            try:
                window.start(True, None)
                app.processEvents()
                assert not ui.win.IsWindowVisible(window.handle)
                for _ in range(2):
                    if trigger == "tray":
                        window.tray.activated.emit(ui.QSystemTrayIcon.Trigger)
                    elif trigger == "shortcut":
                        assert window.hot and window.sequence.toString() == "Ctrl+Shift+F23"
                        ui.win.SendMessageW(window.handle, 0x0312, window.hot, 0)
                    else:
                        window.tray.contextMenu().actions()[0].trigger()
                    app.processEvents()
                    assert window.isVisible()
                    assert ui.win.IsWindowVisible(window.handle), trigger
                    assert not ui.win.IsIconic(window.handle)
                    window.dismiss()
                    app.processEvents()
                    assert not ui.win.IsWindowVisible(window.handle)
            finally:
                window.exit_app()


if __name__ == "__main__":
    check_first_open(sys.argv[1])
