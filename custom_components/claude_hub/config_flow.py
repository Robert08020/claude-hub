"""Einrichtung: Standort wählen; bei Zuhause optional das Ugreen-NAS eintragen. Nur eine Instanz."""

import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_HOST,
    CONF_NAS_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_STANDORT,
    CONF_USERNAME,
    DOMAIN,
    STANDORT_ALLE,
    STANDORT_ZUHAUSE,
    STANDORTE,
)
from .ugreen import DEFAULT_PORT, ENDPOINTS, UgreenAuthError, UgreenClient, UgreenError

_LOGGER = logging.getLogger(__name__)


async def _pruefe_nas(hass, daten: dict) -> tuple[dict, str]:
    """NAS-Login testen. Rückgabe: (Fehler, Detail)."""
    client = UgreenClient(
        async_get_clientsession(hass),
        daten[CONF_HOST],
        daten[CONF_PORT],
        daten.get(CONF_USERNAME, ""),
        daten.get(CONF_PASSWORD, ""),
    )
    try:
        await client.login()
        info = await client.get(ENDPOINTS["info"])
    except UgreenAuthError:
        return {"base": "auth"}, ""
    except UgreenError as err:
        _LOGGER.warning("Ugreen NAS Verbindung fehlgeschlagen: %r", err)
        return {"base": "cannot_connect"}, str(err)[:200]
    daten[CONF_NAS_NAME] = str((info.get("common") or {}).get("nas_name") or "")
    return {}, ""


class ClaudeHubOptionsFlow(config_entries.OptionsFlow):
    """Konfigurieren: Ugreen-NAS später eintragen oder ändern (nur Standort Zuhause)."""

    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input=None):
        if self._entry.data.get(CONF_STANDORT) != STANDORT_ZUHAUSE:
            return self.async_abort(reason="kein_nas")
        errors = {}
        detail = ""
        alt = self._entry.data
        if user_input is not None:
            neu = {k: v for k, v in alt.items() if k not in (CONF_HOST, CONF_PORT, CONF_USERNAME, CONF_PASSWORD, CONF_NAS_NAME)}
            if user_input.get(CONF_HOST):
                if not user_input.get(CONF_PASSWORD) and user_input[CONF_HOST] == alt.get(CONF_HOST):
                    user_input[CONF_PASSWORD] = alt.get(CONF_PASSWORD, "")  # leer = altes Passwort behalten
                errors, detail = await _pruefe_nas(self.hass, user_input)
                if not errors:
                    neu.update(user_input)
            if not errors:
                self.hass.config_entries.async_update_entry(self._entry, data=neu)
                return self.async_create_entry(title="", data={})
        schema = vol.Schema(
            {
                vol.Optional(CONF_HOST, description={"suggested_value": alt.get(CONF_HOST, "")}): str,
                vol.Required(CONF_PORT, default=alt.get(CONF_PORT, DEFAULT_PORT)): int,
                vol.Optional(CONF_USERNAME, description={"suggested_value": alt.get(CONF_USERNAME, "")}): str,
                vol.Optional(CONF_PASSWORD, default=""): str,
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders={"error": detail},
        )


class ClaudeHubConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return ClaudeHubOptionsFlow(config_entry)

    def __init__(self) -> None:
        self._standort = STANDORT_ALLE

    def _fertig(self, extra: dict):
        return self.async_create_entry(
            title=f"Claude Hub – {STANDORTE[self._standort]}",
            data={CONF_STANDORT: self._standort, **extra},
        )

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            self._standort = user_input[CONF_STANDORT]
            if self._standort == STANDORT_ZUHAUSE:
                return await self.async_step_nas()
            return self._fertig({})
        schema = vol.Schema(
            {vol.Required(CONF_STANDORT, default=STANDORT_ALLE): vol.In(STANDORTE)}
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_nas(self, user_input=None):
        """Ugreen-NAS (optional): Feld IP-Adresse leer lassen = ohne NAS."""
        errors = {}
        detail = ""
        if user_input is not None:
            if not user_input.get(CONF_HOST):
                return self._fertig({})
            errors, detail = await _pruefe_nas(self.hass, user_input)
            if not errors:
                return self._fertig(user_input)
        schema = vol.Schema(
            {
                vol.Optional(CONF_HOST, default=""): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Optional(CONF_USERNAME, default=""): str,
                vol.Optional(CONF_PASSWORD, default=""): str,
            }
        )
        return self.async_show_form(
            step_id="nas",
            data_schema=schema,
            errors=errors,
            description_placeholders={"error": detail},
        )
