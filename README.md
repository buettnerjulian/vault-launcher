# Vault Launcher für Windows x64

Lokale Suche für KeePass und Vaultwarden mit globalem Shortcut, Browser- und SAP-GUI-Start. Vault Launcher steht unter [GPLv3](LICENSE) und nutzt unter anderem Qt und PySide6 unter LGPLv3. Siehe [Lizenzhinweise und Quellcode](THIRD_PARTY.md).

## Installation mit Scoop

Voraussetzungen sind Windows x64, Scoop und Git (bei Bedarf mit `scoop install git` installieren). Der Download funktioniert ohne GitHub-Konto oder GitHub CLI. Den gemeinsamen Bucket einmal pro Windows-Konto einrichten.

```powershell
scoop bucket add tools https://github.com/buettnerjulian/scoop-bucket.git
```

Danach genügt für die Installation

```powershell
scoop install vault-launcher
```

Über das Startmenü **Vault Launcher** oder mit `vault-launcher` starten. Beim ersten Start richtet die App den Autostart für das eigene Konto ein. Mit aktiviertem Autostart prüft die App bei jeder Windows-Anmeldung den registrierten Bucket auf Updates, bevor die Tray-App startet. Eine bestehende Registrierung mit dem Namen **privat** bleibt nutzbar. Bei fehlender Verbindung startet die vorhandene Version, sofern sie verfügbar ist.

Für ein manuelles Update die Anwendung im Infobereich beenden, dann `scoop update` und `scoop update vault-launcher` ausführen. Zum Entfernen nach dem Beenden `scoop uninstall vault-launcher` verwenden. Der gemeinsame Bucket kann für weitere Tools registriert bleiben.

Wer von `tresorsuche` wechselt, beendet zuerst die alte App, installiert und startet Vault Launcher und prüft den Autostart. Danach kann das alte Paket mit `scoop uninstall tresorsuche` entfernt werden. Lokale Einstellungen und Profildaten bleiben erhalten. Zum Löschen gespeicherter Masterpasswörter vorher die automatische Entsperrung in den Einstellungen deaktivieren.

## Portable Alternative

**Tresorsuche.zip** vollständig in einen eigenen Benutzerordner entpacken. **Tresorsuche\VaultLauncher.exe** startet die Anwendung mit eigenem Schloss-Symbol. Die EXE ist unsigniert. Die Startmenü-Verknüpfung von Scoop und **Start.cmd** verwenden direkt die mitgelieferte Python-Laufzeit. Den Unterordner runtime mitkopieren. Er enthält Python, Qt, den KeePass-Leser und die Bitwarden-CLI 2026.11.0. Kein Setup, kein Scoop und keine Administratorrechte erforderlich. SAP GUI muss für SAP bereits installiert sein. Auf Firmenrechnern gelten die lokalen Ausführungsrichtlinien.

## Einrichten

