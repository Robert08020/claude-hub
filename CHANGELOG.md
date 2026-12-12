# Claude Hub – Versionen

Schema: `HAUPT.NEU.FIX` (z. B. 0.2.1)
- **FIX** (letzte Zahl): Fehler behoben, nichts Neues.
- **NEU** (mittlere Zahl): neue Funktion, alles Bisherige läuft weiter.
- **HAUPT** (erste Zahl): Umbau, bei dem man die Integration neu einrichten muss.
- Bis alles fertig und stabil läuft: 0.x. Danach 1.0.0.

## 0.6.2 (2026-12-12)
- Fix: Das NAS-Gerät trägt wieder den Namen des NAS (nicht fest "Ugreen NAS"). Dadurch heißen die Sensoren wieder wie früher (z. B. `sensor.dreiers_welt_ugreen_cpu_auslastung`) und bestehende Dashboards passen.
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
