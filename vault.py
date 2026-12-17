import json
import os
import re
import hashlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from pykeepass import PyKeePass
import windows_user


@dataclass
class Login:
    source: str
    title: str
    user: str
    url: str = ""
    sap: tuple = ()
    password: str = field(default="", repr=False)
    uid: str = ""
    maxgui: bool = False
    language: str = ""
    sysname: str = ""

    @property
    def target(self):
        return "SAP GUI · " + " / ".join(self.sap) if self.sap else urlsplit(self.url).netloc or "Keine Webadresse"


def website(url):
    if not url or "\\" in url or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.scheme in ("https", "http") and parts.hostname and
                    parts.username is None and parts.port != 0)
    except ValueError:
        return False


SAP_COMMAND = re.compile(
    r'^cmd://\s*(?P<quote>"?)(?:[^"\r\n]*[\\/])?sapshcut(?:\.exe)?(?P=quote)\s+(?P<args>.+)$',
    re.I,
)
SAP_NAME = re.compile(r'[\w .,:/()\-]+')


def normalize_uri(value):
    value = value.strip()
    if value.startswith('"') and value.endswith('"') and value[1:7].lower() == "cmd://":
        return value[1:-1].strip()
    return value


def login(source, title, user, urls, fields, secret):
    urls = [normalize_uri(s) for s in urls if s]
    sap = ()
    options = {}
    for url in urls:
        command = SAP_COMMAND.fullmatch(url)
        if not command:
            continue
        # A SAP Logon description can contain spaces even without quotes.
        for token in re.split(r"\s+(?=-)", command["args"]):
            if token.lower().startswith("-sysname="):
                name = token.split("=", 1)[1]
                if name.startswith('"') and name.endswith('"'):
                    name = name[1:-1]
                if not SAP_NAME.fullmatch(name) or not name.strip() or "sysname" in options:
                    return None
                options["sysname"] = name.strip()
                continue
            if token.lower() == "-maxgui" and "maxgui" not in options:
                options["maxgui"] = True
                continue
            match = re.fullmatch(r'-(system|client|user|pw|l)=("?)([\w{}]+)\2', token, re.I)
            if not match or match[1].lower() in options:
                return None
            options[match[1].lower()] = match[3]
        if "l" in options and not re.fullmatch("[a-zA-Z]{2}", options["l"]):
            return None
        sid, client = options.get("system", ""), options.get("client", "")
        if (options.get("user", "").upper() != "{USERNAME}" or
                options.get("pw", "").upper() != "{PASSWORD}"):
            return None
        break
    else:
        sid, client = fields.get("SAP_SYSTEM"), fields.get("SAP_CLIENT")
    if sid is not None or client is not None:
        if not re.fullmatch("[A-Za-z0-9]{3}", sid or "") or not re.fullmatch("[0-9]{3}", client or ""):
            return None
        sap = (sid.upper(), client)
    url = "" if sap else next((s for s in urls if website(s)), "")
    return Login(source, title or "(ohne Titel)", user or "", url, sap, (secret or "") if sap else "",
                 maxgui=options.get("maxgui", False), language=options.get("l", "").upper(),
                 sysname=options.get("sysname", ""))


def keepass(path, key, password):
    db = PyKeePass(path, password=password or None, keyfile=key or None)
    trash = db.recyclebin_group
    result = []
    for e in db.entries:
        if not (e.url or "").strip():
            continue
        parent = e.group
        while parent is not None and parent != trash:
            parent = parent.parentgroup
        if parent is not None:
            continue
        item = login("KeePass", e.title, e.username, [e.url], e.custom_properties, e.password)
        if item:
            item.uid = str(e.uuid)
            result.append(item)
    return result


class VaultError(Exception):
    pass


def bw(*args, **env):
    binary = Path(__file__).resolve().parent / "vendor" / "bw.exe"
    child = dict(os.environ)
    for name in ("BW_SESSION", "NODE_OPTIONS", "BW_CLIENTSECRET", "BW_CLIENTID", "NODE_TLS_REJECT_UNAUTHORIZED"):
        child.pop(name, None)
    child.update(env)
    return subprocess.run([str(binary), *args], env=child, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
                          timeout=90, creationflags=subprocess.CREATE_NO_WINDOW).stdout.decode("utf-8")


def valid_account(server, email):
    return (website(server) and server.startswith("https://") and not urlsplit(server).query
            and not urlsplit(server).fragment and bool(re.fullmatch(r"[^@\s-][^@\s]*@[^@\s]+", email)))


class KeePassSession:
    def __init__(self, path, key, password):
        self.path, self.key = path, key
        self.secret = windows_user.transform(password.encode(), path)
        self.stamp = None

    def version(self):
        info = os.stat(self.path)
        return info.st_ino, info.st_size, info.st_mtime_ns

    def read(self, *, force=False):
        stamp = self.version()
        if not force and stamp == self.stamp:
            return None
        password = windows_user.transform(self.secret, self.path, True).decode()
        items = keepass(self.path, self.key, password)
        if stamp != self.version():
            raise OSError("Datei wurde während des Lesens geändert")
        self.stamp = stamp
        return items


