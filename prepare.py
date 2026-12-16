from pathlib import Path
import hashlib
import urllib.request
import zipfile

archive = Path("bw.zip")
if not archive.exists():
    urllib.request.urlretrieve("https://github.com/bitwarden/clients/releases/download/cli-v2026.11.0/bw-oss-windows-2026.11.0.zip", archive)
if hashlib.sha256(archive.read_bytes()).hexdigest() != "ec8a20376d5f27e6a32185c804f6d955ff539bbd00bcfd6e36e674ebb29a030a":
    raise SystemExit("Unerwartete Bitwarden-Prüfsumme")
with zipfile.ZipFile(archive) as source:
    source.extract("bw.exe", "vendor")
