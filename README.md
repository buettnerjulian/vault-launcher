# Tresorsuche für Windows x64

## Private Installation über Scoop

Auf diesem Rechner genügt der Startmenüeintrag **Tresorsuche** oder der Befehl `tresorsuche`. Die Scoop-Fassung prüft bei der Windows-Anmeldung vor dem Start der Tray-App auf neue Versionen, solange **Mit Windows starten** aktiviert ist. Die laufende Anwendung wird dabei nicht unterbrochen. Bei einem fehlgeschlagenen Abruf startet die vorhandene Installation, sofern sie verfügbar ist.

Für einen weiteren Windows-PC mit Scoop, Git und GitHub CLI wird Lesezugriff auf das private Repository [buettnerjulian/vault-launcher](https://github.com/buettnerjulian/vault-launcher) benötigt. In PowerShell einmalig bei GitHub anmelden, falls noch nicht geschehen. Auch Git muss das private Repository über HTTPS lesen dürfen. Bei Bedarf Git mit `gh auth setup-git` einrichten.

```powershell
gh auth login --hostname github.com --git-protocol https --web
scoop bucket add vault-launcher https://github.com/buettnerjulian/vault-launcher.git
$root = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $HOME 'scoop' }
& "$root\buckets\vault-launcher\Install.ps1"
```

Zur manuellen Aktualisierung die App über das Tray-Menü beenden und die letzten beiden Zeilen erneut ausführen. Das Skript ruft den privaten Bucket ab und nutzt die GitHub-CLI-Anmeldung für den Download über Scoop. Die Anmeldedaten gehören weder in die Download-URL noch ins Manifest. Scoop prüft die SHA-256-Summe vor der Installation. Ein einfacher Aufruf von `scoop update tresorsuche` benötigt separat eingerichteten privaten GitHub-Zugriff für Scoop.

Zum Entfernen die App beenden, dann `scoop uninstall tresorsuche` und bei Bedarf `scoop bucket rm vault-launcher` ausführen. Lokale Einstellungen und Profildaten bleiben erhalten. Zum Löschen gespeicherter Masterpasswörter vorher die automatische Entsperrung in den Einstellungen deaktivieren.

## Portable Alternative

**Tresorsuche.zip** vollständig in einen eigenen Benutzerordner entpacken und **Tresorsuche\Start.cmd** doppelklicken. Den Unterordner runtime mitkopieren. Er enthält Python, Qt, den KeePass-Leser und die Bitwarden-CLI 2026.11.0. Kein Setup, kein Scoop und keine Administratorrechte erforderlich. SAP GUI muss für SAP bereits installiert sein. Auf Firmenrechnern gelten die lokalen Ausführungsrichtlinien.

## Einrichten

1. KeePass und/oder Vaultwarden aktivieren. Bei KeePass die KDBX-Datei und ggf. die Schlüsseldatei auswählen.
2. Für Vaultwarden die HTTPS-Basisadresse (z. B. https://vault.example.org), E-Mail und Masterpasswort eintragen. Bei aktivierter Authenticator-App zur ersten Anmeldung einen aktuellen sechsstelligen Code eingeben. Andere Zweitfaktoren und SSO sind in dieser Oberfläche nicht implementiert. Die CLI synchronisiert bei jedem Entsperren und benötigt eine Verbindung zum Server.
3. Das vertrauenswürdige lokale SAP-Programm sapshcut.exe auswählen, falls es nicht automatisch gefunden wurde. Der im Tresoreintrag genannte Programmpfad wird ignoriert.
4. Masterpasswörter einmal eingeben und **Speichern und entsperren** wählen. Nur erfolgreich geöffnete Tresore erhalten ein gespeichertes Passwort. Für KeePass mit reiner Schlüsseldatei das Passwort leer lassen. Einmalcodes werden nicht gespeichert.

## Windows-Anmeldung und Infobereich

Beim ersten normalen Start aktiviert die App den Autostart für das aktuelle Windows-Konto. Danach startet sie bei der Anmeldung ohne Fenster. Das türkisfarbene Schloss im Infobereich öffnet die Suche. Rechtsklick bietet **Öffnen**, **Einstellungen**, **Sperren** und **Beenden**. Den Ordner an seinem Speicherort belassen. Nach dem Verschieben die App beenden und am neuen Ort einmal starten.

In **Einstellungen** lässt sich der Autostart unabhängig vom Speichern der Passwörter abschalten. Leere Passwortfelder verwenden die gespeicherten Werte, solange das Konto oder die Dateipfade unverändert bleiben. Neue Passwörter ersetzen die alten nach erfolgreichem Laden. Einen Tresor abwählen und speichern entfernt sein gespeichertes Passwort. Abschalten der automatischen Entsperrung löscht beide gespeicherten Passwörter sofort.

Beim Start und beim Entsperren von Windows lädt die App die ausgewählten Tresore unabhängig voneinander. Bei fehlendem Netzwerk, geänderten Zugangsdaten oder einer erneuten Zwei-Faktor-Abfrage über **Einstellungen** noch einmal entsperren. **Sperren** verlangt bis zum erneuten manuellen Entsperren oder einem Neustart der App eine neue Eingabe. Bei aktivierter Automatik entfällt die Fünf-Minuten-Sperre. Beim Sperren von Windows wird die Trefferliste geleert.

## Automatische Aktualisierung

Rechtsklick auf das Schloss im Infobereich → **Jetzt aktualisieren** lädt alle entsperrten Tresore sofort neu. KeePass liest die Datei auch bei unverändertem Dateidatum erneut ein. Eine laufende Vaultwarden-Synchronisierung wird abgewartet. Windows kann das Ergebnis als Benachrichtigung anzeigen.

Unter **Zuletzt erfolgreich aktualisiert** stehen für beide Quellen das lokale Datum und die Uhrzeit des letzten erfolgreichen Einlesens oder Synchronisierens. Diese Zeiten bleiben je Datenbank und Konto über Neustarts erhalten. Eine reine Dateiprüfung oder ein Fehler ändert die Uhrzeit nicht. Bei gesperrten oder deaktivierten Tresoren zeigt das Menü den jeweiligen Zustand an.

Nach erfolgreichem Entsperren prüft die App die KeePass-Datei alle drei Sekunden auf Änderungen und synchronisiert Vaultwarden jede Minute. Das funktioniert auch im Infobereich und bei deaktivierter Passwortspeicherung. Vaultwarden verwendet die offene CLI-Sitzung. Geänderte, neue und gelöschte Einträge erscheinen nach dem nächsten erfolgreichen Abruf. Suchtext und die Auswahl eines weiterhin sichtbaren Eintrags bleiben erhalten.

Bei Fehlern zeigt die App einen Hinweis und behält die letzten Einträge der betroffenen Quelle. Sie versucht die Aktualisierung im nächsten Intervall erneut. Bei einem geänderten Masterpasswort oder einer abgelaufenen Sitzung über **Einstellungen** erneut entsperren. Beim Sperren endet die Aktualisierung. Laufende Anfragen können noch fertig werden, ihre Ergebnisse werden verworfen.

## Bedienung

**Strg + Alt + K** holt die Suche in den Vordergrund, solange die Anwendung läuft. Mehrere Wörter kombinieren, etwa **prd 100**. Durchsucht werden Titel, Benutzername, Domain, Quelle, SAP-System und Mandant. Die ersten 100 Treffer erscheinen. Mit ↑ und ↓ auswählen, mit Enter oder Doppelklick öffnen. Esc oder das Schließen des Fensters blendet die Anwendung aus. **Beenden** beendet sie. Ist der Shortcut belegt, bleibt die Bedienung über das Symbol im Infobereich möglich.

## SAP und Webseiten

Unterstütztes URL-Muster in KeePass und Vaultwarden, auch mit Anführungszeichen um den Pfad oder einzelne Werte

    cmd://"C:\Program Files (x86)\SAP\FrontEnd\SAPgui\sapshcut.exe" -system=PRD -client=100 -user={USERNAME} -pw={PASSWORD}

Alternativ zwei benutzerdefinierte Textfelder SAP_SYSTEM und SAP_CLIENT anlegen. Die System-ID besteht aus drei Buchstaben oder Ziffern, der Mandant aus drei Ziffern. Benutzer und Passwort kommen aus den Standardfeldern. Zusätzliche Befehlsoptionen werden nicht unterstützt. KeePass-Feldreferenzen werden nicht aufgelöst.

**SAP-Passwort übergeben** ist standardmäßig aus. Aktivieren, wenn die Firma es erlaubt und SAP GUI die Übergabe unterstützt. Das Passwort kann dabei für berechtigte Prozesse sichtbar sein und bei aktivierter [Windows-Prozessprotokollierung](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-auditsettings) im Klartext protokolliert werden.

Für Web-Logins öffnet die App die erste gültige HTTP(S)-Adresse im Standardbrowser. Autofill übernimmt ggf. die Browser-Erweiterung. Einträge ohne Ziel sind nur suchbar. Papierkorb, Vaultwarden-Einträge mit erneuter Passwortabfrage und ungültige SAP-Vorlagen werden ausgelassen.

## Datenschutz und Tests

Die Einstellungen enthalten lokale Pfade, Serveradresse, E-Mail und Checkboxen unter HKCU\Software\Tresorsuche\Launcher. Die gespeicherten Masterpasswörter liegen dort unter protected mit Windows-DPAPI für das Benutzerkonto verschlüsselt. Programme, die unter demselben Konto laufen, können diese Daten grundsätzlich entschlüsseln. Die automatische Entsperrung setzt deshalb ein vertrauenswürdiges Windows-Konto voraus. Den Autostart verwaltet die App unter HKCU\Software\Microsoft\Windows\CurrentVersion\Run im Wert Tresorsuche. Beim Laden verarbeitet es entschlüsselte Tresordaten im Arbeitsspeicher. In der Trefferliste bleiben nur für SAP Passwörter im Speicher. Esc blendet nur aus. Eine sichere Speicherlöschung ist nicht garantiert. Die mitgelieferte CLI nutzt pro Konto ein separates Profil in %LOCALAPPDATA%\Tresorsuche\Profile. Beim Löschen des Programmordners bleiben Einstellungen und Profildaten erhalten. Die App sperrt keine anderen Anwendungen.

Tests im Projektordner mit `.\.venv\Scripts\python.exe -m unittest -v` ausführen. Sie verwenden eine temporäre KDBX-Datei und simulieren CLI, Browser und SAP-Start.


## Für Entwickler

Änderungen an Code oder Build-Dateien auf `main` starten [Windows release](https://github.com/buettnerjulian/vault-launcher/actions/workflows/release.yml). Der Workflow testet die App auf Windows x64, erstellt das ZIP, führt den Paket-Selbsttest aus und veröffentlicht ein privates GitHub-Release. Die Version hat das Format `1.0.Laufnummer.Versuch`. Anschließend aktualisiert der Bot `bucket/tresorsuche.json` auf `main`. Vor der nächsten Änderung mit `git pull --ff-only` synchronisieren. Reine Markdown- und Bucket-Änderungen lösen keinen neuen Build aus. Einen Build kann man auch in GitHub Actions mit **Run workflow** anstoßen.

Nur vertrauenswürdigen Personen Schreibzugriff erteilen. Der Bucket liefert ausführbaren Code, darunter das Anmeldeskript. Die Prüfsumme verifiziert den Download anhand des Manifests aus demselben Repository. Die Windows-Pakete erhalten keine separate Codesignatur.

Für einen neuen Build im Quellprojekt mit Python 3.14 x64 zunächst Setup.cmd und dann `.venv\Scripts\python.exe portable.py` ausführen. prepare.py prüft das Bitwarden-Archiv vor dem Entpacken per SHA-256. Für Updates der eingebetteten CLI die Version und den vertrauenswürdigen Hash aktualisieren und die Anwendung neu bauen. Der Aufruf `.\runtime\python.exe -B runtime\launcher.py --self-test` im entpackten Ordner testet eine temporäre KDBX-Datei, die Ergebnisliste und die CLI-Version ohne ein echtes Konto.
