"""Claude Hub: zentrale Übersicht aller eigenen Claude-Skripte (nur Anzeige, nur lesend).

Bei Standort Zuhause kann zusätzlich das Ugreen-NAS (nur lesend) eingebunden werden.
"""

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_integration

from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_STANDORT,
    CONF_USERNAME,
    DOMAIN,
    STANDORT_ZUHAUSE,
)
from .portal import PortalSender, ws_registrieren
from .skripte_update import SkriptManager
from .skripte_update import ws_registrieren as skripte_ws_registrieren
from .ugreen import UgreenClient, UgreenCoordinator

PLATFORMS = ["sensor"]
PANEL_URL = "claude-hub"
STATIC_URL = "/claude_hub_static/claude-hub-panel.js"
STATIC_FLAG = f"{DOMAIN}_static"


async def _panel_registrieren(hass: HomeAssistant) -> None:
    """Seitenleisten-Eintrag "Claude Hub" (nur für Administratoren)."""
    if not hass.data.get(STATIC_FLAG):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend" / "claude-hub-panel.js"), False)]
        )
        hass.data[STATIC_FLAG] = True
    integration = await async_get_integration(hass, DOMAIN)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="claude-hub-panel",
        module_url=f"{STATIC_URL}?v={integration.version}",
        sidebar_title="Claude Hub",
        sidebar_icon="mdi:script-text-outline",
        require_admin=True,
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    store = hass.data.setdefault(DOMAIN, {})
    await _panel_registrieren(hass)
    ws_registrieren(hass)
    if "portal" not in store:
        sender = PortalSender(hass)
        await sender.async_laden()
        store["portal"] = sender
        sender.async_neu_starten()
    skripte_ws_registrieren(hass)
    if "skripte" not in store:
        mgr = SkriptManager(hass)
        await mgr.async_laden()
        store["skripte"] = mgr
        mgr.async_neu_starten()
        if mgr.cfg["repo"]:
            hass.async_create_task(mgr.async_pruefen())
    d = entry.data
    if d.get(CONF_STANDORT) == STANDORT_ZUHAUSE and d.get(CONF_HOST):
        client = UgreenClient(
            async_get_clientsession(hass),
            d[CONF_HOST],
            d.get(CONF_PORT, 9443),
            d.get(CONF_USERNAME, ""),
            d.get(CONF_PASSWORD, ""),
        )
        coord = UgreenCoordinator(hass, client)
        await coord.async_refresh()  # kein Abbruch, wenn das NAS gerade aus ist
        store[entry.entry_id] = coord
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_neu_laden))
    return True


async def _neu_laden(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Nach Änderung unter Konfigurieren den Hub neu laden (kein Neustart nötig)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        frontend.async_remove_panel(hass, PANEL_URL)
        daten = hass.data.get(DOMAIN, {})
        daten.pop(entry.entry_id, None)
        sender = daten.pop("portal", None)
        if sender is not None:
            sender.async_stoppen()
        mgr = daten.pop("skripte", None)
        if mgr is not None:
            mgr.async_stoppen()
    return ok
