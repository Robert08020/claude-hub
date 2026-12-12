"""Claude Hub: zentrale Übersicht aller eigenen Claude-Skripte (nur Anzeige, nur lesend).

Bei Standort Zuhause kann zusätzlich das Ugreen-NAS (nur lesend) eingebunden werden.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_STANDORT,
    CONF_USERNAME,
    DOMAIN,
    STANDORT_ZUHAUSE,
)
from .ugreen import UgreenClient, UgreenCoordinator

PLATFORMS = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    store = hass.data.setdefault(DOMAIN, {})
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
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return ok
