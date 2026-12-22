import json
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pykeepass import create_database
import vault
import launcher

CMD = r'cmd://"C:\Program Files (x86)\SAP\FrontEnd\SAPgui\sapshcut.exe" -system=PRD -client=100 -user="{USERNAME}" -pw="{PASSWORD}"'


class Test(unittest.TestCase):
    def test_sap_short_command(self):
        uri = "cmd://sapshcut -maxgui -system=Q40 -client=100 -user={USERNAME} -pw={PASSWORD} -l=DE"
        entry = dict(id="sap-only", name="Demo", login=dict(
            username="demo", password="dummy", uris=[dict(uri=uri)]))
        with patch("vault.bw", side_effect=["", json.dumps([entry])]):
            item, = vault.synced_items()
        self.assertEqual(item.target, "SAP GUI · Q40 / 100")
        self.assertEqual(item.url, "")
        with tempfile.TemporaryDirectory() as folder, patch("vault.subprocess.Popen") as start:
            exe = Path(folder) / "sapshcut.exe"
            exe.touch()
            vault.launch(item, str(exe), True)
            start.assert_called_once_with(subprocess.list2cmdline([str(exe)]) +
                                          " -maxgui -system=Q40 -client=100 -user=demo -pw=dummy -l=DE",
                                          executable=str(exe), shell=False, cwd=folder)
            vault.launch(item, str(exe), False)
            self.assertNotIn("-pw=dummy", start.call_args.args[0])
        for invalid in (" -maxgui", " -command=foo", " -l=EN", " & calc.exe"):
            self.assertIsNone(vault.login("Vaultwarden", "Demo", "demo", [uri + invalid], {}, "dummy"))
        for language in ("D1", "DE;calc", "DEU", "{PASSWORD}"):
            self.assertIsNone(vault.login("Vaultwarden", "Demo", "demo", [uri[:-2] + language], {}, "dummy"))

    def test_sap_system_name(self):
        name = "Beispiel Büro: Q40 (S/4HANA Entwicklung)"
        cmd = "cmd://sapshcut -maxgui -system=Q40 -client=100 -user={USERNAME} -pw={PASSWORD} -l=DE"
        plain = cmd + " -sysname=" + name
        for uri in (plain, cmd + f' -sysname="{name}"', f'"{plain}"', cmd + f' -sysname "{name}"'):
            self.assertEqual(vault.login("KeePass", "", "", [uri], {}, "").sysname, name)
            entry = dict(login=dict(username="demo", password="dummy", uris=[dict(uri=uri)]))
            item, = vault.vaultwarden_targets(entry)
            self.assertEqual(item.target, "SAP GUI · Q40 / 100")
            self.assertEqual(vault.search([item], "büro entwicklung"), [item])
            with tempfile.TemporaryDirectory() as folder, patch("vault.subprocess.Popen") as start:
                exe = Path(folder) / "sapshcut.exe"
                exe.touch()
                vault.launch(item, str(exe), True)
                start.assert_called_once_with(subprocess.list2cmdline([str(exe)]) +
                                              " -maxgui -system=Q40 -client=100 -user=demo -pw=dummy -l=DE" +
                                              f' -sysname="{name}"', executable=str(exe), shell=False, cwd=folder)
                vault.launch(item, str(exe), False)
                self.assertNotIn("-pw=", start.call_args.args[0])
                self.assertTrue(start.call_args.args[0].endswith(f' -sysname="{name}"'))
        for separator in ("=", " "):
            for value in ("", '""', '"Bad', "Test -sysname=Demo", "Demo -command=foo", "Demo & calc"):
                uri = cmd + " -sysname" + separator + value
                self.assertIsNone(vault.login("KeePass", "", "", [uri], {}, ""))

    def test_vaultwarden_sysname_without_equals(self):
        uri = ("cmd://sapshcut -maxgui -system=EK1 -client=100 -user={USERNAME} -pw={PASSWORD} "
               "-l=DE -sysname Keller: EK1 (Dev. ERP)")
        entry = dict(login=dict(username="demo", password="dummy", uris=[dict(uri=uri)]))
        with patch("vault.bw", side_effect=["", json.dumps([entry])]):
            item, = vault.synced_items()
        self.assertEqual(item.target, "SAP GUI · EK1 / 100")
        self.assertEqual(item.sysname, "Keller: EK1 (Dev. ERP)")
        self.assertEqual(vault.search([item], "gui keller erp"), [item])
        with tempfile.TemporaryDirectory() as folder, patch("vault.subprocess.Popen") as start:
            exe = Path(folder) / "sapshcut.exe"
            exe.touch()
            vault.launch(item, str(exe), False)
            self.assertEqual(start.call_args.args[0], subprocess.list2cmdline([str(exe)]) +
                             ' -maxgui -system=EK1 -client=100 -user=demo -l=DE -sysname="Keller: EK1 (Dev. ERP)"')

    def test_sap_uri_variants(self):
        uri = CMD + " -sysname=Demo - Entwicklung -l=DE"
        invalid = CMD.replace("PRD", "ABCD") + " -maxgui"
        for urls in ([uri], [uri.replace(" ", "%20")], [CMD + " -command=foo", uri], [invalid, uri]):
            with self.subTest(urls=urls):
                entry = dict(login=dict(uris=[dict(uri=url) for url in urls]))
                item, = vault.vaultwarden_targets(entry)
                self.assertEqual(item.sap, ("PRD", "100"))
                self.assertEqual(item.sysname, "Demo - Entwicklung")
                self.assertEqual(item.language, "DE")
                self.assertFalse(item.maxgui)

    def test_sap_custom_fields(self):
        fields = {"SAP_SYSTEM": "prd", "SAP_CLIENT": "001"}
        self.assertEqual(vault.login("Vaultwarden", "", "", [], fields, "").sap, ("PRD", "001"))
        self.assertIsNone(vault.login("Vaultwarden", "", "", [CMD + "%20-command=foo"], fields, ""))
        self.assertIsNone(vault.login("Vaultwarden", "", "", [], {"SAP_SYSTEM": "PRD"}, ""))

    def test_web_and_sap(self):
        web = "https://portal.example.org/login"
        for urls in ([web, CMD], [CMD, r"https\://portal.example.org/login", web]):
            entry = dict(id="both", name="Portal", login=dict(
                username="demo", password="dummy", uris=[dict(uri=url) for url in urls]))
            with patch("vault.bw", side_effect=["", json.dumps([entry])]):
                browser, sap = vault.synced_items()
            self.assertEqual(browser.target, "portal.example.org")
            self.assertEqual(browser.reveal_password(), "dummy")
            self.assertEqual(sap.target, "SAP GUI · PRD / 100")
            self.assertEqual(sap.reveal_password(), "dummy")
            self.assertEqual(browser.protected_password, sap.protected_password)
            self.assertEqual(sap.url, "")
            self.assertEqual(vault.search([browser, sap], "portal gui"), [sap])
            with patch("os.startfile") as start:
                vault.launch(browser, "", True)
                start.assert_called_once_with(web)

    def test_multiple_targets_per_login(self):
        first = "https://portal.example.org/login"
        second = "https://portal.example.org/admin?private=hidden#fragment"
        other = CMD.replace("PRD", "EK1") + " -sysname Keller: EK1 (Dev. ERP)"
        urls = [CMD, first, "cmd://calc.exe", other, second, first, CMD, CMD + " -command=foo"]
        entry = dict(id="shared", name="Portal", login=dict(
            username="demo", password="dummy-pw", uris=[dict(uri=url) for url in urls]))
        with patch("vault.bw", side_effect=["", json.dumps([entry])]):
            items = vault.synced_items()
        self.assertEqual([i.url for i in items], [first, second, "", ""])
        self.assertEqual([i.sap for i in items], [(), (), ("PRD", "100"), ("EK1", "100")])
        self.assertEqual(vault.search(items, "portal web"), items[:2])
        self.assertEqual(vault.search(items, "admin"), [items[1]])
        self.assertEqual(vault.search(items, "keller"), [items[3]])
        self.assertEqual(vault.search(items, "dummy-pw"), [])
        self.assertEqual(vault.search(items, "hidden"), [])
        self.assertEqual(items[1].display_target, "https://portal.example.org/admin")
        for item in items:
            self.assertEqual(item.uid, "shared")
            self.assertEqual(item.reveal_password(), "dummy-pw")
            self.assertNotIn("dummy-pw", repr(vars(item)))
        with patch("os.startfile") as start:
            vault.launch(items[1], "", False)
            start.assert_called_once_with(second)

    def test_same_sap_system_different_shortcuts(self):
        entry = dict(login=dict(uris=[dict(uri=uri) for uri in (
            CMD, CMD + " -l=DE", CMD + " -sysname ERP", CMD + ' -sysname="ERP"')]))
        items = list(vault.vaultwarden_targets(entry))
        self.assertEqual([i.display_target for i in items],
                         ["SAP GUI · PRD / 100", "SAP GUI · PRD / 100 · DE", "SAP GUI · PRD / 100 · ERP"])

    def test_distinct_web_parameters(self):
        address = "https://portal.example.org/login"
        urls = [address + "?id=one", address + "?id=two", address + "?id=one"]
        items = list(vault.login_targets("Vaultwarden", "Portal", "", urls, {}, ""))
        self.assertEqual([i.url for i in items], urls[:2])
        self.assertEqual([i.display_target for i in items], ["1 · " + address, "2 · " + address])

    def test_invalid_command_keeps_web_target(self):
        for command in ("cmd://calc.exe", CMD + " -command=foo"):
            entry = dict(login=dict(uris=[dict(uri=command), dict(uri="https://example.org")]))
            only, = vault.vaultwarden_targets(entry)
            self.assertEqual(only.url, "https://example.org")
            self.assertFalse(only.sap)

    def test_file_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "demo.kdbx"
            db = create_database(str(path), password="demo")
            watcher = vault.KeePassSession(str(path), "", "demo")
            self.assertEqual(watcher.read(), [])
            self.assertIsNone(watcher.read())
            self.assertEqual(watcher.read(force=True), [])
            db.add_entry(db.root_group, "Neu", "Demo", "fake", url="https://example.org")
            replacement = path.with_suffix(".tmp")
            db.save(str(replacement))
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                watcher.read()
            replacement.replace(path)
            self.assertEqual([i.title for i in watcher.read()], ["Neu"])
            self.assertIsNone(watcher.read())

    def test_repeat_sync(self):
        session = vault.BitwardenSession("demo-profile", "demo-token")
        entry = dict(id="1", name="Neu", login=dict(username="test"))
        with patch("vault.bw", side_effect=["", "[]", "", json.dumps([entry]), "", "[]"]) as cli:
            self.assertEqual(session.read(), [])
            self.assertEqual(session.read()[0].uid, "1")
            self.assertEqual(session.read(), [])
            self.assertEqual([call.args for call in cli.call_args_list], [("sync",), ("list", "items")] * 3)

    def test_keepass(self):
        with tempfile.TemporaryDirectory() as folder:
            name = Path(folder) / "test.kdbx"
            db = create_database(str(name), password="demo")
            group = db.add_group(db.root_group, "SAP")
            db.add_entry(group, "Produktion", "demo", "fake&% z", url=CMD)
            portal = db.add_entry(group, "Portal", "demo", "web-secret", url="https://example.org")
            portal.set_custom_property("URL 2", "https://example.org/other")
            portal.set_custom_property("KP2A_URL_1", CMD)
            portal.set_custom_property("Kommentar", "https://ignored.example.org")
            db.add_entry(group, "Leer", "demo", "fake")
            blank = db.add_entry(group, "Leerzeichen", "demo", "fake", url="   ")
            blank.set_custom_property("SAP_SYSTEM", "Q40")
            blank.set_custom_property("SAP_CLIENT", "100")
            trash = db.add_entry(group, "Trash", "other", "test", url=CMD)
            db.trash_entry(trash)
            db.save()
            items = vault.keepass(str(name), "", "demo")
            self.assertEqual(len(items), 4)
            targets = vault.search(items, "Portal")
            self.assertEqual([i.target for i in targets], ["example.org", "example.org", "SAP GUI · PRD / 100"])
            self.assertTrue(all(i.reveal_password() == "web-secret" for i in targets))
            item, = vault.search(items, "Produktion 100 prd DEMO")
            exe = Path(folder) / "sapshcut.exe"
            exe.touch()
            with patch("vault.subprocess.Popen") as start:
                vault.launch(item, str(exe), True)
                start.assert_called_once_with(subprocess.list2cmdline([str(exe)]) +
                                              ' -system=PRD -client=100 -user=demo "-pw=fake&% z"',
                                              executable=str(exe), shell=False, cwd=folder)
                vault.launch(item, str(exe), False)
                self.assertNotIn("-pw=", start.call_args.args[0])

    def test_urls(self):
        for url in ("javascript:alert(1)", "file:///test", "cmd://calc.exe", "https://x:y@site.org", "https://["):
            self.assertFalse(vault.website(url))
        url = r"cmd://C:\SAP\sapshcut.exe -system=PRD -client=100 -user={USERNAME} -pw={PASSWORD}"
        self.assertEqual(vault.login("a","b","c",[url],{},"test").sap, ("PRD","100"))
        self.assertIsNone(vault.login("a","b","c",[url+" -command=foo"],{},"test"))

    def test_bitwarden(self):
        url = "https://example.org/login"
        entry = dict(name="Browser", login=dict(username="test", password="dummy", uris=[dict(uri=url)]))
        data = [entry, dict(entry, deletedDate="yesterday"), dict(entry, reprompt=1)]
        status = json.dumps(dict(serverUrl="https://vault.example.org", status="unauthenticated"))
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", LOCALAPPDATA=folder), \
                patch("vault.bw", side_effect=["", status, "fake", "", json.dumps(data)]) as cli:
            items = vault.bitwarden_session("demo", "https://vault.example.org", "test@example.org", "123456").read()
            self.assertEqual(cli.call_args_list[2].args[:2], ("login","test@example.org"))
            self.assertNotIn("demo", cli.call_args_list[2].args)
            self.assertIn("123456", cli.call_args_list[2].args)
            self.assertNotIn("LAUNCHER_MASTER", cli.call_args.kwargs)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].reveal_password(), "dummy")
        self.assertNotIn("dummy", repr(vars(items[0])))
        with patch("os.startfile") as start:
            vault.launch(items[0], "", False)
            start.assert_called_once_with(url)

    def test_existing_account(self):
        state = json.dumps(dict(serverUrl="https://vault.example.org", status="locked", userEmail="test@example.org"))
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", LOCALAPPDATA=folder), \
                patch("vault.bw", side_effect=["", state, "fake", "", "[]"]) as cli:
            vault.bitwarden_session("demo", "https://vault.example.org", "test@example.org").read()
            self.assertEqual(cli.call_args_list[2].args[0], "unlock")
            self.assertFalse(vault.valid_account("http://vault.example.org", "test@example.org"))

    def test_window(self):
        app = launcher.QApplication.instance() or launcher.QApplication([])
        w = launcher.Launcher()
        self.addCleanup(w.exit_app)
        w.items = [vault.Login("Vaultwarden","Mail","demo","https://example.org"),
                   vault.Login("KeePass","SAP Demo","demo",sap=("PRD","100"))]
        w.pages.setCurrentIndex(1)
        w.refresh()
        self.assertEqual(w.table.topLevelItemCount(), 2)
        w.query.setText("prd 100")
        app.processEvents()
        self.assertEqual(w.table.currentItem().login.title, "SAP Demo")
        launcher.win.SendMessageW(w.handle, 0x2B1, 7, 0)
        self.assertFalse(w.items)
        self.assertEqual(w.table.topLevelItemCount(), 0)


if __name__ == "__main__":
    unittest.main()
