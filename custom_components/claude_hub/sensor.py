"""Sensoren: ein Sensor pro Skript (Zustand = Version) plus eine Übersicht."""

import json
import logging
from pathlib import Path

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.loader import async_get_integration

from .const import CONF_STANDORT, DOMAIN, STANDORT_ALLE, STANDORTE
from .ugreen_sensor import async_setup_ugreen

_LOGGER = logging.getLogger(__name__)
SKRIPTE_DATEI = Path(__file__).parent / "skripte.json"
# Private Skriptliste: liegt nur auf dem HAOS (/config), nie im Repo
PRIVATE_DATEI = "claude_hub_skripte.json"


def _lade_datei(pfad: Path) -> list[dict]:
    """Eine Skriptliste lesen (nur lesen, nichts ausführen). Fehlende Datei = leer."""
    if not pfad.exists():
        return []
    try:
        with open(pfad, encoding="utf-8") as f:
            daten = json.load(f)
    except (OSError, ValueError) as err:
        _LOGGER.warning("%s nicht lesbar: %s", pfad.name, err)
        return []
    liste = daten.get("skripte", []) if isinstance(daten, dict) else []
    return [s for s in liste if isinstance(s, dict) and s.get("id")]


def _lade_skripte(privat: Path) -> list[dict]:
    """Öffentliche Liste (im Repo) plus private Liste (nur auf dem HAOS in /config)."""
    return _lade_datei(SKRIPTE_DATEI) + _lade_datei(privat)


def _standort(entry: ConfigEntry) -> str:
    """Standort dieser Instanz (ältere Einträge ohne Angabe = alle)."""
    wert = entry.data.get(CONF_STANDORT, STANDORT_ALLE)
    return wert if wert in STANDORTE else STANDORT_ALLE


def _passt(skript: dict, standort: str) -> bool:
    """Gehört das Skript zu diesem Standort? Fehlendes Feld oder "alle" = überall."""
    if standort == STANDORT_ALLE:
        return True
    ziel = skript.get("standorte", STANDORT_ALLE)
    if ziel == STANDORT_ALLE:
        return True
    if isinstance(ziel, list):
        return STANDORT_ALLE in ziel or standort in ziel
    return False


def _geraet(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=f"Claude Hub – {STANDORTE[_standort(entry)]}",
        manufacturer="Eigenbau",
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    standort = _standort(entry)
    privat = Path(hass.config.path(PRIVATE_DATEI))
    skripte = await hass.async_add_executor_job(_lade_skripte, privat)
    skripte = [s for s in skripte if _passt(s, standort)]
    integration = await async_get_integration(hass, DOMAIN)
    entities: list[SensorEntity] = [HubUebersicht(entry, skripte, str(integration.version))]
    entities += [SkriptSensor(entry, s) for s in skripte]
    async_add_entities(entities)
    coord = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coord is not None:  # Ugreen-NAS ist eingerichtet (nur Standort Zuhause)
        async_setup_ugreen(hass, entry, coord, async_add_entities)


class HubUebersicht(SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Skripte"
    _attr_icon = "mdi:script-text-outline"

    def __init__(self, entry: ConfigEntry, skripte: list[dict], version: str) -> None:
        self._attr_unique_id = f"{DOMAIN}_uebersicht"
        self._attr_device_info = _geraet(entry)
        self._attr_native_value = len(skripte)
        self._attr_extra_state_attributes = {
            "standort": STANDORTE[_standort(entry)],
            "version": version,
            "skripte": [str(s.get("name", s["id"])) for s in skripte],
            "skripte_details": [
                {
                    "id": str(s["id"]),
                    "name": str(s.get("name", s["id"])),
                    "version": str(s.get("version", "")),
                    "zweck": str(s.get("zweck", "")),
                    "standorte": s.get("standorte", "alle"),
                }
                for s in skripte
            ],
        }


class SkriptSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:script-text"

    def __init__(self, entry: ConfigEntry, skript: dict) -> None:
        self._attr_unique_id = f"{DOMAIN}_{skript['id']}"
        self._attr_name = str(skript.get("name", skript["id"]))
        self._attr_device_info = _geraet(entry)
        self._attr_native_value = str(skript.get("version", "unbekannt"))
        self._attr_extra_state_attributes = {
            "zweck": str(skript.get("zweck", "")),
            "ordner": str(skript.get("ordner", "")),
        }
