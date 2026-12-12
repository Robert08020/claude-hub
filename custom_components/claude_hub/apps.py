"""App-Lader: startet die Apps aus /config/claude_hub/apps/<id>/ (installiert über die Karte "Apps").

Der Hub selbst enthält keine eigenen Apps. Eine App ist ein Python-Ordner mit `__init__.py`:

    async def async_start(hass, hub): ...   # hub = HubApi (siehe unten); Sensoren über hub.add_entities([...])
    async def async_stop(hass, hub): ...    # optional

Optional liegt im Ordner eine `panel.js` (Oberfläche der App im Hub-Panel):

    export function mount(el, ctx) {...}    // ctx = { hass, esc, callWS }
    export function update(ctx, el) {...}   // optional, bei jeder Änderung von hass

Apps laufen mit den vollen Rechten von Home Assistant. Deshalb nur Code aus dem eigenen, privaten Repo.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

APPS_ORDNER = "claude_hub/apps"
STATIC_URL = "/claude_hub_apps_static"
PREFIX = "claude_hub_app_"
WS_FLAG = "claude_hub_apps_ws"


class HubApi:
    """Das bekommt jede App beim Start."""

    def __init__(self, hass: HomeAssistant, entry, add_entities, version: str) -> None:
        self.hass = hass
        self.entry = entry          # Config-Eintrag des Hubs (entry_id, Standort in entry.data)
        self.domain = DOMAIN
        self.version = version
        self._add = add_entities

    @property
    def standort(self) -> str:
        return self.entry.data.get("standort", "alle")

    def add_entities(self, entities) -> None:
        """Sensor-Entitäten hinzufügen (gehören zum Hub-Eintrag, bleiben also über Neustarts erhalten)."""
        if self._add is not None and entities:
            self._add(list(entities))


def _finde(pfad: Path) -> list[str]:
    if not pfad.is_dir():
        return []
    return sorted(p.name for p in pfad.iterdir() if p.is_dir() and (p / "__init__.py").exists() and p.name.isidentifier())


def _laden(app_id: str, ordner: Path):
    name = PREFIX + app_id
    spec = importlib.util.spec_from_file_location(
        name, ordner / "__init__.py", submodule_search_locations=[str(ordner)]
    )
    modul = importlib.util.module_from_spec(spec)
    sys.modules[name] = modul
    spec.loader.exec_module(modul)
    return modul


def _panel_stand(ordner: Path) -> int:
    p = ordner / "panel.js"
    return int(p.stat().st_mtime) if p.exists() else 0


class AppLader:
    def __init__(self, hass: HomeAssistant, api: HubApi) -> None:
        self.hass = hass
        self.api = api
        self.apps: dict[str, dict] = {}

    async def async_starten(self) -> None:
        basis = Path(self.hass.config.path(APPS_ORDNER))
        for key in [k for k in sys.modules if k.startswith(PREFIX)]:
            del sys.modules[key]  # frischer Stand nach einem Update
        for app_id in await self.hass.async_add_executor_job(_finde, basis):
            eintrag = {"modul": None, "fehler": "", "panel": await self.hass.async_add_executor_job(_panel_stand, basis / app_id)}
            self.apps[app_id] = eintrag
            try:
                modul = await self.hass.async_add_executor_job(_laden, app_id, basis / app_id)
                eintrag["modul"] = modul
                await modul.async_start(self.hass, self.api)
            except Exception as err:  # noqa: BLE001 - eine fehlerhafte App darf den Hub nicht stoppen
                eintrag["fehler"] = f"{type(err).__name__}: {err}"[:300]
                _LOGGER.exception("Claude Hub: App '%s' konnte nicht starten", app_id)

    async def async_stoppen(self) -> None:
        for app_id, e in self.apps.items():
            stop = getattr(e["modul"], "async_stop", None)
            if stop is not None:
                try:
                    await stop(self.hass, self.api)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Claude Hub: App '%s' konnte nicht sauber stoppen", app_id)
        self.apps.clear()

    def liste(self) -> list[dict]:
        return [
            {"id": i, "ui": bool(e["panel"]), "v": e["panel"], "fehler": e["fehler"]}
            for i, e in self.apps.items()
        ]


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/apps_liste"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_liste(hass, connection, msg):
    lader = hass.data.get(DOMAIN, {}).get("apps")
    connection.send_result(msg["id"], lader.liste() if lader else [])


def ws_registrieren(hass: HomeAssistant) -> None:
    if hass.data.get(WS_FLAG):
        return
    websocket_api.async_register_command(hass, _ws_liste)
    hass.data[WS_FLAG] = True
