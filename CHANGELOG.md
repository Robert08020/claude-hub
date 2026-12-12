# Claude Hub – Versionen

Schema: `HAUPT.NEU.FIX` (z. B. 0.2.1)
- **FIX** (letzte Zahl): Fehler behoben, nichts Neues.
- **NEU** (mittlere Zahl): neue Funktion, alles Bisherige läuft weiter.
- **HAUPT** (erste Zahl): Umbau, bei dem man die Integration neu einrichten muss.
- Bis alles fertig und stabil läuft: 0.x. Danach 1.0.0.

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
