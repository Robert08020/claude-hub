"""Skript-Updates: lädt einzelne Skripte aus einem eigenen (auch privaten) GitHub-Repo auf das HAOS.

Ohne die Integration zu ändern: Im Skript-Repo liegt eine `manifest.json` mit der Liste der Skripte.
Der Hub vergleicht Versionen und schreibt auf Klick nur die gewählte Datei in einen festgelegten Ordner.
Repo-Name, Branch und Token stehen nur auf dem HAOS (`.storage/claude_hub_skripte`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "claude_hub_skripte"
WS_FLAG = "claude_hub_skripte_ws"
PRUEFEN_ALLE = timedelta(hours=6)
MAX_BYTES = 512 * 1024

# Erlaubte Zielordner (relativ zu /config). Nichts anderes darf beschrieben werden.
ZIELE = {
    "pyscript": "pyscript",
    "python_scripts": "python_scripts",
    "skripte": "claude_hub/skripte",
}
ENDUNGEN = {".py", ".yaml", ".yml", ".json"}
# Module (Apps mit mehreren Dateien, z. B. Ugreen, Portal): landen in /config/claude_hub/apps/<id>/
APPS_ORDNER = "claude_hub/apps"
MODUL_ENDUNGEN = {".py", ".js", ".json"}
NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")
ID_RE = re.compile(r"^[a-z0-9_]{1,40}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9_./-]{1,60}$")
PFAD_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./-]*$")


class SkriptManager:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store = Store(hass, 1, STORE_KEY)
        self.cfg = {"repo": "", "branch": "main", "token": ""}
        self.installiert: dict[str, dict] = {}
        self.liste: list[dict] = []
        self.fehler = ""
        self.geprueft: str | None = None
        self._unsub = None
        self._busy = False
        self.entry_id = ""  # für das Neuladen des Hubs nach einem Modul-Update

    # ---- Speicher ---------------------------------------------------------
    async def async_laden(self) -> None:
        d = await self._store.async_load()
        if isinstance(d, dict):
            self.cfg.update({k: v for k, v in (d.get("cfg") or {}).items() if k in self.cfg})
            self.installiert = d.get("installiert") or {}

    async def _speichern(self) -> None:
        await self._store.async_save({"cfg": self.cfg, "installiert": self.installiert})

    async def async_einstellen(self, repo: str, branch: str, token: str) -> None:
        repo, branch = repo.strip(), (branch.strip() or "main")
        # Auch die ganze GitHub-Adresse akzeptieren (https://github.com/name/repo[.git])
        repo = re.sub(r"^https?://(www\.)?github\.com/", "", repo, flags=re.I).strip("/")
        repo = repo[:-4] if repo.lower().endswith(".git") else repo
        if repo and not REPO_RE.match(repo):
            raise ValueError("Repo bitte als Name/Repo eintragen.")
        if not BRANCH_RE.match(branch) or ".." in branch:
            raise ValueError("Branch-Name ungültig.")
        self.cfg["repo"], self.cfg["branch"] = repo, branch
        if token.strip():  # leer = alten Token behalten
            self.cfg["token"] = token.strip()
        await self._speichern()
        self.async_neu_starten()
        if repo:
            await self.async_pruefen()
        else:
            self.liste, self.fehler = [], ""

    # ---- Start / Stopp ----------------------------------------------------
    @callback
    def async_stoppen(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def async_neu_starten(self) -> None:
        self.async_stoppen()
        if self.cfg["repo"]:
            self._unsub = async_track_time_interval(self.hass, self._zeit, PRUEFEN_ALLE)

    async def _zeit(self, _now) -> None:
        await self.async_pruefen()

    # ---- GitHub -----------------------------------------------------------
    async def _holen(self, pfad: str) -> bytes:
        c = self.cfg
        url = f"https://api.github.com/repos/{c['repo']}/contents/{quote(pfad)}?ref={quote(c['branch'])}"
        kopf = {
            "Accept": "application/vnd.github.raw+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "claude-hub",
        }
        if c["token"]:
            kopf["Authorization"] = f"Bearer {c['token']}"
        try:
            async with async_get_clientsession(self.hass).get(
                url, headers=kopf, timeout=ClientTimeout(total=20)
            ) as r:
                if r.status in (401, 403):
                    raise ValueError("GitHub: Token ungültig oder ohne Zugriff.")
                if r.status == 404:
                    raise ValueError(await self._erklaere_404(pfad, kopf))
                if r.status != 200:
                    raise ValueError(f"GitHub antwortet mit Status {r.status}.")
                daten = await r.content.read(MAX_BYTES + 1)
        except (ClientError, TimeoutError) as err:
            raise ValueError("GitHub nicht erreichbar.") from err
        if len(daten) > MAX_BYTES:
            raise ValueError(f"'{pfad}' ist zu groß.")
        return daten

    async def _erklaere_404(self, pfad: str, kopf: dict) -> str:
        """Bei 404 genauer sagen, woran es liegt: Repo nicht sichtbar, Branch falsch oder Datei fehlt."""
        c = self.cfg
        sitzung = async_get_clientsession(self.hass)
        zeitlimit = ClientTimeout(total=15)
        mit = "mit Token" if c["token"] else "ohne Token"
        try:
            async with sitzung.get(f"https://api.github.com/repos/{c['repo']}", headers=kopf, timeout=zeitlimit) as r:
                if r.status != 200:
                    return (
                        f"GitHub findet das Repo '{c['repo']}' nicht ({mit}). Bei einem privaten Repo fehlt dem Token der "
                        "Zugriff: Repository access muss dieses Repo enthalten, Contents auf Read-only, Resource owner = dein Konto."
                    )
            async with sitzung.get(
                f"https://api.github.com/repos/{c['repo']}/branches/{quote(c['branch'])}", headers=kopf, timeout=zeitlimit
            ) as r:
                if r.status != 200:
                    return f"Repo gefunden, aber den Branch '{c['branch']}' gibt es nicht."
        except (ClientError, TimeoutError):
            pass
        return f"Repo und Branch gefunden, aber '{pfad}' liegt nicht im Hauptordner des Repos."

    # ---- Prüfen -----------------------------------------------------------
    async def async_pruefen(self) -> None:
        if not self.cfg["repo"]:
            return
        try:
            roh = json.loads((await self._holen("manifest.json")).decode("utf-8"))
            self.liste = self._bereinigen(roh.get("skripte", []) if isinstance(roh, dict) else [])
            self.fehler = ""
        except (ValueError, UnicodeDecodeError) as err:
            self.fehler = str(err) or "manifest.json ungültig"
        self.geprueft = dt_util.now().isoformat(timespec="seconds")

    @staticmethod
    def _bereinigen(roh: list) -> list[dict]:
        sauber = []
        for e in roh if isinstance(roh, list) else []:
            if not isinstance(e, dict):
                continue
            if e.get("typ") == "modul":
                m = SkriptManager._modul(e)
                if m:
                    sauber.append(m)
                continue
            datei = str(e.get("datei", ""))
            name = Path(datei).name
            if (
                not ID_RE.match(str(e.get("id", "")))
                or e.get("ziel") not in ZIELE
                or not PFAD_RE.match(datei)
                or ".." in datei
                or not NAME_RE.match(name)
                or Path(name).suffix.lower() not in ENDUNGEN
            ):
                continue
            sauber.append(
                {
                    "id": str(e["id"]),
                    "name": str(e.get("name", e["id"]))[:80],
                    "version": str(e.get("version", ""))[:20],
                    "zweck": str(e.get("zweck", ""))[:200],
                    "datei": datei,
                    "ziel": e["ziel"],
                    "sha256": str(e.get("sha256", "")).lower()[:64],
                }
            )
        return sauber

    @staticmethod
    def _modul(e: dict) -> dict | None:
        """Eintrag für eine App mit mehreren Dateien prüfen (sonst None)."""
        ordner = str(e.get("ordner", "")).strip("/")
        dateien = e.get("dateien")
        if (
            not ID_RE.match(str(e.get("id", "")))
            or not PFAD_RE.match(ordner)
            or ".." in ordner
            or not isinstance(dateien, list)
            or "__init__.py" not in dateien
            or len(dateien) > 30
            or any(
                not isinstance(n, str) or not NAME_RE.match(n) or Path(n).suffix.lower() not in MODUL_ENDUNGEN
                for n in dateien
            )
        ):
            return None
        return {
            "typ": "modul",
            "id": str(e["id"]),
            "name": str(e.get("name", e["id"]))[:80],
            "version": str(e.get("version", ""))[:20],
            "zweck": str(e.get("zweck", ""))[:200],
            "ordner": ordner,
            "dateien": list(dateien),
            "ziel": "modul",
            "sha256": "",
        }

    def _ziel_pfad(self, e: dict) -> Path:
        if e.get("typ") == "modul":
            return Path(self.hass.config.path(APPS_ORDNER)) / e["id"]
        return Path(self.hass.config.path(ZIELE[e["ziel"]])) / Path(e["datei"]).name

    # ---- Installieren / Zurückrollen -------------------------------------
    async def async_installieren(self, sid: str) -> None:
        e = next((x for x in self.liste if x["id"] == sid), None)
        if e is None:
            raise ValueError("Skript nicht in der Liste. Erst prüfen.")
        ziel = self._ziel_pfad(e)
        if e.get("typ") == "modul":
            dateien = {n: await self._holen(f"{e['ordner']}/{n}") for n in e["dateien"]}
            await self.hass.async_add_executor_job(_modul_schreiben, ziel, dateien)
        else:
            daten = await self._holen(e["datei"])
            if e["sha256"] and hashlib.sha256(daten).hexdigest() != e["sha256"]:
                raise ValueError("Prüfsumme stimmt nicht. Nichts installiert.")
            await self.hass.async_add_executor_job(_schreiben, ziel, daten)
        alt = self.installiert.get(sid, {})
        self.installiert[sid] = {
            "version": e["version"],
            "vorher": alt.get("version"),
            "zeit": dt_util.now().isoformat(timespec="seconds"),
        }
        await self._speichern()
        await self._pyscript_neu_laden(e)

    async def async_zurueck(self, sid: str) -> None:
        e = next((x for x in self.liste if x["id"] == sid), None)
        if e is None or sid not in self.installiert:
            raise ValueError("Nichts zum Zurückrollen.")
        ziel = self._ziel_pfad(e)
        zurueck = _modul_zurueck if e.get("typ") == "modul" else _zuruecknehmen
        if not await self.hass.async_add_executor_job(zurueck, ziel):
            raise ValueError("Keine Sicherung vorhanden.")
        self.installiert[sid] = {"version": self.installiert[sid].get("vorher"), "vorher": None,
                                 "zeit": dt_util.now().isoformat(timespec="seconds")}
        await self._speichern()
        await self._pyscript_neu_laden(e)

    async def _pyscript_neu_laden(self, e: dict) -> None:
        if e.get("typ") == "modul":
            # App-Code hat sich geändert: Hub neu laden (kein HA-Neustart nötig)
            if self.entry_id:
                self.hass.async_create_task(self.hass.config_entries.async_reload(self.entry_id))
            return
        if e["ziel"] == "pyscript" and self.hass.services.has_service("pyscript", "reload"):
            await self.hass.services.async_call("pyscript", "reload", {}, blocking=False)

    # ---- Ausgabe fürs Panel (nie den Token) --------------------------------
    def oeffentlich(self) -> dict:
        eintraege = []
        for e in self.liste:
            inst = self.installiert.get(e["id"])
            iv = inst.get("version") if inst else None
            status = "neu" if inst is None else ("aktuell" if iv == e["version"] else "update")
            eintraege.append(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "zweck": e["zweck"],
                    "verfuegbar": e["version"],
                    "installiert": iv,
                    "status": status,
                    "ziel": f"{APPS_ORDNER}/{e['id']}" if e.get("typ") == "modul" else ZIELE[e["ziel"]],
                    "typ": e.get("typ", "datei"),
                    "zurueck": bool(inst and inst.get("vorher")),
                }
            )
        return {
            "repo": self.cfg["repo"],
            "branch": self.cfg["branch"],
            "token_gesetzt": bool(self.cfg["token"]),
            "skripte": eintraege,
            "fehler": self.fehler,
            "geprueft": self.geprueft,
        }


def _schreiben(ziel: Path, daten: bytes) -> None:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    if ziel.exists():
        os.replace(ziel, ziel.with_name(ziel.name + ".bak"))
    tmp = ziel.with_name(ziel.name + ".neu")
    tmp.write_bytes(daten)
    os.replace(tmp, ziel)


def _modul_schreiben(ziel: Path, dateien: dict[str, bytes]) -> None:
    """Alle Dateien erst in einen neuen Ordner schreiben, dann tauschen (alter Ordner wird zur Sicherung)."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    neu = ziel.with_name(ziel.name + ".neu")
    bak = ziel.with_name(ziel.name + ".bak")
    shutil.rmtree(neu, ignore_errors=True)
    neu.mkdir()
    for name, daten in dateien.items():
        (neu / name).write_bytes(daten)
    if ziel.exists():
        shutil.rmtree(bak, ignore_errors=True)
        os.replace(ziel, bak)
    os.replace(neu, ziel)


