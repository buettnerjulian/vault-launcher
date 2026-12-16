"""Per-user Windows integration. Never request machine-wide protection."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import sys
import winreg


class Blob(c.Structure):
    _fields_ = [("size", w.DWORD), ("data", c.c_void_p)]


def transform(data, context, decrypt=False):
    src = c.create_string_buffer(data)
    entropy = c.create_string_buffer(context.encode("utf-8"))
    inp = Blob(len(data), c.addressof(src))
    salt = Blob(len(entropy) - 1, c.addressof(entropy))
    out = Blob()
    api = c.windll.crypt32
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not fn(c.byref(inp), None, c.byref(salt), None, None, 1, c.byref(out)):
        raise c.WinError()
    try:
        return c.string_at(out.data, out.size)
    finally:
        c.memset(out.data, 0, out.size)
        c.windll.kernel32.LocalFree(c.c_void_p(out.data))
        c.memset(src, 0, len(src))


RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup(enabled):
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        command = f'"{exe}" --tray'
    else:
        script = Path(__file__).resolve().with_name("launcher.py")
        command = f'"{exe.with_name("pythonw.exe")}" -B "{script}" --tray'
        # A Scoop junction may resolve to a versioned directory. The updater
        # runs outside it so Scoop can switch "current" before we open the UI.
        app = script.parents[2]
        if app.name.lower() == "tresorsuche" and app.parent.name.lower() == "apps":
            updater = app.parent.parent / "buckets/vault-launcher/Install.ps1"
            if updater.is_file():
                command = f'powershell.exe -NoProfile -WindowStyle Hidden -File "{updater}" -Startup'
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            if len(command) > 259:
                raise OSError("Pfad zu lang")
            winreg.SetValueEx(key, "Tresorsuche", 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, "Tresorsuche")
            except FileNotFoundError:
                pass


def instance(background):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.restype = w.HANDLE
    kernel.CreateEventW.argtypes = [c.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR]
    event = kernel.CreateEventW(None, False, False, r"Local\Tresorsuche.Open.6534C0B9")
    if not event:
        raise c.WinError(c.get_last_error())
    handle = w.HANDLE(event)
    if c.get_last_error() == 183:
        if not background:
            kernel.SetEvent(handle)
        kernel.CloseHandle(handle)
        return None
    return handle
