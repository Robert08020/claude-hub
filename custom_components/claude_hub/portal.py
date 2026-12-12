"""Portal-Anbindung: sendet gewählte Sensoren an das eigene Portal und holt Befehle ab.

Alles Private (Adresse, API-Key, Sensorliste) steht nur auf dem HAOS (HA-Speicher
`.storage/claude_hub_portal`) und wird im Hub-Panel eingegeben. Im Repo steht nichts davon.
Protokoll wie das frühere pyscript: POST ha-api/ha-send.php, GET ha-api/ha-receive.php,
Header X-API-Key.
"""

from __future__ import annotations

import logging
from datetime import timedelta

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "claude_hub_portal"
INTERVALL = timedelta(minutes=5)
MAX_EREIGNISSE = 200
WS_FLAG = "claude_hub_portal_ws"


class PortalSender:
    """Sendet Werte und Zustandswechsel an das Portal."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store = Store(hass, 1, STORE_KEY)
        self.cfg = {"url": "", "api_key": "", "entities": [], "aktiv": False}
        self.status = {"letzte_ok": None, "fehler": "", "befehle": 0}
        self._ereignisse: list[dict] = []
        self._unsub: list = []
        self._busy = False

    # ---- Einstellungen -------------------------------------------------
    async def async_laden(self) -> None:
        daten = await self._store.async_load()
        if isinstance(daten, dict):
            self.cfg.update({k: daten[k] for k in self.cfg if k in daten})

    async def async_speichern(self, url: str, api_key: str, entities: list[str], aktiv: bool) -> None:
        url = url.strip().rstrip("/")
        if url and not url.lower().startswith("https://"):
            raise ValueError("Die Portal-Adresse muss mit https:// beginnen.")
        if api_key.strip():  # leer = alten Key behalten
            self.cfg["api_key"] = api_key.strip()
        self.cfg["url"] = url
        self.cfg["entities"] = sorted({e.strip() for e in entities if e.strip()})
        self.cfg["aktiv"] = bool(aktiv)
        await self._store.async_save(self.cfg)
        self.async_neu_starten()

    def oeffentlich(self) -> dict:
        """Daten fürs Formular (den Key nie herausgeben)."""
        return {
            "url": self.cfg["url"],
            "key_gesetzt": bool(self.cfg["api_key"]),
            "entities": list(self.cfg["entities"]),
            "aktiv": self.cfg["aktiv"],
            **self.status,
        }

    # ---- Start / Stopp -------------------------------------------------
    @callback
    def async_stoppen(self) -> None:
        while self._unsub:
            self._unsub.pop()()

    @callback
    def async_neu_starten(self) -> None:
        self.async_stoppen()
        c = self.cfg
        if not (c["aktiv"] and c["url"] and c["api_key"] and c["entities"]):
            return
        self._unsub.append(async_track_state_change_event(self.hass, c["entities"], self._geaendert))
        self._unsub.append(async_track_time_interval(self.hass, self._zeit, INTERVALL))
        self.hass.async_create_task(self.async_senden())

    @callback
    def _geaendert(self, event: Event) -> None:
        neu = event.data.get("new_state")
        if neu is None or neu.state in ("unknown", "unavailable"):
            return
        self._ereignisse.append(
            {"entity_id": neu.entity_id, "zeit": int(neu.last_changed.timestamp()), "state": neu.state}
        )
        del self._ereignisse[:-MAX_EREIGNISSE]
        self.hass.async_create_task(self.async_senden())

    async def _zeit(self, _now) -> None:
        await self.async_senden()

    # ---- Senden / Abholen ----------------------------------------------
    async def async_senden(self) -> bool:
        c = self.cfg
        if self._busy or not (c["url"] and c["api_key"]):
            return False
        self._busy = True
        kopf = {"X-API-Key": c["api_key"]}
        sitzung = async_get_clientsession(self.hass)
        zeitlimit = ClientTimeout(total=15)
        try:
            werte = {}
            for eid in c["entities"]:
                st = self.hass.states.get(eid)
                if st is not None and st.state not in ("unknown", "unavailable"):
                    werte[eid] = st.state
            gesendet = list(self._ereignisse)
            paket = {"werte": werte, "ereignisse": gesendet}
            async with sitzung.post(
                f"{c['url']}/ha-api/ha-send.php", json=paket, headers=kopf, timeout=zeitlimit
            ) as antwort:
                if antwort.status != 200:
                    raise ClientError(f"Portal antwortet mit Status {antwort.status}")
            del self._ereignisse[: len(gesendet)]

            async with sitzung.get(
                f"{c['url']}/ha-api/ha-receive.php", headers=kopf, timeout=zeitlimit
            ) as antwort:
                if antwort.status == 200:
                    await self._befehle(await antwort.json(content_type=None))

            self.status["letzte_ok"] = dt_util.now().isoformat(timespec="seconds")
            self.status["fehler"] = ""
            return True
        except (ClientError, TimeoutError, ValueError) as err:
            self.status["fehler"] = str(err) or "Portal nicht erreichbar"
            _LOGGER.warning("Claude Hub: Portal-Übertragung fehlgeschlagen: %s", self.status["fehler"])
            return False
        finally:
            self._busy = False

    async def _befehle(self, antwort) -> None:
        """Befehle vom Portal ausführen, aber nur für Sensoren/Geräte aus der eigenen Liste."""
        for b in (antwort or {}).get("commands", []) if isinstance(antwort, dict) else []:
            eid = str(b.get("entity_id", ""))
            dienst = str(b.get("service", ""))
            if eid not in self.cfg["entities"] or "." not in dienst:
                continue
            domain, name = dienst.split(".", 1)
            if domain != eid.split(".", 1)[0]:
                continue
            daten = b.get("data") if isinstance(b.get("data"), dict) else {}
            await self.hass.services.async_call(domain, name, {**daten, "entity_id": eid})
            self.status["befehle"] += 1


# ---- Websocket für das Panel ---------------------------------------------
def _sender(hass: HomeAssistant) -> PortalSender | None:
    from .const import DOMAIN

    return hass.data.get(DOMAIN, {}).get("portal")


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/portal_get"})
@websocket_api.require_admin
@callback
def _ws_get(hass, connection, msg):
    s = _sender(hass)
    connection.send_result(msg["id"], s.oeffentlich() if s else None)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "claude_hub/portal_set",
        vol.Required("url"): str,
        vol.Optional("api_key", default=""): str,
        vol.Required("entities"): [str],
        vol.Required("aktiv"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set(hass, connection, msg):
    s = _sender(hass)
    if s is None:
        connection.send_error(msg["id"], "nicht_bereit", "Portal-Funktion nicht geladen")
        return
    try:
        await s.async_speichern(msg["url"], msg["api_key"], msg["entities"], msg["aktiv"])
    except ValueError as err:
        connection.send_error(msg["id"], "ungueltig", str(err))
        return
    connection.send_result(msg["id"], s.oeffentlich())


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/portal_send"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_send(hass, connection, msg):
    s = _sender(hass)
    if s is not None:
        await s.async_senden()
    connection.send_result(msg["id"], s.oeffentlich() if s else None)


def ws_registrieren(hass: HomeAssistant) -> None:
    if hass.data.get(WS_FLAG):
        return
    websocket_api.async_register_command(hass, _ws_get)
    websocket_api.async_register_command(hass, _ws_set)
    websocket_api.async_register_command(hass, _ws_send)
    hass.data[WS_FLAG] = True
