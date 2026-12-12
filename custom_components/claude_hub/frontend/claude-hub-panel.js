/* Claude Hub – Seitenleisten-Panel: Hub-Update, App-Verwaltung und die Oberflächen der installierten Apps */
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const APPS_URL = "/claude_hub_apps_static";

class ClaudeHubPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._ids = null;
    this._loading = false;
    this._msg = "";
    this._sig = "";
    this._apps = [];        // [{id, el, mod}]
    this._appsLoaded = false;
    this.shadowRoot.addEventListener("click", (e) => {
      const b = e.target.closest("[data-act]");
      if (b) this._aktion(b.dataset.act, b.dataset.id);
    });
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._ids && !this._loading) this._ladeIds();
    this._render();
    if (!this._appsLoaded) this._appsLaden();
    else this._appsUpdate();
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

  _model() {
    const ids = this._ids || [];
    const ov = ids.find((e) => e.unique_id === "claude_hub_uebersicht");
    const ovs = ov ? this._hass.states[ov.entity_id] : null;
    const a = (ovs && ovs.attributes) || {};
    const upd = Object.values(this._hass.states).find(
      (s) =>
        s.entity_id.startsWith("update.") &&
        (String(s.attributes.release_url || "").includes("claude-hub") || s.attributes.title === "Claude Hub")
    );
    return {
      version: a.version || "?",
      standort: a.standort || "?",
      skripte: Array.isArray(a.skripte_details) ? a.skripte_details : [],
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
        <div class="sub">Version ${esc(m.version)} · Verwaltung für deine eigenen Apps</div>
        <div class="cards">
          <div class="card">
            <div class="ct"><span>Hub-Update</span></div>
            ${updHtml}
            ${m.msg ? `<div class="msg">${esc(m.msg)} <button data-act="restart">Jetzt neu starten</button></div>` : ""}
            <div class="btns"><button data-act="settings">Einstellungen</button></div>
          </div>
          <div id="appslot"></div>
          <div id="appcards" style="display:contents"></div>
          ${skriptHtml}
        </div>
      </div>`;
    this.shadowRoot.getElementById("appslot").appendChild(this._appsEl());
    const box = this.shadowRoot.getElementById("appcards");
    for (const a of this._apps) box.appendChild(a.el);
  }

  // ---- Apps: installierte Apps mit eigener Oberfläche einbinden --------------------------
  _ctx(el) {
    return { hass: this._hass, esc, callWS: (m) => this._hass.callWS(m), el };
  }

  async _appsLaden(neu) {
    if (!this._hass || this._appsBusy) return;
    this._appsBusy = true;
    try {
      const liste = await this._hass.callWS({ type: "claude_hub/apps_liste" });
      this._apps = [];
      for (const a of liste) {
        const el = document.createElement("div");
        el.className = "card";
        const eintrag = { id: a.id, el, mod: null };
        this._apps.push(eintrag);
        if (a.fehler) {
          el.innerHTML = `<div class="ct"><span>${esc(a.id)}</span><span class="pill bad">Fehler</span></div><div class="sub">${esc(a.fehler)}</div>`;
        } else if (a.ui) {
          try {
            eintrag.mod = await import(`${APPS_URL}/${encodeURIComponent(a.id)}/panel.js?v=${a.v}`);
            eintrag.mod.mount(el, this._ctx(el));
          } catch (e) {
            el.innerHTML = `<div class="ct"><span>${esc(a.id)}</span><span class="pill bad">Oberfläche</span></div><div class="sub">${esc(e.message || e)}</div>`;
          }
        } else {
          el.innerHTML = `<div class="ct"><span>${esc(a.id)}</span><span class="pill ok">läuft</span></div><div class="sub">App ohne Oberfläche</div>`;
        }
      }
      this._appsLoaded = true;
      this._sig = "";
      this._render();
    } catch (_e) {
      /* Hub lädt noch: beim nächsten hass-Update erneut versuchen */
    }
    this._appsBusy = false;
  }

  _appsUpdate() {
    for (const a of this._apps) {
      try {
        if (a.mod && a.mod.update) a.mod.update(this._ctx(a.el), a.el);
      } catch (_e) { /* eine App darf das Panel nicht stören */ }
    }
  }

  // ---- Apps-Verwaltung (Skripte und Apps aus dem eigenen Repo claude_hub_apps) ----
  _appsEl() {
    if (this._aEl) return this._aEl;
    const el = document.createElement("div");
    el.className = "card";
    el.innerHTML = `
      <div class="ct"><span>Apps</span><span class="pill" id="a-pill">…</span></div>
      <div class="sub">Eigene Apps und Skripte einzeln aus deinem Repo aktualisieren, ohne den Hub zu ändern.</div>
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
      if (b) this._appsRuf(b.dataset.app === "zurueck" ? "claude_hub/skripte_zurueck" : "claude_hub/skripte_install", { id: b.dataset.id }, true);
    });
    this._aEl = el;
    this._appsRuf("claude_hub/skripte_get", {});
    return el;
  }

  async _appsRuf(typ, extra, codeAenderung) {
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
      if (codeAenderung) {
        msg("Gespeichert. Der Hub lädt neu, die Oberfläche der App erscheint gleich.");
        this._appsLoaded = false;
        this._appsBusy = false;
        setTimeout(() => this._appsLaden(true), 5000);
      }
    } catch (e) {
      msg(e.message || "Fehlgeschlagen", true);
    }
  }
}

customElements.define("claude-hub-panel", ClaudeHubPanel);
