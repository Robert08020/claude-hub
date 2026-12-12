/* Claude Hub – Seitenleisten-Panel (nur Anzeige; Update über den HACS-Update-Eintrag) */
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class ClaudeHubPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._ids = null;
    this._loading = false;
    this._msg = "";
    this._sig = "";
    this.shadowRoot.addEventListener("click", (e) => {
      const b = e.target.closest("[data-act]");
      if (b) this._aktion(b.dataset.act, b.dataset.id);
    });
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._ids && !this._loading) this._ladeIds();
    this._render();
  }
  set narrow(v) { this._narrow = v; this._sig = ""; this._render(); }
  set panel(_v) {}
  set route(_v) {}

  async _ladeIds() {
    this._loading = true;
    try {
      const liste = await this._hass.callWS({ type: "config/entity_registry/list" });
      this._ids = liste.filter((e) => e.platform === "claude_hub");
    } catch (_e) {
      this._ids = [];
    }
    this._loading = false;
    this._render();
  }

  _state(id) {
    const s = id ? this._hass.states[id] : null;
    return !s || ["unavailable", "unknown"].includes(s.state) ? null : s;
  }
  _fmt(id, unit) {
    const s = this._state(id);
    return s ? `${esc(s.state)}${unit ? " " + unit : ""}` : "–";
  }

  _model() {
    const ids = this._ids || [];
    const ov = ids.find((e) => e.unique_id === "claude_hub_uebersicht");
    const ovs = ov ? this._hass.states[ov.entity_id] : null;
    const a = (ovs && ovs.attributes) || {};
    const nasMap = {};
    for (const e of ids) {
      const i = e.unique_id.indexOf("_ugreen_");
      if (i >= 0) nasMap[e.unique_id.slice(i + 8)] = e.entity_id;
    }
    let nas = null;
    if (Object.keys(nasMap).length) {
      nas = {
        status: this._state(nasMap.status)?.state || "unbekannt",
        cpu: this._fmt(nasMap.cpu, "%"),
        ram: this._fmt(nasMap.ram, "%"),
        cpuT: this._fmt(nasMap.cpu_t, "°C"),
        runtime: this._fmt(nasMap.runtime, "h"),
        stPct: this._fmt(nasMap.st_pct, "%"),
        stUsed: this._fmt(nasMap.st_used, "GB"),
        stTotal: this._fmt(nasMap.st_total, "GB"),
        ugos: this._fmt(nasMap.ver),
        modul: this._fmt(nasMap.intver),
        pools: Object.keys(nasMap)
          .filter((k) => /^pool\d+_pct$/.test(k))
          .sort()
          .map((k) => {
            const n = k.replace("_pct", "");
            return {
              name: (this._hass.states[nasMap[k]]?.attributes?.friendly_name || k)
                .replace(/^.*?Ugreen\s+/i, "")
                .replace(/\s+belegt Prozent$/i, ""),
              pct: this._fmt(nasMap[k], "%"),
              von: `${this._fmt(nasMap[n + "_used"], "GB")} von ${this._fmt(nasMap[n + "_total"], "GB")}`,
              w: Math.max(0, Math.min(100, parseFloat(this._state(nasMap[k])?.state) || 0)),
            };
          }),
        platten: Object.keys(nasMap)
          .filter((k) => /^disk\d+_t$/.test(k))
          .sort()
          .map((k) => ({
            name: (this._hass.states[nasMap[k]]?.attributes?.friendly_name || k).replace(/^.*?Ugreen\s+/i, ""),
            wert: this._fmt(nasMap[k], "°C"),
          })),
      };
    }
    const upd = Object.values(this._hass.states).find(
      (s) =>
        s.entity_id.startsWith("update.") &&
        (String(s.attributes.release_url || "").includes("claude-hub") || s.attributes.title === "Claude Hub")
    );
    return {
      version: a.version || "?",
      standort: a.standort || "?",
      skripte: Array.isArray(a.skripte_details) ? a.skripte_details : [],
      nas,
      update: upd
        ? {
            id: upd.entity_id,
            state: upd.state,
            installed: upd.attributes.installed_version,
            latest: upd.attributes.latest_version,
            url: upd.attributes.release_url,
            busy: !!upd.attributes.in_progress,
          }
        : null,
      msg: this._msg,
    };
  }

  _aktion(akt, id) {
    if (akt === "update" && id) {
      this._hass.callService("update", "install", { entity_id: id });
      this._msg = "Update gestartet. Danach Home Assistant neu starten.";
    } else if (akt === "restart") {
      if (confirm("Home Assistant jetzt neu starten?")) this._hass.callService("homeassistant", "restart");
      return;
    } else if (akt === "settings") {
      history.pushState(null, "", "/config/integrations/integration/claude_hub");
      window.dispatchEvent(new CustomEvent("location-changed"));
      return;
    }
    this._sig = "";
    this._render();
  }

  _render() {
    if (!this._hass) return;
    const m = this._model();
    const sig = JSON.stringify(m) + this._narrow;
    if (sig === this._sig) return;
    this._sig = sig;

    const upd = m.update;
    const verfuegbar = upd && upd.state === "on";
    const updHtml = !upd
      ? `<div class="sub">Update-Prüfung über HACS nicht gefunden. Ist der Hub über HACS installiert?</div>`
      : verfuegbar
      ? `<div><b>Update verfügbar:</b> ${esc(upd.installed)} → <b>${esc(upd.latest)}</b></div>
         <div class="btns">
           <button class="pri" data-act="update" data-id="${esc(upd.id)}" ${upd.busy ? "disabled" : ""}>${upd.busy ? "Wird installiert …" : "Update installieren"}</button>
           ${upd.url ? `<a class="btn" href="${esc(upd.url)}" target="_blank" rel="noopener">Release-Notes</a>` : ""}
         </div>`
      : `<div>Aktuell (Version ${esc(upd.installed)}).</div>`;

    const nasHtml = m.nas
      ? `<div class="card">
          <div class="ct"><span>Ugreen NAS</span><span class="pill ${m.nas.status === "online" ? "ok" : "bad"}">${esc(m.nas.status)}</span></div>
          <div class="sub">Eingebaut im Hub · nur Standort Zuhause · nur lesend</div>
          <div class="grid2">
            <div>CPU</div><div>${m.nas.cpu}</div>
            <div>RAM</div><div>${m.nas.ram}</div>
            <div>CPU-Temperatur</div><div>${m.nas.cpuT}</div>
            <div>Speicher belegt</div><div>${m.nas.stPct} (${m.nas.stUsed} von ${m.nas.stTotal})</div>
            <div>Laufzeit</div><div>${m.nas.runtime}</div>
            <div>UGOS-Version</div><div>${m.nas.ugos}</div>
            <div>Ugreen-Modul</div><div>${m.nas.modul}</div>
            ${m.nas.platten.length ? `<div>Platten</div><div>${m.nas.platten.map((p, i) => `${i + 1} – ${p.wert}`).join(" / ")}</div>` : ""}
          </div>
          ${m.nas.pools
            .map(
              (p) => `<div class="sub">${esc(p.name)}: ${p.pct} (${p.von})</div>
                <div class="bar"><i style="width:${p.w}%"></i></div>`
            )
            .join("")}
          <div class="btns"><button data-act="settings">NAS einstellen</button></div>
        </div>`
      : "";

    const skriptHtml = m.skripte
      .map(
        (s) => `<div class="card">
          <div class="ct"><span>${esc(s.name || s.id)}</span><span class="pill">${esc(s.version || "?")}</span></div>
          <div class="sub">${esc(s.zweck || "")}</div>
          <div class="sub">Standorte: ${esc(Array.isArray(s.standorte) ? s.standorte.join(", ") : s.standorte || "alle")}</div>
        </div>`
      )
      .join("");

    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; padding:16px; box-sizing:border-box; color:var(--primary-text-color); background:var(--primary-background-color); min-height:100%; font-family:var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
        h1 { margin:0 0 4px; font-size:26px; font-weight:500; }
        .sub { color:var(--secondary-text-color); font-size:13px; margin:4px 0; }
        .wrap { max-width:1100px; margin:0 auto; }
        .cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(${this._narrow ? "260px" : "340px"},1fr)); gap:16px; margin-top:16px; align-items:start; }
        .card { background:var(--card-background-color); border-radius:12px; padding:16px; box-shadow:var(--ha-card-box-shadow, 0 1px 3px rgba(0,0,0,.3)); }
        .ct { display:flex; justify-content:space-between; align-items:center; font-size:18px; font-weight:500; gap:8px; }
        .pill { font-size:12px; padding:2px 10px; border-radius:12px; background:var(--divider-color); color:var(--primary-text-color); }
        .pill.ok { background:#2e7d32; color:#fff; } .pill.bad { background:#c62828; color:#fff; }
        .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:6px 12px; margin:10px 0; font-size:14px; }
        .grid2 > div:nth-child(odd) { color:var(--secondary-text-color); }
        .btns { display:flex; gap:8px; margin-top:12px; flex-wrap:wrap; }
        input[type=text], input[type=password], textarea { width:100%; box-sizing:border-box; margin:4px 0 10px; padding:8px; border-radius:8px; border:1px solid var(--divider-color); background:var(--secondary-background-color); color:var(--primary-text-color); font:inherit; font-size:14px; }
        label { font-size:13px; color:var(--secondary-text-color); }
        .bar { height:8px; border-radius:4px; background:var(--divider-color); overflow:hidden; margin:2px 0 10px; }
        .bar i { display:block; height:100%; background:var(--primary-color); }
        .row { display:flex; gap:8px; }
        .row input { flex:1; }
        button, .btn { cursor:pointer; border:1px solid var(--divider-color); background:transparent; color:var(--primary-text-color); padding:8px 14px; border-radius:8px; font-size:14px; text-decoration:none; }
        button.pri { background:var(--primary-color); color:var(--text-primary-color,#fff); border-color:var(--primary-color); }
        button:disabled { opacity:.5; cursor:default; }
        .msg { margin-top:8px; padding:8px 12px; border-radius:8px; background:var(--divider-color); font-size:14px; }
      </style>
      <div class="wrap">
        <h1>Claude Hub – ${esc(m.standort)}</h1>
        <div class="sub">Version ${esc(m.version)} · nur Anzeige, startet keine Skripte</div>
        <div class="cards">
          <div class="card">
            <div class="ct"><span>Hub-Update</span></div>
            ${updHtml}
            ${m.msg ? `<div class="msg">${esc(m.msg)} <button data-act="restart">Jetzt neu starten</button></div>` : ""}
            <div class="btns"><button data-act="settings">Einstellungen</button></div>
          </div>
          <div id="appslot"></div>
          <div id="portalslot"></div>
          ${nasHtml}
          ${skriptHtml}
        </div>
        ${!m.nas && !m.skripte.length ? `<div class="sub" style="margin-top:16px">Noch keine Skripte. Eigene Skripte stehen in /config/claude_hub_skripte.json, das NAS trägst du unter „Einstellungen“ ein (nur Standort Zuhause).</div>` : ""}
      </div>`;
    this.shadowRoot.getElementById("appslot").appendChild(this._appsEl());
    this.shadowRoot.getElementById("portalslot").appendChild(this._portalEl());
  }

  // ---- Apps (Skripte aus dem eigenen Repo claude_hub_apps einzeln aktualisieren) ----
  _appsEl() {
    if (this._aEl) return this._aEl;
    const el = document.createElement("div");
    el.className = "card";
    el.innerHTML = `
      <div class="ct"><span>Apps</span><span class="pill" id="a-pill">…</span></div>
      <div class="sub">Eigene Skripte einzeln aus deinem Repo aktualisieren, ohne den Hub zu ändern.</div>
      <label>Repo (Name/Repo, z. B. dein-name/claude_hub_apps)</label>
      <input type="text" id="a-repo" placeholder="name/claude_hub_apps" autocomplete="off">
      <label>Branch</label>
      <input type="text" id="a-branch" placeholder="main" autocomplete="off">
      <label>GitHub-Token (nur bei privatem Repo)</label>
      <input type="password" id="a-token" autocomplete="new-password">
      <div class="btns">
        <button class="pri" id="a-save">Speichern</button>
        <button id="a-check">Jetzt prüfen</button>
      </div>
      <div class="msg" id="a-msg" style="display:none"></div>
      <div id="a-list"></div>`;
    const q = (id) => el.querySelector(id);
    q("#a-save").addEventListener("click", () => this._appsRuf("claude_hub/skripte_set", {
      repo: q("#a-repo").value, branch: q("#a-branch").value, token: q("#a-token").value,
    }));
    q("#a-check").addEventListener("click", () => this._appsRuf("claude_hub/skripte_pruefen", {}));
    q("#a-list").addEventListener("click", (e) => {
      const b = e.target.closest("[data-app]");
      if (b) this._appsRuf(b.dataset.app === "zurueck" ? "claude_hub/skripte_zurueck" : "claude_hub/skripte_install", { id: b.dataset.id });
    });
    this._aEl = el;
    this._appsRuf("claude_hub/skripte_get", {});
    return el;
  }

  async _appsRuf(typ, extra) {
    const q = (id) => this._aEl.querySelector(id);
    const msg = (t, bad) => {
      const m = q("#a-msg");
      m.style.display = t ? "block" : "none";
      m.textContent = t || "";
      m.style.background = bad ? "#c62828" : "";
      m.style.color = bad ? "#fff" : "";
    };
    try {
      const d = await this._hass.callWS({ type: typ, ...extra });
      if (document.activeElement !== q("#a-repo")) q("#a-repo").value = d.repo || "";
      q("#a-branch").value = d.branch || "main";
      q("#a-token").value = "";
      q("#a-token").placeholder = d.token_gesetzt ? "gespeichert – leer lassen zum Behalten" : "";
      const pill = q("#a-pill");
      const offen = d.skripte.filter((s) => s.status !== "aktuell").length;
      pill.className = "pill " + (d.fehler ? "bad" : offen ? "" : d.repo ? "ok" : "");
      pill.textContent = !d.repo ? "nicht eingerichtet" : d.fehler ? "Fehler" : offen ? offen + " verfügbar" : "aktuell";
      msg(d.fehler || (d.geprueft ? "Geprüft: " + new Date(d.geprueft).toLocaleString("de-DE") : ""), !!d.fehler);
      q("#a-list").innerHTML = d.skripte
        .map(
          (s) => `<div style="border-top:1px solid var(--divider-color);margin-top:12px;padding-top:10px">
            <div class="ct"><span>${esc(s.name)}</span><span class="pill ${s.status === "aktuell" ? "ok" : ""}">${esc(s.installiert || "nicht installiert")}${s.status === "update" ? " → " + esc(s.verfuegbar) : s.status === "neu" ? " (" + esc(s.verfuegbar) + ")" : ""}</span></div>
            <div class="sub">${esc(s.zweck)}</div>
            <div class="sub">Ziel: /config/${esc(s.ziel)}/</div>
            <div class="btns">
              ${s.status !== "aktuell" ? `<button class="pri" data-app="install" data-id="${esc(s.id)}">${s.status === "neu" ? "Installieren" : "Aktualisieren"}</button>` : ""}
              ${s.zurueck ? `<button data-app="zurueck" data-id="${esc(s.id)}">Zurückrollen</button>` : ""}
            </div></div>`
        )
        .join("");
    } catch (e) {
      msg(e.message || "Fehlgeschlagen", true);
    }
  }

  // ---- Portal-Formular: eigenes, dauerhaftes Element (wird bei Neuzeichnen nicht geleert) ----
  _portalEl() {
    if (this._pEl) return this._pEl;
    const el = document.createElement("div");
    el.className = "card";
    el.innerHTML = `
      <div class="ct"><span>Portal</span><span class="pill" id="p-pill">…</span></div>
      <div class="sub">Sendet die gewählten Sensoren an dein Portal und führt dessen Befehle nur für diese Sensoren aus. Alles bleibt auf diesem Home Assistant gespeichert.</div>
      <label>Portal-Adresse (https://…)</label>
      <input type="text" id="p-url" placeholder="https://portal.example.de" autocomplete="off">
      <label>API-Key</label>
      <input type="password" id="p-key" placeholder="" autocomplete="new-password">
      <label>Sensoren (eine Entity-ID pro Zeile)</label>
      <textarea id="p-ents" rows="6" spellcheck="false"></textarea>
      <div class="row">
        <input type="text" id="p-add" list="p-list" placeholder="Sensor suchen und hinzufügen" autocomplete="off">
        <button id="p-addbtn">Hinzufügen</button>
      </div>
      <datalist id="p-list"></datalist>
      <label><input type="checkbox" id="p-aktiv"> Senden aktiv</label>
      <div class="btns">
        <button class="pri" id="p-save">Speichern</button>
        <button id="p-send">Jetzt senden</button>
      </div>
      <div class="msg" id="p-msg" style="display:none"></div>`;
    const q = (id) => el.querySelector(id);
    q("#p-addbtn").addEventListener("click", () => {
      const v = q("#p-add").value.trim();
      const t = q("#p-ents");
      if (v && !t.value.split(/\s+/).includes(v)) t.value = (t.value.trim() + "\n" + v).trim();
      q("#p-add").value = "";
    });
    q("#p-save").addEventListener("click", () => this._portalSpeichern());
    q("#p-send").addEventListener("click", () => this._portalSenden());
    this._pEl = el;
    this._portalLaden();
    return el;
  }

  _portalMsg(text, bad) {
    const m = this._pEl.querySelector("#p-msg");
    m.style.display = text ? "block" : "none";
    m.textContent = text || "";
    m.style.background = bad ? "#c62828" : "";
    m.style.color = bad ? "#fff" : "";
  }

  _portalZeigen(d) {
    const q = (id) => this._pEl.querySelector(id);
    if (!d) return;
    q("#p-url").value = d.url || "";
    q("#p-key").value = "";
    q("#p-key").placeholder = d.key_gesetzt ? "gespeichert – leer lassen zum Behalten" : "API-Key eintragen";
    q("#p-ents").value = (d.entities || []).join("\n");
    q("#p-aktiv").checked = !!d.aktiv;
    const pill = q("#p-pill");
    pill.className = "pill " + (!d.aktiv ? "" : d.fehler ? "bad" : d.letzte_ok ? "ok" : "");
    pill.textContent = !d.aktiv ? "aus" : d.fehler ? "Fehler" : d.letzte_ok ? "ok" : "wartet";
    const teile = [];
    if (d.letzte_ok) teile.push("Letzte Übertragung: " + new Date(d.letzte_ok).toLocaleString("de-DE"));
    if (d.fehler) teile.push("Fehler: " + d.fehler);
    if (d.befehle) teile.push(d.befehle + " Befehl(e) ausgeführt");
    this._portalMsg(teile.join(" · "), !!d.fehler);
  }

  async _portalLaden() {
    try {
      const ids = Object.keys(this._hass.states);
      const dl = this._pEl.querySelector("#p-list");
      dl.innerHTML = ids.sort().map((i) => `<option value="${esc(i)}"></option>`).join("");
      this._portalZeigen(await this._hass.callWS({ type: "claude_hub/portal_get" }));
    } catch (_e) {
      this._portalMsg("Portal-Funktion nicht erreichbar. Nach dem Update Home Assistant neu starten.", true);
    }
  }

  async _portalSpeichern() {
    const q = (id) => this._pEl.querySelector(id);
    try {
      const d = await this._hass.callWS({
        type: "claude_hub/portal_set",
        url: q("#p-url").value,
        api_key: q("#p-key").value,
        entities: q("#p-ents").value.split(/\s+/).filter(Boolean),
        aktiv: q("#p-aktiv").checked,
      });
      this._portalZeigen(d);
    } catch (e) {
      this._portalMsg(e.message || "Speichern fehlgeschlagen", true);
    }
  }

  async _portalSenden() {
    this._portalMsg("Sende …");
    try {
      this._portalZeigen(await this._hass.callWS({ type: "claude_hub/portal_send" }));
    } catch (e) {
      this._portalMsg(e.message || "Senden fehlgeschlagen", true);
    }
  }
}

customElements.define("claude-hub-panel", ClaudeHubPanel);
