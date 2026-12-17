"""Build a relocatable Windows folder using the installed CPython runtime."""
from pathlib import Path
import os
import subprocess
import sys
import zipfile

base = Path(sys.base_prefix)
site = Path(sys.prefix) / "Lib/site-packages"
def build(filename, portable):
    prefix = "Tresorsuche/" if portable else ""
    with zipfile.ZipFile(filename, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as out:
        package(out, prefix, portable)


def package(out, prefix, portable):
    def add(source, dest):
        out.write(source, prefix + "runtime/" + str(dest))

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
    out.write("build/VaultLauncher.exe", prefix + "VaultLauncher.exe")
    for name in ("launcher.py", "windows_user.py", "vault.py", "vault.ico"):
        add(name, name)
    if portable:
        add("vendor/bw.exe", "vendor/bw.exe")
    else:
        out.write("packaging/Update.ps1", "Update.ps1")
        out.write("packaging/Download.ps1", "Download.ps1")
    out.writestr(prefix + "runtime/python314._pth", ".\nLib\nDLLs\n")
    out.writestr(prefix + "Start.cmd", '@echo off\r\ncd /d "%~dp0runtime"\r\nstart "" "pythonw.exe" -B launcher.py\r\n')
    for name in ("README.md", "LICENSE", "licenses/COPYING.LESSER", "THIRD_PARTY.md", "requirements.txt"):
        out.write(name, prefix + name)


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    compiler = Path(os.environ["SystemRoot"]) / r"Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    subprocess.run([compiler, "/nologo", "/target:winexe", "/win32icon:vault.ico",
                    r"/out:build\VaultLauncher.exe", r"packaging\VaultLauncher.cs"], check=True)
    build("Tresorsuche.zip", True)
    build("VaultLauncher.zip", False)