1. KeePass und/oder Vaultwarden aktivieren. Bei KeePass die KDBX-Datei und ggf. die Schlüsseldatei auswählen.
2. Für Vaultwarden die HTTPS-Basisadresse (z. B. https://vault.example.org), E-Mail und Masterpasswort eintragen. Bei aktivierter Authenticator-App zur ersten Anmeldung einen aktuellen sechsstelligen Code eingeben. Andere Zweitfaktoren und SSO sind in dieser Oberfläche nicht implementiert. Die CLI benötigt für die erste Anmeldung und die Synchronisierung eine Verbindung zum Server.
3. Das vertrauenswürdige lokale SAP-Programm sapshcut.exe auswählen, falls es nicht automatisch gefunden wurde. Der im Tresoreintrag genannte Programmpfad wird ignoriert.
4. Masterpasswörter einmal eingeben und **Speichern und entsperren** wählen. Nur erfolgreich geöffnete Tresore erhalten ein gespeichertes Passwort. Für KeePass mit reiner Schlüsseldatei das Passwort leer lassen. Einmalcodes werden nicht gespeichert.

## Windows-Anmeldung und Infobereich

Beim ersten normalen Start aktiviert die App den Autostart für das aktuelle Windows-Konto. Danach startet sie bei der Anmeldung ohne Fenster. Das türkisfarbene Schloss im Infobereich öffnet die Suche. Rechtsklick bietet **Öffnen**, **Einstellungen**, **Sperren** und **Beenden**. Den Ordner an seinem Speicherort belassen. Nach dem Verschieben die App beenden und am neuen Ort einmal starten.

In **Einstellungen** lässt sich der Autostart unabhängig vom Speichern der Passwörter abschalten. Leere Passwortfelder verwenden die gespeicherten Werte, solange das Konto oder die Dateipfade unverändert bleiben. Neue Passwörter ersetzen die alten nach erfolgreichem Laden. Einen Tresor abwählen und speichern entfernt sein gespeichertes Passwort. Bei geöffnetem Tresor übernimmt **Speichern** Änderungen, einschließlich des Löschens gespeicherter Passwörter beim Abschalten der Automatik. **Zurück zur Suche** oder Esc verwirft ungespeicherte Eingaben. Unveränderte Tresore bleiben während der Bearbeitung geöffnet.

Beim Start lädt die App die ausgewählten Tresore unabhängig voneinander. Bei aktivierter Automatik schützt sie beim Sperren von Windows die aktuelle Liste mit Windows-DPAPI im Arbeitsspeicher. Nach der Entsperrung steht die Suche sofort wieder zur Verfügung. Die App aktualisiert die Einträge im Hintergrund mit der vorhandenen Sitzung. Bei fehlender Verbindung bleibt der letzte Stand verfügbar. Bei fehlendem Netzwerk, geänderten Zugangsdaten oder einer erneuten Zwei-Faktor-Abfrage über **Einstellungen** noch einmal entsperren. **Sperren** verlangt bis zum erneuten manuellen Entsperren oder einem Neustart der App eine neue Eingabe. Bei aktivierter Automatik entfällt die Fünf-Minuten-Sperre. Beim Sperren von Windows wird die Trefferliste geleert.

## Automatische Aktualisierung

Rechtsklick auf das Schloss im Infobereich → **Jetzt aktualisieren** lädt alle entsperrten Tresore sofort neu. KeePass liest die Datei auch bei unverändertem Dateidatum erneut ein. Eine laufende Vaultwarden-Synchronisierung wird abgewartet. Windows kann das Ergebnis als Benachrichtigung anzeigen.

Unter **Zuletzt erfolgreich aktualisiert** stehen für beide Quellen das lokale Datum und die Uhrzeit des letzten erfolgreichen Einlesens oder Synchronisierens. Diese Zeiten bleiben je Datenbank und Konto über Neustarts erhalten. Eine reine Dateiprüfung oder ein Fehler ändert die Uhrzeit nicht. Bei gesperrten oder deaktivierten Tresoren zeigt das Menü den jeweiligen Zustand an.

Nach erfolgreichem Entsperren prüft die App die KeePass-Datei alle drei Sekunden auf Änderungen und synchronisiert Vaultwarden jede Minute. Das funktioniert auch im Infobereich und bei deaktivierter Passwortspeicherung. Vaultwarden verwendet die offene CLI-Sitzung. Geänderte, neue und gelöschte Einträge erscheinen nach dem nächsten erfolgreichen Abruf. Suchtext und die Auswahl eines weiterhin sichtbaren Eintrags bleiben erhalten.

Bei Fehlern zeigt die App einen Hinweis und behält die letzten Einträge der betroffenen Quelle. Sie versucht die Aktualisierung im nächsten Intervall erneut. Bei einem geänderten Masterpasswort oder einer abgelaufenen Sitzung über **Einstellungen** erneut entsperren. Beim Sperren endet die Aktualisierung. Laufende Anfragen können noch fertig werden, ihre Ergebnisse werden verworfen.

## Bedienung

**Strg + Alt + J** öffnet standardmäßig die Suche. Zum Ändern über das Tray-Symbol **Einstellungen** öffnen, in **Globaler Shortcut** klicken, die gewünschte Kombination drücken und **Shortcut übernehmen** wählen. Die Änderung gilt sofort und bleibt nach einem Neustart erhalten. Offene Tresore bleiben entsperrt. Zum Deaktivieren das Feld leeren und übernehmen.

Für Buchstaben, Ziffern, Leertaste und Navigationstasten mindestens Strg, Alt oder die Windows-Taste verwenden. Umschalt ist zusätzlich möglich. Funktionstasten außer F12 sind auch einzeln erlaubt. Wenn Windows die neue Kombination ablehnt, bleibt der bisherige Shortcut aktiv. Das Tray-Symbol zeigt den aktuellen Status.

Mehrere Wörter kombinieren, etwa **prd 100**. Durchsucht werden Titel, Benutzername, Quelle und das angezeigte Ziel einschließlich Webpfad oder SAP-Systemname. Die ersten 100 Treffer erscheinen. Mit ↑ und ↓ auswählen, mit Enter oder Doppelklick öffnen. Esc oder das Schließen des Fensters blendet die Anwendung aus. **Beenden** beendet sie.

### Passwort kopieren

Eine Zeile auswählen und **Passwort kopieren** oder **Strg + Umschalt + C** drücken. Das funktioniert in der Suche für KeePass und Vaultwarden, auch bei deaktivierter SAP-Passwortübergabe. Alle Ziele desselben Eintrags verwenden dasselbe Passwort. Fehlt es, bleibt die Schaltfläche deaktiviert.

Nach 30 Sekunden, beim Sperren oder beim Beenden entfernt die Anwendung ihre Kopie aus der Zwischenablage. Zwischenzeitlich kopierte Inhalte bleiben erhalten. Die App kennzeichnet das Passwort für den [Ausschluss aus Windows-Verlauf und Cloud-Zwischenablage](https://learn.microsoft.com/en-us/windows/win32/dataxchg/clipboard-formats#cloud-clipboard-and-clipboard-history-formats). Andere Programme und Zwischenablage-Manager können die Kopie währenddessen lesen.

## SAP und Webseiten

Unterstütztes URL-Muster in KeePass und Vaultwarden, auch mit Anführungszeichen um den Pfad oder einzelne Werte

    cmd://"C:\Program Files (x86)\SAP\FrontEnd\SAPgui\sapshcut.exe" -system=PRD -client=100 -user={USERNAME} -pw={PASSWORD}

Auch die Kurzform ohne Pfad und Dateiendung funktioniert. Optional öffnet `-maxgui` das Fenster maximiert und `-l=DE` wählt die Sprache über einen zweibuchstabigen Code. Eine Webadresse ist dafür nicht erforderlich.

    cmd://sapshcut -maxgui -system=Q40 -client=100 -user={USERNAME} -pw={PASSWORD} -l=DE -sysname=Beispiel Büro: Q40 (S/4HANA Entwicklung)

Nach `-sysname` kann ein Gleichheitszeichen oder ein Leerzeichen stehen. Auch diese Schreibweise funktioniert.

    cmd://sapshcut -maxgui -system=EK1 -client=100 -user={USERNAME} -pw={PASSWORD} -l=DE -sysname Beispiel: EK1 (Dev. ERP)

Der optionale Systemname darf Leerzeichen und Bindestriche enthalten. Er ist durchsuchbar und wird als einzelnes Argument in der Form `-sysname="Beispiel: EK1 (Dev. ERP)"` übergeben. In der Vorlage sind die Anführungszeichen optional. Als `%20` kodierte Leerzeichen erkennt die Anwendung ebenfalls.

Nach dem Start zeigt das Tray-Menü bis zu 20 Sekunden lang den Prozessstatus von SAP Shortcut und bei rechtzeitiger Beendigung den Exitcode. Exitcode 0 bestätigt allein noch keine erfolgreiche Anmeldung am SAP-System. Bei Problemen auch prüfen, ob KeePass und Vault Launcher dieselbe Installation von `sapshcut.exe` nutzen.

KeePass verwendet das URL-Feld und zusätzliche URL-Felder wie `URL 2`, `URL_3` oder `KP2A_URL_1`. Einträge mit leerem Haupt-URL-Feld oder ausschließlich Leerzeichen darin bleiben ausgeblendet. Vaultwarden verwendet die URI-Liste des Logins.

Fehlt der lokale Programmpfad, fragt die App beim ersten SAP-Start nach der installierten `sapshcut.exe` und speichert die Auswahl. Alternativ zwei benutzerdefinierte Textfelder SAP_SYSTEM und SAP_CLIENT für die Zuordnung anlegen. Die System-ID besteht aus drei Buchstaben oder Ziffern, der Mandant aus drei Ziffern. Benutzer und Passwort kommen aus den Standardfeldern. Andere Befehlsoptionen werden nicht unterstützt. KeePass-Feldreferenzen werden nicht aufgelöst.

**SAP-Passwort übergeben** ist standardmäßig aus. Aktivieren, wenn die Firma es erlaubt und SAP GUI die Übergabe unterstützt. Das Passwort kann dabei für berechtigte Prozesse sichtbar sein und bei aktivierter [Windows-Prozessprotokollierung](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-auditsettings) im Klartext protokolliert werden.

Jede unterschiedliche HTTP(S)-Adresse und jedes gültige SAP-Ziel erhält eine eigene Zeile. Zwei Webadressen und ein SAP-Befehl ergeben also drei Treffer. Webadressen erscheinen zuerst. Mit `web` oder `gui` lässt sich die Suche eingrenzen. Ein ungültiger SAP-Befehl blockiert keine weiteren Ziele.

Die Zielspalte zeigt bei Webadressen den Pfad. Unterscheiden sich Adressen nur durch Parameter oder Fragmente, werden sie in der Reihenfolge des Eintrags nummeriert. Beim Öffnen erhält der Browser die vollständige Adresse. Die SAP-Zeile zeigt System und Mandant, beispielsweise **SAP GUI · PRD / 100**, und gegebenenfalls Systemname, Sprache und Fensteroption.

Autofill übernimmt ggf. die Browser-Erweiterung. Bei Treffern ohne startbares Ziel lässt sich das Passwort ebenfalls kopieren. Papierkorb und Vaultwarden-Einträge mit erneuter Passwortabfrage werden ausgelassen.

## Datenschutz und Tests

Die Einstellungen enthalten lokale Pfade, Serveradresse, E-Mail und Checkboxen unter HKCU\Software\Tresorsuche\Launcher. Die gespeicherten Masterpasswörter liegen dort unter protected mit Windows-DPAPI für das Benutzerkonto verschlüsselt. Programme, die unter demselben Konto laufen, können diese Daten grundsätzlich entschlüsseln. Die automatische Entsperrung setzt deshalb ein vertrauenswürdiges Windows-Konto voraus. Den Autostart verwaltet die App unter HKCU\Software\Microsoft\Windows\CurrentVersion\Run im Wert Tresorsuche.

Beim Laden verarbeitet die App entschlüsselte Tresordaten im Arbeitsspeicher. Die Trefferliste hält Eintragspasswörter mit Windows-DPAPI verschlüsselt. Zum Kopieren oder zur aktivierten SAP-Passwortübergabe entschlüsselt die App das ausgewählte Passwort. Esc blendet nur aus. Eine sichere Speicherlöschung ist nicht garantiert. Die mitgelieferte CLI nutzt pro Konto ein separates Profil in %LOCALAPPDATA%\Tresorsuche\Profile. Beim Löschen des Programmordners bleiben Einstellungen und Profildaten erhalten. Die App sperrt keine anderen Anwendungen.

Tests im Projektordner mit `.\.venv\Scripts\python.exe -m unittest -v` ausführen. Sie verwenden eine temporäre KDBX-Datei und simulieren CLI, Browser, Zwischenablage und SAP-Start.


## Für Entwickler

Änderungen an Code oder Build-Dateien auf `main` starten [Windows release](https://github.com/buettnerjulian/vault-launcher/actions/workflows/release.yml). Der Workflow testet die App auf Windows x64, erstellt das ZIP, führt den Paket-Selbsttest aus und veröffentlicht ein GitHub-Release. Die Version hat das Format `1.0.Laufnummer.Versuch`. Danach schreibt ein eigener Job die Datei `bucket/vault-launcher.json` in den [Scoop-Bucket](https://github.com/buettnerjulian/scoop-bucket). Die App wird direkt per HTTPS geladen und die Bitwarden-CLI direkt von Scoop. Das Manifest enthält für beide Downloads SHA-256-Prüfsummen. Für die portable Verwendung das vollständige Archiv `Tresorsuche.zip` wählen. `VaultLauncher.zip` ist der Teil für Scoop ohne die CLI.

Der Schreibzugriff des Deploy-Keys im Actions-Secret `SCOOP_BUCKET_DEPLOY_KEY` umfasst das komplette Bucket-Repository. Nur vertrauenswürdigen Personen Schreibzugriff auf die Repositories erteilen. Windows-Pakete erhalten keine separate Codesignatur.

Für einen neuen Build im Quellprojekt mit Python 3.14 x64 zunächst Setup.cmd und dann `.venv\Scripts\python.exe portable.py` ausführen. prepare.py prüft das Bitwarden-Archiv vor dem Entpacken per SHA-256. Für Updates der eingebetteten CLI die Version und den vertrauenswürdigen Hash aktualisieren und die Anwendung neu bauen. Der Aufruf `.\runtime\python.exe -B runtime\launcher.py --self-test` im entpackten Ordner testet eine temporäre KDBX-Datei, die Ergebnisliste und die CLI-Version ohne ein echtes Konto.
