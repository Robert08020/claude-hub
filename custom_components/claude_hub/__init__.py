"""Claude Hub: Hülle für eigene Apps (Ugreen, Portal, Skripte …) aus einem eigenen Repo.

Der Hub selbst ist nur die Verwaltung: Panel in der Seitenleiste, Update-Anzeige und die
Karte "Apps", die einzelne Apps aus deinem Repo `claude_hub_apps` installiert und aktualisiert.
Alles Eigene liegt in /config/claude_hub/apps/ und nicht in diesem Repo.
"""

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .apps import APPS_ORDNER, STATIC_URL as APPS_STATIC_URL, AppLader, HubApi
from .apps import ws_registrieren as apps_ws_registrieren
from .const import DOMAIN
from .skripte_update import SkriptManager
from .skripte_update import ws_registrieren as skripte_ws_registrieren

PLATFORMS = ["sensor"]
PANEL_URL = "claude-hub"
STATIC_URL = "/claude_hub_static/claude-hub-panel.js"
STATIC_FLAG = f"{DOMAIN}_static"


async def _panel_registrieren(hass: HomeAssistant) -> None:
    """Seitenleisten-Eintrag "Claude Hub" (nur für Administratoren)."""
    if not hass.data.get(STATIC_FLAG):
        apps_dir = Path(hass.config.path(APPS_ORDNER))
        await hass.async_add_executor_job(lambda: apps_dir.mkdir(parents=True, exist_ok=True))
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend" / "claude-hub-panel.js"), False),
                StaticPathConfig(APPS_STATIC_URL, str(apps_dir), False),
            ]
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
    skripte_ws_registrieren(hass)
    apps_ws_registrieren(hass)

    mgr = SkriptManager(hass)
    mgr.entry_id = entry.entry_id
    await mgr.async_laden()
    store["skripte"] = mgr
    mgr.async_neu_starten()
    if mgr.cfg["repo"]:
        hass.async_create_task(mgr.async_pruefen())

    # Sensor-Plattform zuerst: sie stellt den Apps die Funktion zum Anhängen von Sensoren bereit
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    integration = await async_get_integration(hass, DOMAIN)
    lader = AppLader(hass, HubApi(hass, entry, store.get("add_sensor"), str(integration.version)))
    store["apps"] = lader
    await lader.async_starten()

    entry.async_on_unload(entry.add_update_listener(_neu_laden))
    return True


async def _neu_laden(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    daten = hass.data.get(DOMAIN, {})
    lader = daten.pop("apps", None)
    if lader is not None:
        await lader.async_stoppen()
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        frontend.async_remove_panel(hass, PANEL_URL)
        mgr = daten.pop("skripte", None)
        if mgr is not None:
            mgr.async_stoppen()
        daten.pop("add_sensor", None)
    return ok
