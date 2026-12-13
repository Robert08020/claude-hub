/* Claude Hub – Seitenleisten-Panel: Übersicht, App-Verwaltung und Diagnose */
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const APPS_URL = "/claude_hub_apps_static";
const TABS = [
  { id: "uebersicht", label: "Übersicht", icon: "mdi:view-dashboard-outline" },
  { id: "apps", label: "Apps", icon: "mdi:package-variant-closed" },
  { id: "diagnose", label: "Diagnose", icon: "mdi:stethoscope" },
];

class ClaudeHubPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._ids = null;
    this._loading = false;
    this._msg = "";
    this._sig = "";
    this._tab = "uebersicht";
    this._kopiert = false;
    this._sk = null;          // letzte Antwort der App-Verwaltung (Repo, Liste, Fehler)
    this._apps = [];          // [{id, el, mod, fehler}]
    this._appsLoaded = false;
    this.shadowRoot.addEventListener("click", (e) => {
      const t = e.target.closest("[data-tab]");
      if (t) {
        this._tab = t.dataset.tab;
        this._sig = "";
        this._render();
        return;
      }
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
    const m = {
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
      tab: this._tab,
      kopiert: this._kopiert,
      appFehler: this._apps.map((x) => x.fehler || ""),
      appAnzahl: this._apps.length,
      sk: this._sk
        ? { repo: this._sk.repo, fehler: this._sk.fehler, offen: this._sk.skripte.filter((s) => s.status !== "aktuell").length }
        : null,
      ha: this._hass.config?.version || "?",
    };
    m.status = this._status(m);
    return m;
  }

  _status(m) {
    const fehler = [];
    const hinweise = [];
    if (m.sk?.fehler) fehler.push("Apps-Repo: " + m.sk.fehler);
    this._apps.forEach((x) => x.fehler && fehler.push(`App ${x.id}: ${x.fehler}`));
    if (m.update?.state === "on") hinweise.push("Hub-Update verfügbar");
    if (m.sk?.offen) hinweise.push(`${m.sk.offen} App-Update(s) verfügbar`);
    if (fehler.length) return { stufe: "bad", text: fehler.length === 1 ? "1 Fehler" : fehler.length + " Fehler", liste: fehler.concat(hinweise) };
    if (hinweise.length) return { stufe: "warn", text: "Hinweis", liste: hinweise };
    return { stufe: "ok", text: "Alles in Ordnung", liste: [] };
  }

  _diagnose(m) {
    const z = [];
    z.push(`Claude Hub ${m.version} · Standort ${m.standort}`);
    z.push(`Home Assistant ${m.ha}`);
    z.push(`Hub-Update: ${m.update ? (m.update.state === "on" ? `verfügbar (${m.update.latest})` : "aktuell") : "Prüfung nicht gefunden"}`);
    const s = this._sk;
    if (s) {
      z.push(`Apps-Repo: ${s.repo || "nicht eingerichtet"} (${s.branch || "main"}), Token ${s.token_gesetzt ? "gesetzt" : "fehlt"}`);
      z.push(`Zuletzt geprüft: ${s.geprueft || "nie"} · Fehler: ${s.fehler || "keiner"}`);
      (s.skripte || []).forEach((x) => z.push(`  Verfügbar: ${x.name} – installiert ${x.installiert || "nein"}, Repo ${x.verfuegbar} (${x.status})`));
    }
    z.push("Laufende Apps: " + (this._apps.length ? "" : "keine"));
    this._apps.forEach((x) => z.push(`  ${x.id}: ${x.fehler || "läuft"}`));
    return z.join("\n");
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
    } else if (akt === "copy") {
      navigator.clipboard?.writeText(this._diagnose(this._model())).catch(() => {});
      this._kopiert = true;
      setTimeout(() => { this._kopiert = false; this._sig = ""; this._render(); }, 3000);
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

    const tabsHtml = TABS.map((t) => {
      const badge = t.id === "apps" && m.sk?.offen ? `<span class="badge">${m.sk.offen}</span>` : "";
      return `<button class="tab ${m.tab === t.id ? "on" : ""}" data-tab="${t.id}"><ha-icon icon="${t.icon}"></ha-icon><span>${t.label}</span>${badge}</button>`;
    }).join("");

    const keineApps = !m.appAnzahl
      ? `<div class="card"><div class="ct"><span>Noch keine Apps</span></div><div class="sub">Im Tab „Apps“ dein Repo eintragen und Apps installieren (z. B. Ugreen NAS, Portal).</div><div class="btns"><button class="pri" data-tab="apps">Zu den Apps</button></div></div>`
      : "";

    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; padding:16px; box-sizing:border-box; color:var(--primary-text-color); background:var(--primary-background-color); min-height:100%; font-family:var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
        h1 { margin:0; font-size:24px; font-weight:500; }
        .sub { color:var(--secondary-text-color); font-size:13px; margin:4px 0; }
        .wrap { max-width:1100px; margin:0 auto; }
        .top { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
        .top .grow { flex:1; min-width:160px; }
        .stat { display:flex; align-items:center; gap:8px; }
        .tabrow { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; margin:16px 0 4px; }
        .set { display:flex; align-items:center; gap:6px; --mdc-icon-size:18px; }
        .tabs { display:flex; gap:6px; margin:0; padding:4px; border-radius:14px; background:var(--card-background-color); border:1px solid var(--divider-color); width:fit-content; max-width:100%; overflow-x:auto; }
        .tab { display:flex; align-items:center; gap:6px; border:none; background:transparent; color:var(--secondary-text-color); padding:8px 14px; border-radius:10px; font-size:14px; cursor:pointer; --mdc-icon-size:18px; }
        .tab.on { background:var(--primary-color); color:var(--text-primary-color,#fff); }
        .badge { font-size:11px; min-width:18px; text-align:center; padding:1px 6px; border-radius:10px; background:var(--error-color,#db4437); color:#fff; }
        .cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(${this._narrow ? "260px" : "340px"},1fr)); gap:16px; margin-top:16px; align-items:start; }
        .card { background:var(--card-background-color); border-radius:16px; padding:16px; border:1px solid var(--divider-color); box-shadow:var(--ha-card-box-shadow, none); }
        .ct { display:flex; justify-content:space-between; align-items:center; font-size:18px; font-weight:500; gap:8px; }
        .pill { font-size:12px; padding:3px 10px; border-radius:12px; background:var(--divider-color); color:var(--primary-text-color); white-space:nowrap; }
        .pill.ok { background:color-mix(in srgb, var(--success-color,#43a047) 20%, transparent); color:var(--success-color,#43a047); }
        .pill.warn { background:color-mix(in srgb, var(--warning-color,#ffa600) 20%, transparent); color:var(--warning-color,#ffa600); }
        .pill.bad { background:color-mix(in srgb, var(--error-color,#db4437) 20%, transparent); color:var(--error-color,#db4437); }
        .pill.big { font-size:14px; padding:6px 14px; }
        .liste { margin:8px 0 0; padding-left:18px; font-size:13px; color:var(--secondary-text-color); }
        .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:6px 12px; margin:10px 0; font-size:14px; }
        .grid2 > div:nth-child(odd) { color:var(--secondary-text-color); }
        .btns { display:flex; gap:8px; margin-top:12px; flex-wrap:wrap; }
        input[type=text], input[type=password], textarea { width:100%; box-sizing:border-box; margin:4px 0 10px; padding:9px 10px; border-radius:10px; border:1px solid var(--divider-color); background:var(--secondary-background-color); color:var(--primary-text-color); font:inherit; font-size:14px; }
        label { font-size:13px; color:var(--secondary-text-color); }
        .bar { height:8px; border-radius:4px; background:var(--divider-color); overflow:hidden; margin:2px 0 10px; }
        .bar i { display:block; height:100%; background:var(--primary-color); }
        .row { display:flex; gap:8px; }
        .row input { flex:1; }
        button, .btn { cursor:pointer; border:1px solid var(--divider-color); background:transparent; color:var(--primary-text-color); padding:8px 14px; border-radius:10px; font-size:14px; text-decoration:none; }
        button.tab { border:none; }
        button.pri { background:var(--primary-color); color:var(--text-primary-color,#fff); border-color:var(--primary-color); }
        button:disabled { opacity:.5; cursor:default; }
        .msg { margin-top:8px; padding:8px 12px; border-radius:10px; background:var(--divider-color); font-size:14px; }
        pre { margin:10px 0 0; padding:12px; border-radius:10px; background:var(--secondary-background-color); font-size:12px; line-height:1.5; white-space:pre-wrap; word-break:break-word; }
        [hidden] { display:none !important; }
      </style>
      <div class="wrap">
        <div class="top">
          <ha-menu-button id="menu"></ha-menu-button>
          <div class="grow">
            <h1>Claude Hub</h1>
            <div class="sub">${esc(m.standort)} · Version ${esc(m.version)}</div>
          </div>
          <div class="stat"><span class="pill big ${m.status.stufe}">${esc(m.status.text)}</span></div>
        </div>
        ${m.status.liste.length ? `<ul class="liste">${m.status.liste.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
        <div class="tabrow">
          <div class="tabs">${tabsHtml}</div>
          <button class="set" data-act="settings"><ha-icon icon="mdi:cog-outline"></ha-icon><span>Einstellungen</span></button>
        </div>

        <div ${m.tab === "uebersicht" ? "" : "hidden"}>
          <div class="cards">
            ${verfuegbar || m.msg ? `<div class="card">
              <div class="ct"><span>Hub-Update</span>${verfuegbar ? `<span class="pill warn">Update verfügbar</span>` : ""}</div>
              ${updHtml}
              ${m.msg ? `<div class="msg">${esc(m.msg)} <button data-act="restart">Jetzt neu starten</button></div>` : ""}
            </div>` : ""}
            <div id="appcards" style="display:contents"></div>
            ${keineApps}
            ${skriptHtml}
          </div>
        </div>

        <div ${m.tab === "apps" ? "" : "hidden"}>
          <div class="cards"><div id="appslot"></div></div>
        </div>

        <div ${m.tab === "diagnose" ? "" : "hidden"}>
          <div class="cards">
            <div class="card" style="grid-column:1/-1">
              <div class="ct"><span>Diagnose</span><span class="pill ${m.status.stufe}">${esc(m.status.text)}</span></div>
              <div class="sub">Zusammenfassung ohne Passwörter und Token, zum Weitergeben bei Problemen.</div>
              <pre>${esc(this._diagnose(m))}</pre>
              <div class="btns"><button class="pri" data-act="copy">${m.kopiert ? "Kopiert" : "Diagnose kopieren"}</button></div>
            </div>
          </div>
        </div>
      </div>`;
    const mb = this.shadowRoot.getElementById("menu");
    if (mb) { mb.hass = this._hass; mb.narrow = this._narrow; }
    this.shadowRoot.getElementById("appslot").appendChild(this._appsEl());
    const box = this.shadowRoot.getElementById("appcards");
    for (const a of this._apps) {
      box.appendChild(a.el);
      this._appKopf(a);
    }
  }

  // ---- Apps: installierte Apps mit eigener Oberfläche einbinden --------------------------
  _ctx(el) {
    return { hass: this._hass, esc, callWS: (m) => this._hass.callWS(m), el };
  }

  async _appsLaden() {
    if (!this._hass || this._appsBusy || Date.now() - (this._appsT || 0) < 3000) return;
    this._appsT = Date.now();
    this._appsBusy = true;
    try {
      const liste = await this._hass.callWS({ type: "claude_hub/apps_liste" });
      this._apps = [];
      for (const a of liste) {
        // Jede App-Karte: Kopf vom Hub (Name, Version, Aktuell/Update möglich) + Inhalt der App
        const el = document.createElement("div");
        el.className = "card";
        el.innerHTML = `<div class="ct"><span class="an"></span><span class="pill av"></span></div><div class="sub avz"></div><div class="ab"></div>`;
        const body = el.querySelector(".ab");
        const eintrag = { id: a.id, el, body, mod: null, fehler: a.fehler || "" };
        this._apps.push(eintrag);
        if (a.fehler) {
          body.innerHTML = `<div class="sub"><span class="pill bad">Fehler</span> ${esc(a.fehler)}</div>`;
        } else if (a.ui) {
          try {
            eintrag.mod = await import(`${APPS_URL}/${encodeURIComponent(a.id)}/panel.js?v=${a.v}`);
            eintrag.mod.mount(body, this._ctx(body));
          } catch (e) {
            eintrag.fehler = "Oberfläche: " + (e.message || e);
            body.innerHTML = `<div class="sub"><span class="pill bad">Oberfläche</span> ${esc(e.message || e)}</div>`;
          }
        } else {
          body.innerHTML = `<div class="sub">App ohne Oberfläche, läuft.</div>`;
        }
        this._appKopf(eintrag);
      }
      this._appsLoaded = true;
      this._sig = "";
      this._render();
    } catch (_e) {
      /* Hub lädt noch: beim nächsten hass-Update erneut versuchen */
    }
    this._appsBusy = false;
  }

  // Kopf der App-Karte: Name, "Version x" bzw. "Version x → Update y", Pille Aktuell / Update möglich
  _appKopf(a) {
    const s = (this._sk?.skripte || []).find((x) => x.id === a.id);
    const q = (c) => a.el.querySelector(c);
    q(".an").textContent = s?.name || a.id;
    const p = q(".av");
    if (!this._sk) { p.className = "pill av"; p.textContent = "…"; q(".avz").textContent = ""; return; }
    if (!s) { p.className = "pill av"; p.textContent = "nicht im Repo"; q(".avz").textContent = ""; return; }
    if (s.status === "update") {
      p.className = "pill av warn"; p.textContent = "Update möglich";
      q(".avz").textContent = `Version ${s.installiert || "?"} → Update ${s.verfuegbar}`;
    } else {
      p.className = "pill av ok"; p.textContent = "Aktuell";
      q(".avz").textContent = `Version ${s.installiert || s.verfuegbar}`;
    }
  }

  _appsUpdate() {
    for (const a of this._apps) {
      try {
        if (a.mod && a.mod.update) a.mod.update(this._ctx(a.body), a.body);
      } catch (_e) { /* eine App darf das Panel nicht stören */ }
    }
  }

  // ---- Apps-Verwaltung (Apps und Skripte aus dem eigenen Repo) ----------------------------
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
      if (b) this._appsRuf(b.dataset.app === "zurueck" ? "claude_hub/skripte_zurueck" : "claude_hub/skripte_install", { app: b.dataset.id }, true);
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
      m.style.background = bad ? "var(--error-color,#db4437)" : "";
      m.style.color = bad ? "#fff" : "";
    };
    try {
      const d = await this._hass.callWS({ type: typ, ...extra });
      this._sk = d;
      if (document.activeElement !== q("#a-repo")) q("#a-repo").value = d.repo || "";
      q("#a-branch").value = d.branch || "main";
      q("#a-token").value = "";
      q("#a-token").placeholder = d.token_gesetzt ? "gespeichert – leer lassen zum Behalten" : "";
      const pill = q("#a-pill");
      const offen = d.skripte.filter((s) => s.status !== "aktuell").length;
      pill.className = "pill " + (d.fehler ? "bad" : offen ? "warn" : d.repo ? "ok" : "");
      pill.textContent = !d.repo ? "nicht eingerichtet" : d.fehler ? "Fehler" : offen ? offen + " verfügbar" : "aktuell";
      msg(d.fehler || (d.geprueft ? "Geprüft: " + new Date(d.geprueft).toLocaleString("de-DE") : ""), !!d.fehler);
      q("#a-list").innerHTML = d.skripte
        .map(
          (s) => `<div style="border-top:1px solid var(--divider-color);margin-top:12px;padding-top:10px">
            <div class="ct"><span>${esc(s.name)}</span><span class="pill ${s.status === "aktuell" ? "ok" : s.status === "update" ? "warn" : ""}">${esc(s.installiert || "nicht installiert")}${s.status === "update" ? " → " + esc(s.verfuegbar) : s.status === "neu" ? " (" + esc(s.verfuegbar) + ")" : ""}</span></div>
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
        setTimeout(() => this._appsLaden(), 5000);
      }
      this._sig = "";
      this._render();
    } catch (e) {
      msg(e.message || "Fehlgeschlagen", true);
      this._sk = { repo: q("#a-repo").value, branch: q("#a-branch").value, token_gesetzt: false, skripte: [], fehler: e.message || "Fehlgeschlagen", geprueft: null };
      this._sig = "";
      this._render();
    }
  }
}

customElements.define("claude-hub-panel", ClaudeHubPanel);
