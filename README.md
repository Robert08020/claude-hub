# Claude Hub

Persönlicher App-Manager für Home Assistant, wie HACS, aber nur für die eigenen Apps und Skripte.

Der Hub selbst ist nur die Hülle: ein Eintrag **Claude Hub** in der Seitenleiste mit Übersicht, Update-Anzeige, App-Verwaltung und Diagnose. Die eigentlichen Apps (z. B. NAS-Anbindung, Portal-Anbindung) liegen in einem **eigenen, privaten GitHub-Repo** und werden einzeln installiert, aktualisiert und zurückgerollt, ohne den Hub zu ändern und ohne Neustart von Home Assistant.

## Installation (HACS)
1. HACS → drei Punkte → **Benutzerdefinierte Repositories** → dieses Repo als Typ **Integration** hinzufügen.
2. **Claude Hub** installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → **Integration hinzufügen** → *Claude Hub* → Standort wählen (Zuhause, Garten, Streumen oder Alle).
4. In der Seitenleiste **Claude Hub** öffnen → Tab **Apps** → Repo (`name/repo`), Branch und bei privatem Repo einen GitHub-Token mit nur Lesezugriff eintragen.

Benötigt Home Assistant 2024.7 oder neuer.

## Eigene Apps
Das Apps-Repo enthält eine `manifest.json` und die App-Ordner:

```json
{
  "skripte": [
    { "id": "meine_app", "typ": "modul", "name": "Meine App", "version": "1.0.0",
      "zweck": "Kurzbeschreibung", "ordner": "apps/meine_app",
      "dateien": ["__init__.py", "panel.js"] },
    { "id": "mein_skript", "name": "Mein Skript", "version": "1.0.0", "zweck": "Kurzbeschreibung",
      "datei": "pyscript/mein_skript.py", "ziel": "pyscript" }
  ]
}
```

- **Modul-App** (`"typ": "modul"`): Python-Paket mit `async_start(hass, hub)` und optional `async_stop`; Sensoren hängt die App über `hub.add_entities([...])` an. Eine optionale `panel.js` liefert eine Karte im Hub-Panel (`mount(el, ctx)`, `update(ctx, el)`).
- **Einzelne Datei**: wird in einen festen Ordner geschrieben (`pyscript`, `python_scripts` oder `skripte`).
- Version in der `manifest.json` hochzählen, ins Repo pushen, im Panel **Aktualisieren**.

## Sicherheit
- Alles Private (Repo-Name, Token, Zugangsdaten der Apps) steht nur auf dem Home Assistant in `.storage`, nie in diesem Repo. Der Token wird nach dem Speichern nie wieder angezeigt.
- Geladen werden nur Dateien aus der `manifest.json`, nur in feste Ordner, nur `.py`, `.yaml`, `.yml`, `.json` (bei Modulen zusätzlich `.js`) bis 512 KB. Vor dem Überschreiben entsteht eine Sicherung, **Zurückrollen** holt sie zurück.
- Apps laufen mit den vollen Rechten von Home Assistant. Deshalb nur Code aus dem eigenen, privaten Repo verwenden.
- Das Panel ist nur für Administratoren sichtbar.

## Versionen
Schema `HAUPT.NEU.FIX`, siehe [CHANGELOG.md](CHANGELOG.md).

Eigenbau für den privaten Gebrauch, ohne Gewähr.
