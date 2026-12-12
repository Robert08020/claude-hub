"""Ugreen-NAS-Sensoren (nur lesen), werden vom Hub nur bei Standort Zuhause angelegt."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NAS_NAME, DOMAIN
from .ugreen import UGREEN_VERSION

GB = 1024 ** 3
USED_KEYS = ("used", "used_size", "used_space", "used_capacity", "usage")
TOTAL_KEYS = ("total", "size", "total_size", "total_space", "capacity")


def _nas_name(entry, coord):
    """Gerätename = Name des NAS (wie früher), sonst gespeicherter Name, sonst "Ugreen NAS"."""
    name = (((coord.data or {}).get("info") or {}).get("common") or {}).get("nas_name")
    return name or entry.data.get(CONF_NAS_NAME) or "Ugreen NAS"


def _device_info(entry, coord, sw_version=None):
    """Eine gemeinsame Geräteinfo für alle NAS-Sensoren und die Geräte-Karte."""
    info = {
        "identifiers": {(DOMAIN, f"{entry.entry_id}_ugreen")},
        "name": _nas_name(entry, coord),
        "manufacturer": "Ugreen",
        "model": f"DXP2800 · Ugreen-Modul v{UGREEN_VERSION}",
        "configuration_url": f"https://{entry.data['host']}:{entry.data['port']}",
    }
    if sw_version:
        info["sw_version"] = sw_version
    return info


def _num(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _hours(v):
    n = _num(v)
    return round(n / 3600, 1) if n is not None else None


def _first(d, keys):
    for k in keys:
        v = _num(d.get(k))
        if v is not None:
            return v
    return None


def _storage(data, nur=None):
    """(belegt, gesamt) in Bytes. Bevorzugt Volumes, sonst Pools. nur = Index eines einzelnen Pools."""
    used = total = 0.0
    pools = data.get("pools", [])
    if nur is not None:
        pools = [pools[nur]]
    for p in pools:
        pairs = [(_first(v, USED_KEYS), _first(v, TOTAL_KEYS)) for v in (p.get("volumes") or [])]
        if not pairs or any(u is None or not t for u, t in pairs):
            pairs = [(_first(p, USED_KEYS), _first(p, TOTAL_KEYS))]
        for u, t in pairs:
            if u is not None and t:
                used += u
                total += t
    return (used, total) if total else (None, None)


def _gb(data, idx):
    v = _storage(data)[idx]
    return round(v / GB, 1) if v is not None else None


def _pct(data):
    u, t = _storage(data)
    return round(u / t * 100, 1) if t else None


def _pool_gb(data, i, idx):
    v = _storage(data, i)[idx]
    return round(v / GB, 1) if v is not None else None


def _pool_pct(data, i):
    u, t = _storage(data, i)
    return round(u / t * 100, 1) if t else None


def async_setup_ugreen(hass, entry, coord, add):
    """NAS-Sensoren und Geräte-Karte anlegen."""
    T = SensorDeviceClass.TEMPERATURE
    add([
        Status(coord, entry),
        Sens(coord, entry, "cpu", "CPU-Auslastung", "%", None, lambda d: _num(d["mon"].get("cpu_usage_rate"))),
        Sens(coord, entry, "ram", "RAM-Auslastung", "%", None, lambda d: _num(d["mon"].get("ram_usage_rate"))),
        Sens(coord, entry, "cpu_t", "CPU-Temperatur", "°C", T, lambda d: _num(d["temp"].get("cpu_temperature"))),
        Sens(coord, entry, "runtime", "Laufzeit", "h", None, lambda d: _hours(d["info"].get("common", {}).get("run_time"))),
        Sens(coord, entry, "st_used", "Speicher belegt", "GB", None, lambda d: _gb(d, 0)),
        Sens(coord, entry, "st_total", "Speicher gesamt", "GB", None, lambda d: _gb(d, 1)),
        Sens(coord, entry, "st_pct", "Speicher belegt Prozent", "%", None, _pct),
        Sens(coord, entry, "intver", "Integration-Version", None, None, lambda d: UGREEN_VERSION),
        Sens(coord, entry, "ver", "UGOS-Version", None, None, lambda d: d["info"].get("common", {}).get("system_version")),
    ])
    known = set()
    known_pools = set()

    def add_disks():
        # Plattensensoren anlegen, sobald das NAS Daten liefert (auch wenn es beim HA-Start aus war)
        if not coord.data:
            return
        new = []
        for i, p in enumerate(coord.data.get("pools", [])):
            if i not in known_pools:
                known_pools.add(i)
                n = p.get("name") or p.get("label") or f"Speicherpool {i+1}"
                new += [
                    Sens(coord, entry, f"pool{i}_pct", f"{n} belegt Prozent", "%", None,
                         lambda d, i=i: _pool_pct(d, i)),
                    Sens(coord, entry, f"pool{i}_used", f"{n} belegt", "GB", None,
                         lambda d, i=i: _pool_gb(d, i, 0)),
                    Sens(coord, entry, f"pool{i}_total", f"{n} gesamt", "GB", None,
                         lambda d, i=i: _pool_gb(d, i, 1)),
                ]
        for i, k in enumerate(coord.data.get("disks", [])):
            if i not in known:
                known.add(i)
                new.append(Sens(coord, entry, f"disk{i}_t", f"{k.get('label', f'Platte {i+1}')} Temperatur", "°C", T,
                                lambda d, i=i: _num(d["disks"][i].get("temperature"))))
        if new:
            add(new)

    def update_device_card():
        """UGOS-Version in die Geräte-Karte schreiben, sobald das NAS sie liefert."""
        ver = ((coord.data or {}).get("info") or {}).get("common", {}).get("system_version")
        dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id, **_device_info(entry, coord, f"UGOS {ver}" if ver else None))

    add_disks()
    update_device_card()
    entry.async_on_unload(coord.async_add_listener(add_disks))
    entry.async_on_unload(coord.async_add_listener(update_device_card))


class Sens(CoordinatorEntity, SensorEntity):
    def __init__(self, coord, entry, key, name, unit, dclass, fn):
        super().__init__(coord)
        self._fn = fn
        self._attr_name = f"Ugreen {name}"
        self._attr_unique_id = f"{entry.entry_id}_ugreen_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = dclass
        if unit:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = _device_info(entry, coord)

    @property
    def native_value(self):
        try:
            return self._fn(self.coordinator.data)
        except (KeyError, IndexError, TypeError, AttributeError):
            return None


class Status(CoordinatorEntity, SensorEntity):
    """Zeigt 'online' oder 'offline' (immer verfügbar, auch wenn das NAS aus ist)."""
    _attr_name = "Ugreen NAS Status"
    _attr_icon = "mdi:nas"

    def __init__(self, coord, entry):
        super().__init__(coord)
        self._attr_unique_id = f"{entry.entry_id}_ugreen_status"
        self._attr_device_info = _device_info(entry, coord)

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return "online" if self.coordinator.last_update_success else "offline"
