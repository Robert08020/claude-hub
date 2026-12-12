"""Einrichtung: Standort wählen; bei Zuhause optional das Ugreen-NAS eintragen. Nur eine Instanz."""

import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_HOST,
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


class ClaudeHubConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
            client = UgreenClient(
                async_get_clientsession(self.hass),
                user_input[CONF_HOST],
                user_input[CONF_PORT],
                user_input.get(CONF_USERNAME, ""),
                user_input.get(CONF_PASSWORD, ""),
            )
            try:
                await client.login()
                await client.get(ENDPOINTS["info"])
            except UgreenAuthError:
                errors["base"] = "auth"
            except UgreenError as err:
                _LOGGER.warning("Ugreen NAS Verbindung fehlgeschlagen: %r", err)
                errors["base"] = "cannot_connect"
                detail = str(err)[:200]
            else:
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
