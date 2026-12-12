"""Ugreen-NAS-Anbindung (nur lesen), eingebaut in den Claude Hub (nur Standort Zuhause).

Übernommen aus der früheren eigenen Integration ugreen_nas v0.5.1.
Zugangsdaten stehen nur in Home Assistant (Config-Eintrag), nie im Code.
"""

import asyncio
import base64
import hashlib
import logging
from datetime import timedelta

import aiohttp
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)

UGREEN_VERSION = "0.5.1"
DEFAULT_PORT = 9443
SCAN_SECONDS = 60
ENDPOINTS = {
    "info": "/ugreen/v1/sysinfo/machine/common",
    "mon": "/ugreen/v1/desktop/components/data?id=desktop.component.DeviceMonitoring",
    "temp": "/ugreen/v1/desktop/components/data?id=desktop.component.TemperatureMonitoring",
    "pools": "/ugreen/v1/storage/pool/list",
    "disks": "/ugreen/v2/storage/disk/list",
}


class UgreenError(Exception):
    pass


class UgreenAuthError(UgreenError):
    """Benutzer/Passwort falsch."""


class UgreenClient:
    """Meldet sich selbst am NAS an (RSA-verschlüsseltes Passwort) und liest Daten."""

    def __init__(self, session, host, port, username, password):
        self._s = session
        self._base = f"https://{host}:{port}"
        self._user = username
        self._pw = password
        self._token = None

    async def _post(self, path, body, with_headers=False):
        try:
            async with asyncio.timeout(10):
                r = await self._s.post(self._base + path, json=body, ssl=False)  # selbstsigniert, nur Heimnetz
                data = await r.json(content_type=None)
                return (data, r.headers) if with_headers else data
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            raise UgreenError(str(e)) from e

    def _encrypt(self, pem_b64):
        raw = base64.b64decode(pem_b64).decode()
        variants = [raw.replace("BEGIN RSA PUBLIC KEY", "BEGIN PUBLIC KEY").replace("END RSA PUBLIC KEY", "END PUBLIC KEY"), raw]
        key = None
        for v in variants:
            try:
                key = serialization.load_pem_public_key(v.encode())
                break
            except ValueError:
                continue
        if key is None:
            raise ValueError("Schlüsselformat unbekannt")
        return base64.b64encode(key.encrypt(self._pw.encode(), padding.PKCS1v15())).decode()

    async def login(self):
        _, headers = await self._post("/ugreen/v1/verify/check", {"username": self._user}, True)
        rsa = headers.get("x-rsa-token")
        if not rsa:
            raise UgreenError("Kein RSA-Schlüssel vom NAS erhalten")
        try:
            pw = await asyncio.get_running_loop().run_in_executor(None, self._encrypt, rsa)
        except Exception as e:
            raise UgreenError(f"Verschlüsselung fehlgeschlagen: {e}") from e
        data = await self._post("/ugreen/v1/verify/login", {
            "username": self._user, "password": pw, "keepalive": True, "otp": True, "is_simple": True})
        if data.get("code") != 200:
            raise UgreenAuthError(f"Login fehlgeschlagen (Code {data.get('code')})")
        d = data.get("data") or {}
        if d.get("enable_otp") and not d.get("token"):
            raise UgreenAuthError("Zwei-Faktor-Login wird nicht unterstützt")
        self._token = d.get("token")
        if not self._token:
            raise UgreenError("Kein Token in der Login-Antwort")

    async def get(self, path, _retry=True):
        if not self._token:
            await self.login()
        sep = "&" if "?" in path else "?"
        url = f"{self._base}{path}{sep}token={self._token}"
        key = hashlib.md5(self._token.encode()).hexdigest()
        try:
            async with asyncio.timeout(10):
                r = await self._s.get(url, ssl=False, headers={"X-Ugreen-Security-Key": key})
                data = await r.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            raise UgreenError(str(e)) from e
        if data.get("code") != 200:
            if _retry:  # Token evtl. abgelaufen -> neu anmelden, einmal wiederholen
                self._token = None
                return await self.get(path, _retry=False)
            raise UgreenError(f"API-Code {data.get('code')}: {data.get('msg')}")
        return data.get("data") or {}


class UgreenCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, client):
        super().__init__(hass, _LOGGER, name="claude_hub_ugreen", update_interval=timedelta(seconds=SCAN_SECONDS))
        self.client = client

    async def _async_update_data(self):
        """Jede Abfrage einzeln: ein Fehler stoppt nicht die anderen."""
        data, failed = {}, {}
        for key, ep in ENDPOINTS.items():
            try:
                r = await self.client.get(ep)
                data[key] = r.get("result", []) if key in ("pools", "disks") else r
            except UgreenAuthError as e:
                raise ConfigEntryAuthFailed(str(e)) from e
            except UgreenError as e:
                failed[key] = str(e)
        if failed:
            _LOGGER.warning("Ugreen NAS: Abfragen fehlgeschlagen: %s", failed)
        if not data:  # NAS aus (23:30-8:00) ist normal -> "nicht verfügbar"
            raise UpdateFailed(f"Keine Daten: {failed}")
        for key in ("info", "mon", "temp"):
            data.setdefault(key, {})
        for key in ("pools", "disks"):
            data.setdefault(key, [])
        return data
