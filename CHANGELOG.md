# Claude Hub – Versionen

Schema: `HAUPT.NEU.FIX` (z. B. 0.2.1)
- **FIX** (letzte Zahl): Fehler behoben, nichts Neues.
- **NEU** (mittlere Zahl): neue Funktion, alles Bisherige läuft weiter.
- **HAUPT** (erste Zahl): Umbau, bei dem man die Integration neu einrichten muss.
- Bis alles fertig und stabil läuft: 0.x. Danach 1.0.0.

## 0.3.1 (2026-12-12)
- Ugreen NAS (v0.5.1) hat ein eigenes Repo `ugreen-nas` (HACS erlaubt nur eine Integration pro Repo); im Hub weiter als Skript für Zuhause gelistet.

## 0.3.0 (2026-12-12)
- Neu: Ugreen-NAS-Integration (v0.5.0) im Hub eingetragen, nur Standort Zuhause.

## 0.2.0 (2026-12-12)
- Neu: Standort-Auswahl bei der Einrichtung (Zuhause, Garten, Streumen, Alle).
- Neu: Feld `standorte` pro Skript in `skripte.json`.

## 0.1.0 (2026-11-18)
- Grundgerüst: Übersicht und ein Sensor pro Skript, nur lesend.
