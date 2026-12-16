"""Build a relocatable Windows folder using the installed CPython runtime."""
from pathlib import Path
import sys
import zipfile

base = Path(sys.base_prefix)
site = Path(sys.prefix) / "Lib/site-packages"
with zipfile.ZipFile("Tresorsuche.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=3) as out:
    def add(source, dest):
        out.write(source, "Tresorsuche/runtime/" + str(dest))

    for name in ("pythonw.exe", "python.exe", "python314.dll", "python3.dll", "LICENSE.txt",
                 "vcruntime140.dll", "vcruntime140_1.dll"):
        add(base / name, name)
    for path in (base / "DLLs").iterdir():
        if path.suffix in (".dll", ".pyd") and not path.name.startswith(("_test", "tcl", "tk", "_tkinter")):
            add(path, path.relative_to(base))
    for path in (base / "Lib").rglob("*.py"):
        rel = path.relative_to(base)
        if rel.parts[1] not in ("site-packages", "test", "idlelib", "tkinter", "ensurepip"):
            add(path, rel)
    modules = ("_argon2_cffi_bindings", "argon2", "cffi", "construct", "Cryptodome", "importlib_metadata",
               "lazy_importer", "lxml", "pycparser", "pykeepass", "pyotp", "shiboken6", "zipp")
    for folder in site.iterdir():
        if folder.name.startswith("_cffi_backend"):
            add(folder, folder.name)
        if folder.name in modules or folder.name.endswith(".dist-info"):
            for path in folder.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and "SelfTest" not in path.parts:
                    add(path, path.relative_to(site))
    qt = site / "PySide6"
    for pattern in ("__init__.py", "pyside6.abi3.dll", "msvcp*.dll", "Qt6Core.dll", "Qt6Gui.dll",
                    "Qt6Widgets.dll", "Qt6Network.dll", "QtCore.pyd", "QtGui.pyd", "QtWidgets.pyd",
                    "plugins/platforms/qwindows.dll", "plugins/styles/*.dll", "plugins/imageformats/*.dll"):
        for path in qt.glob(pattern):
            add(path, path.relative_to(site))
    for name in ("launcher.py", "windows_user.py", "vault.py", "vendor/bw.exe"):
        add(name, name)
    out.writestr("Tresorsuche/runtime/python314._pth", ".\nLib\nDLLs\n")
    out.writestr("Tresorsuche/Start.cmd", '@echo off\r\ncd /d "%~dp0runtime"\r\nstart "" "pythonw.exe" -B launcher.py\r\n')
    out.write("README.md", "Tresorsuche/README.md")
