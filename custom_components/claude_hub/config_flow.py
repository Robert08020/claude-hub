"""Einrichtung: Standort wählen (Zuhause, Garten, Streumen oder Alle), nur eine Instanz."""

import voluptuous as vol
from homeassistant import config_entries

from .const import CONF_STANDORT, DOMAIN, STANDORT_ALLE, STANDORTE


class ClaudeHubConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            standort = user_input[CONF_STANDORT]
            return self.async_create_entry(
                title=f"Claude Hub – {STANDORTE[standort]}",
                data={CONF_STANDORT: standort},
            )
        schema = vol.Schema(
            {vol.Required(CONF_STANDORT, default=STANDORT_ALLE): vol.In(STANDORTE)}
        )
        return self.async_show_form(step_id="user", data_schema=schema)
