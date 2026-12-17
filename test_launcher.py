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
        for uri in (plain, cmd + f' -sysname="{name}"', f'"{plain}"'):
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
        for value in ("", '""', '"Bad', "Test -sysname=Demo", "Demo -command=foo", "Demo & calc"):
            self.assertIsNone(vault.login("KeePass", "", "", [cmd + " -sysname=" + value], {}, ""))

    def test_web_and_sap(self):
        web = "https://portal.example.org/login"
        for urls in ([web, CMD], [CMD, r"https\://portal.example.org/login", web]):
            entry = dict(id="both", name="Portal", login=dict(
                username="demo", password="dummy", uris=[dict(uri=url) for url in urls]))
            with patch("vault.bw", side_effect=["", json.dumps([entry])]):
                browser, sap = vault.synced_items()
            self.assertEqual(browser.target, "portal.example.org")
            self.assertEqual(browser.password, "")
            self.assertEqual(sap.target, "SAP GUI · PRD / 100")
            self.assertEqual(sap.password, "dummy")
            self.assertEqual(sap.url, "")
            self.assertEqual(vault.search([browser, sap], "portal gui"), [sap])
            with patch("os.startfile") as start:
                vault.launch(browser, "", True)
                start.assert_called_once_with(web)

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
            db.add_entry(group, "Leer", "demo", "fake")
            blank = db.add_entry(group, "Leerzeichen", "demo", "fake", url="   ")
            blank.set_custom_property("SAP_SYSTEM", "Q40")
            blank.set_custom_property("SAP_CLIENT", "100")
            trash = db.add_entry(group, "Trash", "other", "test", url=CMD)
            db.trash_entry(trash)
            db.save()
            items = vault.keepass(str(name), "", "demo")
            self.assertEqual(len(items), 1)
            item = vault.search(items, "100 prd DEMO")[0]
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
        self.assertEqual(items[0].password, "")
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
