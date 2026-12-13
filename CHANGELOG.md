# Claude Hub – Versionen

Schema: `HAUPT.NEU.FIX` (z. B. 0.2.1)
- **FIX** (letzte Zahl): Fehler behoben, nichts Neues.
- **NEU** (mittlere Zahl): neue Funktion, alles Bisherige läuft weiter.
- **HAUPT** (erste Zahl): Umbau, bei dem man die Integration neu einrichten muss.
- Bis alles fertig und stabil läuft: 0.x. Danach 1.0.0.

## 0.10.6 (2026-12-13)
- Fix: Installieren, Aktualisieren und Zurückrollen einer App brachen mit "expected str at 'id'. Got 47" ab, weil das Feld `id` in Home-Assistant-Websocket-Nachrichten die laufende Nummer ist. Das Feld heißt jetzt `app`.

## 0.10.5 (2026-12-13)
- Geändert: Bei "nicht gefunden" erklärt der Hub jetzt, woran es liegt: Repo nicht sichtbar (Token ohne Zugriff), Branch falsch oder Datei nicht im Hauptordner.

## 0.10.4 (2026-12-13)
- Neu: Jede App-Karte hat einen Kopf vom Hub: Name, darunter "Version x" bzw. "Version x → Update y", rechts die Pille "Aktuell" (grün) oder "Update möglich" (gelb). Der Betriebszustand der App (z. B. NAS online, Portal ok) steht darunter im Inhalt der Karte.

## 0.10.3 (2026-12-13)
- Geändert: Die Karte "Hub-Update" erscheint nur noch, wenn ein Update verfügbar ist (mit Hinweis "Update verfügbar" hinter dem Titel und dem Installieren-Knopf). Ist der Hub aktuell, fehlt die Karte. Der Hinweis steht auch oben in der Status-Liste.

## 0.10.2 (2026-12-13)
- Neu: In der Karte "Hub-Update" steht hinter dem Titel ein Hinweis: "Update verfügbar" (gelb) oder "aktuell" (grün).

## 0.10.1 (2026-12-13)
- Geändert: Der Knopf "Einstellungen" steht jetzt rechts neben den Registerkarten (nicht mehr in der Karte "Hub-Update").

## 0.10.0 (2026-12-13)
- Neu: **Modernes Panel** mit Registerkarten (Übersicht, Apps, Diagnose), Status-Anzeige oben ("Alles in Ordnung", "Hinweis", "Fehler" mit Liste der Gründe), Badge mit Anzahl verfügbarer App-Updates, Menüknopf auf dem Handy und passenden Status-Farben in hellem und dunklem Design.
- Neu: **Diagnose** mit Zusammenfassung (Versionen, Repo-Status, Apps mit Fehlern) und Knopf "Diagnose kopieren". Enthält nie Passwörter oder Token.
- Neu: Icon für HA und HACS (`brand/icon.png`), Mindestversion Home Assistant 2024.7 in `hacs.json`, neue `README.md` mit Installation, App-Aufbau und Sicherheit.
- Geändert: Die Karte "Apps" liegt im eigenen Tab, die Oberflächen der Apps in der Übersicht.

## 0.9.1 (2026-12-12)
- Fix: In der Karte "Apps" wird auch die ganze GitHub-Adresse (`https://github.com/name/repo`) als Repo akzeptiert und automatisch auf `name/repo` gekürzt.

## 0.9.0 (2026-12-12)
- Umbau: **Der Hub ist nur noch die Hülle.** Ugreen NAS und Portal sind keine eingebauten Teile mehr, sondern Apps im eigenen (privaten) Repo `claude_hub_apps`. Im öffentlichen Hub-Repo steht nichts Eigenes mehr.
- Neu: **App-Lader.** Apps liegen in `/config/claude_hub/apps/<id>/` (Python-Paket mit `async_start`/`async_stop`, optional `panel.js` für eine Karte im Panel). Sie hängen ihre Sensoren über den Hub an, Geräte und Entity-IDs bleiben dabei gleich.
- Neu: Die Karte "Apps" installiert und aktualisiert auch Apps mit mehreren Dateien (`"typ": "modul"` in der `manifest.json`). Nach einem Update lädt der Hub neu, ohne HA-Neustart. Zurückrollen geht auch hier.
- Geändert: Die Einrichtung fragt nur noch den Standort. Das NAS und das Portal werden in den Karten der jeweiligen App eingetragen (nicht mehr unter "Konfigurieren"). Bestehende NAS-Zugangsdaten und Portal-Einstellungen werden von den Apps übernommen.
- Hinweis zum Update: Nach dem Hub-Update fehlen NAS-Sensoren und Portal-Übertragung, bis die Apps "ugreen" und "portal" in der Karte "Apps" installiert sind.