class BitwardenSession:
    def __init__(self, profile, session):
        self.profile = profile
        self.secret = windows_user.transform(session.encode(), profile)

    def read(self):
        token = windows_user.transform(self.secret, self.profile, True).decode()
        return synced_items(BITWARDENCLI_APPDATA_DIR=self.profile, BW_SESSION=token)


def bitwarden_session(password, server, email, otp=""):
    server = server.rstrip("/")
    if not valid_account(server, email):
        raise VaultError("Bitte HTTPS-Serveradresse und E-Mail prüfen.")
    key = hashlib.sha256((server + "\n" + email.casefold()).encode()).hexdigest()
    profile = Path(os.environ["LOCALAPPDATA"]) / "Tresorsuche" / "Profile" / key
    profile.mkdir(parents=True, exist_ok=True)
    env = {"BITWARDENCLI_APPDATA_DIR": str(profile)}
    if not (profile / "data.json").exists():
        bw("config", "server", server, **env)
    state = json.loads(bw("status", **env))
    if (state.get("serverUrl") or "").rstrip("/") != server:
        if state["status"] != "unauthenticated":
            raise VaultError("Der gespeicherte Server stimmt nicht überein.")
        bw("config", "server", server, **env)
        state = json.loads(bw("status", **env))
        if (state.get("serverUrl") or "").rstrip("/") != server:
            raise VaultError("Serveradresse konnte nicht eingerichtet werden.")
    args = ["unlock"]
    if state["status"] == "unauthenticated":
        args = ["login", email]
        if otp:
            args.extend(["--method", "0", "--code", otp])
    elif (state.get("userEmail") or "").casefold() != email.casefold():
        raise VaultError("Das CLI-Konto stimmt nicht mit der E-Mail überein.")
    try:
        session = bw(*args, "--passwordenv", "LAUNCHER_MASTER", "--raw",
                     LAUNCHER_MASTER=password, **env).strip()
    except subprocess.CalledProcessError:
        raise VaultError("Vaultwarden-Anmeldung fehlgeschlagen. Server, E-Mail, Passwort und ggf. Authenticator-Code prüfen.") from None
    if not session:
        raise VaultError("Keine Vaultwarden-Sitzung erhalten.")
    return BitwardenSession(str(profile), session)


def vaultwarden_targets(entry):
    data = entry["login"]
    title = entry.get("name") or "(ohne Titel)"
    user = data.get("username") or ""
    uid = entry.get("id", "")
    urls = [re.sub(r"^(https?|cmd)\\://", r"\1://", normalize_uri(u["uri"]), flags=re.I)
            for u in data.get("uris") or [] if u.get("uri")]
    web = next((url for url in urls if website(url)), "")
    if web:
        yield Login("Vaultwarden", title, user, url=web, uid=uid)

    fields = {f.get("name"): f.get("value") for f in entry.get("fields") or []}
    commands = [url for url in urls if url.lower().startswith("cmd://")]
    item = login("Vaultwarden", title, user, commands, fields, data.get("password"))
    if item and (item.sap or not web):
        item.uid = uid
        yield item


def synced_items(**env):
    bw("sync", **env)
    items = json.loads(bw("list", "items", **env))
    if not isinstance(items, list):
        raise VaultError("Unerwartete Antwort von Vaultwarden.")
    result = []
    for entry in items:
        data = entry.get("login")
        if not data or entry.get("deletedDate") or entry.get("reprompt"):
            continue
        result.extend(vaultwarden_targets(entry))
    return result


def search(items, query):
    tokens = query.casefold().split()
    return sorted((i for i in items if all(t in " ".join((i.title, i.user, i.source, i.target, i.sysname)).casefold()
                                          for t in tokens)),
                  key=lambda i: (not i.title.casefold().startswith(query.casefold()), i.title.casefold()))


def launch(item, executable, use_password):
    if item.sap:
        path = Path(executable)
        if not path.is_absolute() or path.name.lower() != "sapshcut.exe" or not path.is_file():
            raise FileNotFoundError()
        sid, client = item.sap
        if not item.user or (use_password and not item.password):
            raise ValueError()
        args = [str(path)]
        if item.maxgui:
            args.append("-maxgui")
        args.extend(["-system=" + sid, "-client=" + client, "-user=" + item.user])
        if use_password:
            args.append("-pw=" + item.password)
        if item.language:
            args.append("-l=" + item.language)
        # Match KeePass's -sysname="..." placement on the raw Windows command line.
        # Keep Windows argument escaping for credentials, never run a shell.
        command = subprocess.list2cmdline(args)
        if item.sysname:
            if not SAP_NAME.fullmatch(item.sysname):
                raise ValueError()
            command += f' -sysname="{item.sysname}"'
        process = subprocess.Popen(command, executable=str(path), shell=False, cwd=str(path.parent))
        # The UI only needs the exit status. Do not retain credentials in Popen.args.
        process.args = [str(path)]
        return process
    elif website(item.url):
        os.startfile(item.url)
    else:
        raise ValueError()
