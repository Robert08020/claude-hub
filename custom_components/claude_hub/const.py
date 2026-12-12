"""Konstanten für Claude Hub."""

DOMAIN = "claude_hub"

CONF_STANDORT = "standort"
STANDORT_ALLE = "alle"
STANDORT_ZUHAUSE = "zuhause"

# Zugang zum Ugreen-NAS (nur Standort Zuhause, optional)
CONF_HOST = "host"
CONF_PORT = "port"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

# Schlüssel -> Anzeigename (Schlüssel stehen auch in skripte.json bei "standorte")
STANDORTE = {
    STANDORT_ZUHAUSE: "Zuhause",
    "garten": "Garten",
    "streumen": "Streumen",
    STANDORT_ALLE: "Alle Standorte",
}