## 0.8.0 (2026-12-12)
- Neu: **Apps-Updates.** Neue Karte "Apps" im Panel: Eigene Skripte werden einzeln aus einem eigenen GitHub-Repo (`claude_hub_apps`, auch privat) installiert, aktualisiert und zurückgerollt, ohne die Integration zu ändern und ohne HA-Neustart. Repo, Branch und Token stehen nur auf dem HAOS.
- Sicherheit: Es werden nur Dateien aus der `manifest.json` des Repos geladen, nur in feste Ordner (`/config/pyscript`, `/config/python_scripts`, `/config/claude_hub/skripte`), nur .py/.yaml/.yml/.json bis 512 KB, optional mit Prüfsumme. Vor dem Überschreiben wird eine Sicherung (.bak) angelegt. Nach einem pyscript-Update wird pyscript neu geladen.
- Prüfung auf neue Versionen alle 6 Stunden und auf Knopfdruck.

## 0.7.1 (2026-12-12)
- Neu: Ugreen-NAS zeigt die Festplattennutzung je Speicherpool: Sensoren "<Pool> belegt Prozent", "<Pool> belegt" und "<Pool> gesamt" (GB). Im Panel mit Füllbalken in der NAS-Karte. Die Gesamtwerte (Speicher belegt/gesamt/Prozent) bleiben unverändert.
- Geändert: Im Panel stehen die Plattentemperaturen in einer Zeile ("Platten: 1 – 44 °C / 2 – 41 °C / 3 – 38 °C").

## 0.7.0 (2026-12-12)
- Neu: **Portal-Anbindung** mit Formular im Panel (Karte "Portal"): Portal-Adresse (https), API-Key und Liste der Sensoren werden direkt eingegeben und nur auf dem Home Assistant gespeichert (`.storage/claude_hub_portal`), nichts davon im Repo.
- Neu: Der Hub sendet die gewählten Sensoren bei jeder Änderung und alle 5 Minuten (Werte plus Zustandswechsel mit Uhrzeit, bei Ausfall des Portals wird nachgesendet) und holt Befehle des Portals ab. Befehle werden nur für Sensoren aus der eigenen Liste ausgeführt.
- Ersetzt das bisherige pyscript `portal_sync.py` (gleiches Protokoll, Portal bleibt unverändert).

## 0.6.2 (2026-12-12)
- Fix: Das NAS-Gerät trägt wieder den Namen des NAS (nicht fest "Ugreen NAS"). Dadurch heißen die Sensoren wieder wie früher (Schema `sensor.<nas-name>_ugreen_cpu_auslastung`) und bestehende Dashboards passen.
- Fix: Plattennamen im Panel ohne überflüssiges Präfix; Karte "Hub-Update" richtet sich oben aus.

## 0.6.1 (2026-12-12)
- Fix: Rückfall-Übersetzung `translations/en.json` (gleiche deutschen Texte), damit Feldnamen und Beschreibungen im Konfigurieren-Dialog erscheinen.

## 0.6.0 (2026-12-12)
- Neu: Eintrag **Claude Hub** in der Seitenleiste (nur Administratoren). Zeigt Version, Update-Status (über den HACS-Update-Eintrag, mit Knopf *Update installieren* und *Jetzt neu starten*), das Ugreen-NAS (Status, CPU, RAM, Temperaturen, Speicher) und alle Skripte mit Version und Zweck. Knopf *Einstellungen* öffnet die Hub-Konfiguration.
- Hinweis: Der Hub startet weiterhin keine Skripte.

## 0.5.0 (2026-12-12)
- Neu: Knopf **Konfigurieren** am Hub: Ugreen-NAS später eintragen, ändern oder entfernen, ohne den Hub zu löschen. Der Hub lädt danach selbst neu (kein Neustart).

## 0.4.0 (2026-12-12)
- Neu: Ugreen-NAS (v0.5.1) ist im Hub eingebaut, nur bei Standort Zuhause, Zugang wird bei der Einrichtung in Home Assistant eingegeben (optional, IP leer = ohne NAS).
- Neu: Private Skriptliste `/config/claude_hub_skripte.json` nur auf dem HAOS; `skripte.json` im Repo bleibt leer.
- Hinweis: Zum Aktivieren des NAS den Hub einmal entfernen und neu hinzufügen. Vorher die alte Integration "Ugreen NAS (eigene)" löschen, damit die Sensoren ihre Namen behalten.

## 0.3.0 (2026-12-12)
- Neu: Ugreen-NAS-Integration (v0.5.0) im Hub eingetragen, nur Standort Zuhause.

## 0.2.0 (2026-12-12)
- Neu: Standort-Auswahl bei der Einrichtung (Zuhause, Garten, Streumen, Alle).
- Neu: Feld `standorte` pro Skript in `skripte.json`.

## 0.1.0 (2026-11-18)
- Grundgerüst: Übersicht und ein Sensor pro Skript, nur lesend.