def _modul_zurueck(ziel: Path) -> bool:
    bak = ziel.with_name(ziel.name + ".bak")
    if not bak.exists():
        return False
    shutil.rmtree(ziel, ignore_errors=True)
    os.replace(bak, ziel)
    return True


def _zuruecknehmen(ziel: Path) -> bool:
    bak = ziel.with_name(ziel.name + ".bak")
    if not bak.exists():
        return False
    os.replace(bak, ziel)
    return True


# ---- Websocket für das Panel ---------------------------------------------
def _mgr(hass: HomeAssistant) -> SkriptManager | None:
    from .const import DOMAIN

    return hass.data.get(DOMAIN, {}).get("skripte")


async def _antwort(hass, connection, msg, aktion=None):
    m = _mgr(hass)
    if m is None:
        connection.send_error(msg["id"], "nicht_bereit", "Skript-Funktion nicht geladen")
        return
    try:
        if aktion:
            await aktion(m)
    except ValueError as err:
        connection.send_error(msg["id"], "fehler", str(err))
        return
    connection.send_result(msg["id"], m.oeffentlich())


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/skripte_get"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_get(hass, connection, msg):
    await _antwort(hass, connection, msg)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "claude_hub/skripte_set",
        vol.Required("repo"): str,
        vol.Required("branch"): str,
        vol.Optional("token", default=""): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set(hass, connection, msg):
    await _antwort(hass, connection, msg, lambda m: m.async_einstellen(msg["repo"], msg["branch"], msg["token"]))


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/skripte_pruefen"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_pruefen(hass, connection, msg):
    await _antwort(hass, connection, msg, lambda m: m.async_pruefen())


# Achtung: "id" ist in HA-Websocket-Nachrichten die laufende Nummer, deshalb heißt das Feld "app"
@websocket_api.websocket_command({vol.Required("type"): "claude_hub/skripte_install", vol.Required("app"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_install(hass, connection, msg):
    await _antwort(hass, connection, msg, lambda m: m.async_installieren(msg["app"]))


@websocket_api.websocket_command({vol.Required("type"): "claude_hub/skripte_zurueck", vol.Required("app"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_zurueck(hass, connection, msg):
    await _antwort(hass, connection, msg, lambda m: m.async_zurueck(msg["app"]))


def ws_registrieren(hass: HomeAssistant) -> None:
    if hass.data.get(WS_FLAG):
        return
    for cmd in (_ws_get, _ws_set, _ws_pruefen, _ws_install, _ws_zurueck):
        websocket_api.async_register_command(hass, cmd)
    hass.data[WS_FLAG] = True
