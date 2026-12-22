import json
import os
import re
import hashlib
import subprocess
from dataclasses import InitVar, dataclass, field, replace
from pathlib import Path
from urllib.parse import unquote, urlsplit

from pykeepass import PyKeePass
import windows_user


@dataclass
class Login:
    source: str
    title: str
    user: str
    url: str = ""
    sap: tuple = ()
    password: InitVar[str] = ""
    uid: str = ""
    maxgui: bool = False
    language: str = ""
    sysname: str = ""
    protected_password: str = field(default="", repr=False)
    web_number: int = 0

    def __post_init__(self, password):
        if password:
            self.protected_password = windows_user.transform(password.encode(), "VaultLauncher/Entry").hex()

    def reveal_password(self):
        if not self.protected_password:
            return ""
        return windows_user.transform(bytes.fromhex(self.protected_password), "VaultLauncher/Entry", True).decode()

    @property
    def target_key(self):
        return self.url, self.sap, self.sysname, self.language, self.maxgui

    @property
    def target(self):
        return "SAP GUI · " + " / ".join(self.sap) if self.sap else urlsplit(self.url).netloc or "Keine Webadresse"

    @property
    def display_target(self):
        if self.url:
            # Keep query parameters and fragments out of the results and tooltips.
            address = self.url.partition("#")[0].partition("?")[0]
            return f"{self.web_number} · {address}" if self.web_number else address
        return " · ".join(filter(None, (self.target, self.sysname, self.language, "maxgui" if self.maxgui else "")))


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
    value = re.sub(r'^("?(?:https?|cmd))\\://', r"\1://", value, flags=re.I)
    if value.startswith('"') and value.endswith('"') and value[1:7].lower() == "cmd://":
        return value[1:-1].strip()
    return value


def sap_options(args):
    options = {}
    # A standalone dash can be part of an unquoted SAP Logon description.
    for token in re.split(r"\s+(?=-\S)", args):
        sysname = re.fullmatch(r"-sysname(?:\s*=\s*|\s+)(.+)", token, re.I)
        if sysname:
            name = sysname[1]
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
    if (options.get("user", "").upper() != "{USERNAME}" or
            options.get("pw", "").upper() != "{PASSWORD}"):
        return None
    return options


def sap_target(sid, client):
    if re.fullmatch("[A-Za-z0-9]{3}", sid or "") and re.fullmatch("[0-9]{3}", client or ""):
        return sid.upper(), client
    return ()


def login_targets(source, title, user, urls, fields, secret, uid=""):
    base = Login(source, title or "(ohne Titel)", user or "", password=secret, uid=uid)
    websites = {}
    shortcuts = {}
    has_command = False
    for value in urls:
        if not value:
            continue
        url = normalize_uri(value)
        if website(url):
            websites[url] = replace(base, url=url)
            continue
        if not url.lower().startswith("cmd://"):
            continue
        command = SAP_COMMAND.fullmatch(unquote(url))
        if not command:
            continue
        has_command = True
        options = sap_options(command["args"])
        if not options:
            continue
        sap = sap_target(options.get("system"), options.get("client"))
        if sap:
            item = replace(base, sap=sap, maxgui=options.get("maxgui", False),
                           language=options.get("l", "").upper(), sysname=options.get("sysname", ""))
            shortcuts[item.target_key] = item
    # Custom fields apply only when no SAP shortcut was supplied.
    if not has_command:
        sid, client = fields.get("SAP_SYSTEM"), fields.get("SAP_CLIENT")
        sap = sap_target(sid, client)
        if sap:
            item = replace(base, sap=sap)
            shortcuts[item.target_key] = item
        elif not websites and sid is None and client is None:
            yield base
    if len(websites) > 1:
        by_address = {}
        for item in websites.values():
            by_address.setdefault(item.display_target, []).append(item)
        for group in by_address.values():
            if len(group) > 1:
                for number, item in enumerate(group, 1):
                    item.web_number = number
    yield from websites.values()
    yield from shortcuts.values()


def login(source, title, user, urls, fields, secret):
    return next(login_targets(source, title, user, urls, fields, secret), None)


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
        fields = e.custom_properties
        urls = [e.url] + [value for key, value in fields.items()
                          if re.fullmatch(r"(?:KP2A_)?URL(?:[ _-]?\d+)?", key, re.I)]
        result.extend(login_targets("KeePass", e.title, e.username, urls, fields, e.password, str(e.uuid)))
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
    urls = [u.get("uri") for u in data.get("uris") or []]
    fields = {f.get("name"): f.get("value") for f in entry.get("fields") or []}
    yield from login_targets("Vaultwarden", entry.get("name"), data.get("username"), urls, fields,
                             data.get("password"), entry.get("id", ""))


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

    def matches(item):
        text = " ".join((item.title, item.user, item.source, "Web" if item.url else "", item.display_target))
        text = text.casefold()
        return all(token in text for token in tokens)

    return sorted((i for i in items if not tokens or matches(i)),
                  key=lambda i: (not i.title.casefold().startswith(query.casefold()), i.title.casefold()))


def launch(item, executable, use_password):
    if item.sap:
        path = Path(executable)
        if not path.is_absolute() or path.name.lower() != "sapshcut.exe" or not path.is_file():
            raise FileNotFoundError()
        sid, client = item.sap
        if not item.user or (use_password and not item.protected_password):
            raise ValueError()
        args = [str(path)]
        if item.maxgui:
            args.append("-maxgui")
        args.extend(["-system=" + sid, "-client=" + client, "-user=" + item.user])
        if use_password:
            args.append("-pw=" + item.reveal_password())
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
