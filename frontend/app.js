"use strict";
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const inr = n => "₹" + Math.round(n || 0).toLocaleString("en-IN");
const when = t => t ? esc(String(t).replace("T", " ").slice(0, 16)) : "—";
const MSG = {pre_closure: "Pre-closure", due_date: "Due date", overdue: "Overdue", cibil: "CIBIL", part_payment: "Part-payment", debt_relief: "Debt relief"};
const PAGES = {
  dashboard: {title: "Home", date: true, hint: "Chuni hui date par aaj kitne customers ko kaun sa message jayega, uska poora summary. Date upar se badal sakte ho."},
  loans: {title: "Customers (Loans)", date: true, hint: "Sheet ke saare loans. Naam ya loan number se search karo. 'Aaj ka message' wale customers ko chun kar dekh sakte ho."},
  sendlog: {title: "Bheje Gaye Messages", date: true, hint: "WhatsApp / SMS / Email jo bheje gaye: kab gaya, sent ya failed, kitni koshish lagi."},
  followup: {title: "Follow-up / Call List", date: true, hint: "Jinko message delivered nahi hua ya padha nahi gaya, unki call list yahan banti hai."},
  run: {title: "Messages Bhejo", date: true, hint: "Yahan se automatic schedule dekho ya khud se messages bhejo. Pehle 'Test Run' karo, phir asli."},
  settings: {title: "Settings", date: false, hint: "Sab kuch yahan se badlo: Google Sheet, WhatsApp/SMS/Email keys, time, templates. Badlav ke baad Save dabana na bhoolo."},
  alerts: {title: "Alerts", date: false, hint: "Failure ke alerts aur test-mode mein jo messages 'bheje' gaye unki copy."},
};
let page = "dashboard", sub = "", seq = 0, SET = null, lastRun = "";
const cache = {loans: [], shown: 100};
const filt = {q: "", status: "", today: false, sort: "day"};

/* ---------- helpers ---------- */
let toastTimer;
function toast(msg, kind = "") {
  const e = $("#toast");
  e.textContent = msg; e.className = "toast " + kind;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => e.classList.add("hidden"), kind === "bad" ? 6000 : 3500);
}
async function api(path, opt = {}) {
  const h = {Authorization: "Bearer " + (localStorage.token || "")};
  if (typeof opt.body === "string") h["Content-Type"] = "application/json";
  let r;
  try { r = await fetch("/api" + path, {...opt, headers: h}); }
  catch { throw new Error("Server se connect nahi ho paya. Internet / server check karo."); }
  if (r.status === 401 || r.status === 503) {
    showLogin(r.status === 503 ? "Server par ADMIN_TOKEN set karo" : "Invalid token"); throw new Error("auth");
  }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : r.statusText || "Error");
  return j;
}
async function busy(btn, label, fn) {
  const old = btn.textContent;
  btn.disabled = true; btn.textContent = label;
  try { return await fn(); } finally { btn.disabled = false; btn.textContent = old; }
}
const dateQ = () => "date=" + $("#date").value;
const badge = (s, cls) => `<span class="badge b-${esc(cls || s)}">${esc(s)}</span>`;
function table(cols, rows, keys) {
  if (!rows.length) return `<p class="state">Koi data nahi</p>`;
  const cell = (k, r, i) => `<td data-label="${esc(cols[i])}">${typeof k === "function" ? k(r) : esc(r[k])}</td>`;
  return `<div class="tw"><table><thead><tr>${cols.map(c => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>` +
    rows.map(r => `<tr>${keys.map((k, i) => cell(k, r, i)).join("")}</tr>`).join("") + `</tbody></table></div>`;
}
function bars(obj, fmt = x => x) {
  const m = Math.max(1, ...Object.values(obj));
  return Object.entries(obj).map(([k, v]) => `<div class="hb"><span class="n">${esc(fmt(k))}</span><span class="t"><i style="width:${v / m * 100}%"></i></span><b>${v}</b></div>`).join("") || `<p class="muted">—</p>`;
}
const statusBadge = s => badge(s === "ok" ? "ok" : s, s === "ok" ? "sent" : s === "dry" ? "dry" : "failed");

/* ---------- pages ---------- */
const pages = {
  async dashboard() {
    const o = await api("/overview?" + dateQ());
    const sent = Object.entries(o.sent_today).map(([c, v]) => `<div class="stat">${esc(c)}: ${badge((v.sent || 0) + " sent", "sent")} ${v.failed ? badge(v.failed + " failed", "failed") : ""}</div>`).join("") || `<span class="muted">Is date par abhi kuch nahi bheja</span>`;
    return `<div class="grid">${[["Total loans", o.total_loans], ["Planned messages", o.planned_total], ["Active outstanding", inr(o.outstanding_total)], ["Data issues", o.data_issues.length]]
      .map(([l, v]) => `<div class="card kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("")}</div>
      <div class="row2">
        <div class="card"><h3>Is date par kis message ke kitne</h3>${bars(o.planned_by_message, k => MSG[k] || k)}</div>
        <div class="card"><h3>Portfolio</h3>${bars(o.buckets, k => ({upcoming: "Upcoming (T-)", due_today: "Due today", overdue_1_20: "Overdue 1-20 days", overdue_20_plus: "Overdue 20+ (no automation)"}[k]))}<h3 style="margin-top:16px">Status</h3>${bars(o.by_status)}</div>
      </div>
      <div class="card"><h3>Send status</h3>${sent}</div>
      ${o.data_issues.length ? `<div class="card"><h3>Data issues</h3>${table(["Row", "Loan", "Reason"], o.data_issues, ["row", "loan_no", "reason"])}</div>` : ""}`;
  },
  async loans() {
    cache.loans = (await api("/loans?" + dateQ())).loans; cache.shown = 100;
    return `<div class="bar"><input id="f" class="grow" type="search" placeholder="Search name / loan / lead…" aria-label="Search" value="${esc(filt.q)}">
      <select id="fs" aria-label="Status"><option value="">All status</option>${["OPEN", "PART_PAYMENT", "SKIP"].map(s => `<option ${filt.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>
      <select id="fo" aria-label="Sort"><option value="day">Sort: due date</option><option value="out" ${filt.sort === "out" ? "selected" : ""}>Sort: outstanding</option><option value="name" ${filt.sort === "name" ? "selected" : ""}>Sort: name</option></select>
      <label><input type="checkbox" id="fm" ${filt.today ? "checked" : ""}> sirf is date ke message wale</label></div>
      <div class="bar"><span class="muted" id="cnt"></span><button class="btn sec" id="csv">⬇ Excel/CSV download</button></div><div id="lt"></div>`;
  },
  async sendlog() {
    return `<div class="bar"><select id="sc" aria-label="Channel"><option value="">All channels</option><option>whatsapp</option><option>sms</option><option>email</option></select>
      <select id="ss" aria-label="Status"><option value="">All status</option><option>sent</option><option>failed</option></select>
      <label><input type="checkbox" id="sall"> saari dates</label><button class="btn sec" id="sgo">Refresh</button></div><div id="st"></div>`;
  },
  async followup() {
    const j = await api("/followup?" + dateQ());
    const names = {call_list: "Call list (reachable)", call_sms_email_list: "Call + SMS + Email (delivered, not read)", tracing_list: "Tracing list (failed)"};
    return `<p class="muted">WhatsApp delivery result ke hisaab se actions. (Abhi mock data par.)</p>` + Object.entries(j.lists).map(([k, rows]) =>
      `<div class="card"><h3>${names[k]} ${badge(rows.length, "OPEN")}</h3>${table(["Lead", "Loan", "Message", "Result", "Mobile", "Alt", "Action"], rows, ["lead_id", "loan_no", "message", "whatsapp_result", "mobile", "alt_mobile", "action"])}</div>`).join("");
  },
  async run() {
    const sc = await api("/schedule");
    const stCls = {done: "sent", disabled: "SKIP", missed: "failed", gave_up: "failed"}[sc.state_today] || "warn";
    const last = sc.last_run ? `${when(sc.last_run.ts)} · ${esc(sc.last_run.trigger)} ${statusBadge(sc.last_run.status)}` : "abhi tak koi run nahi";
    return `<div class="grid">
      <div class="card kpi"><div class="l">Schedule</div><div class="v">${sc.enabled ? esc(sc.time) : "OFF"}</div><div class="muted">${esc(sc.timezone)} · mode ${esc(sc.mode)}</div></div>
      <div class="card kpi"><div class="l">Next scheduled run</div><div class="v" style="font-size:18px">${sc.enabled ? when(sc.next_run) : "—"}</div>${badge("aaj: " + sc.state_today, stCls)}</div>
      <div class="card kpi"><div class="l">Last run</div><div style="margin-top:8px">${last}</div></div></div>
      <div class="card"><h3>Abhi khud se bhejo</h3>
        <p class="muted">Upar chuni hui date ke liye abhi run karo. Test mode mein kuch nahi bheja jata, sirf dikhata hai kya jayega. Dobara run karne par sirf failed / naye messages jaate hain, duplicate nahi.
        Time aur on/off: <a href="#settings/schedule">Settings → Schedule</a>.</p>
        <div class="bar"><label><input type="checkbox" id="dry" checked> Sirf test (kuch bheja nahi jayega)</label><button class="btn big" id="go">▶ Run karo</button></div>
        <div id="out" aria-live="polite">${lastRun || `<span class="muted">Result yahan dikhega…</span>`}</div></div>
      <div class="card"><h3>Pichle runs</h3><div id="hist">${histTable(sc.history)}</div></div>
      <div class="card"><h3>Sheet ki jagah CSV file upload karo (optional)</h3><div class="bar"><input type="file" id="mis" accept=".csv" aria-label="MIS CSV"><button class="btn sec" id="up">Upload</button></div></div>`;
  },
  async settings() {
    SET = await api("/settings");
    return `<div id="warns"></div><div class="tabs" id="stabs" role="tablist"></div><div class="card" id="spanel"></div>`;
  },
  async alerts() {
    const j = await api("/alerts");
    return `<div class="card"><h3>Alerts</h3><pre>${esc(j.alerts.join("\n") || "—")}</pre></div>
      <div class="card"><h3>Mock outbox (latest)</h3>${table(["Time", "Channel", "Message", "Loan", "Payload"], j.outbox,
        [r => when(r.ts), "channel", "message_id", "loan_no", r => esc(JSON.stringify(r.payload).slice(0, 140))])}</div>`;
  },
};
const histTable = h => table(["Time", "Trigger", "For date", "Mode", "Status", "Loans", "Sent", "Failed", "Note"], h,
  [r => when(r.ts), "trigger", "date", "mode", r => statusBadge(r.status), "loans", r => r.status === "dry" ? "—" : r.sent, "failed", "note"]);

function runSummary(j) {
  if (j.blocked) return `<div class="warn"><b>Run BLOCKED</b> (preflight fail)<br>${(j.preflight_errors || []).map(esc).join("<br>")}</div>`;
  const dry = j.mode === "dry";
  return `<div class="stat">${statusBadge(dry ? "dry" : j.failures.length ? "failed" : "ok")} ${esc(j.run_date)} · ${j.loans_read} loans ·
      ${dry ? `<b>${(j.planned || []).length}</b> messages plan hue (kuch bheja nahi)` : `<b>${j.sent}</b> sent, <b>${j.failures.length}</b> failed`}
      ${j.data_issues.length ? ` · ${badge(j.data_issues.length + " data issues", "warn")}` : ""}${j.stale_mis_loans ? ` · ${badge(j.stale_mis_loans + " stale-MIS loans", "warn")}` : ""}</div>
    ${j.failures.length ? `<pre style="margin-top:8px">${esc(j.failures.join("\n"))}</pre>` : ""}
    <details><summary>Raw details</summary><pre>${esc(JSON.stringify({...j, planned: undefined}, null, 2))}</pre></details>`;
}

/* ---------- hooks (page wiring) ---------- */
const hooks = {
  loans() {
    const draw = () => {
      filt.q = $("#f").value; filt.status = $("#fs").value; filt.sort = $("#fo").value; filt.today = $("#fm").checked;
      const t = filt.q.toLowerCase();
      const rows = cache.loans.filter(l => (!filt.status || l.status === filt.status) && (!filt.today || l.messages.length) &&
        (!t || (l.name + l.loan_no + l.lead_id + l.mobile).toLowerCase().includes(t)));
      rows.sort(filt.sort === "out" ? (a, b) => b.total_outstanding - a.total_outstanding : filt.sort === "name" ? (a, b) => a.name.localeCompare(b.name) : (a, b) => b.day - a.day);
      cache.filtered = rows;
      $("#cnt").textContent = `${rows.length} loans`;
      const view = rows.slice(0, cache.shown);
      $("#lt").innerHTML = table(["Lead", "Loan", "Name", "Due", "Day", "Status", "Repay", "Outstanding", "Messages", "Flags"], view,
        ["lead_id", "loan_no", "name", "repayment_date", "day_label", l => badge(l.status) + (l.skip_reason ? ` <span class="muted">${esc(l.skip_reason)}</span>` : ""),
         l => inr(l.repay_amount), l => inr(l.total_outstanding), l => l.messages.map(x => MSG[x]).join(", "), l => l.flags.map(f => badge(f, "warn")).join(" ")]) +
        (rows.length > view.length ? `<div class="more"><button class="btn sec" id="more">Aur dikhao (${rows.length - view.length} baaki)</button></div>` : "");
      if ($("#more")) $("#more").onclick = () => { cache.shown += 100; draw(); };
    };
    ["#f", "#fs", "#fo", "#fm"].forEach(s => $(s).addEventListener("input", () => { cache.shown = 100; draw(); })); draw();
    $("#csv").onclick = () => {
      const rows = cache.filtered || [], head = ["lead_id", "loan_no", "name", "repayment_date", "day_label", "status", "repay_amount", "total_outstanding"];
      const csv = [head, ...rows.map(r => head.map(k => `"${String(r[k] ?? "").replace(/"/g, '""')}"`))].map(r => r.join(",")).join("\n");
      const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(new Blob([csv], {type: "text/csv"})), download: "loans.csv"});
      a.click(); URL.revokeObjectURL(a.href);
    };
  },
  sendlog() {
    const go = async () => {
      const my = ++seq;
      $("#st").innerHTML = `<div class="skel"></div>`;
      try {
        const d = $("#sall").checked ? "" : dateQ();
        const rows = await api(`/sendlog?${d}&channel=${$("#sc").value}&status=${$("#ss").value}`);
        if (my === seq) $("#st").innerHTML = table(["Time", "Loan", "Message", "Channel", "Status", "Delivery", "Tries", "Response"], rows,
          [r => when(r.ts), "loan_no", "message_id", "channel", r => badge(r.status), "delivery_status", "attempts", "response"]);
      } catch (e) { if (e.message !== "auth") $("#st").innerHTML = `<p class="err">${esc(e.message)}</p>`; }
    };
    ["#sc", "#ss", "#sall"].forEach(s => $(s).addEventListener("change", go)); $("#sgo").onclick = go; go();
  },
  run() {
    $("#go").onclick = () => {
      const dry = $("#dry").checked;
      if (!dry && !confirm("REAL run: current mode ke hisaab se messages jaa sakte hain. Continue?")) return;
      busy($("#go"), "Chal raha hai…", async () => {
        $("#out").innerHTML = `<div class="skel"></div>`;
        try {
          const j = await api("/run", {method: "POST", body: JSON.stringify({date: $("#date").value, dry_run: dry})});
          lastRun = runSummary(j); $("#out").innerHTML = lastRun;
          toast(j.blocked ? "Run BLOCKED – details dekho" : dry ? "Dry-run complete" : "Run complete", j.blocked ? "bad" : "good");
          const sc = await api("/schedule"); $("#hist").innerHTML = histTable(sc.history);
        } catch (e) { if (e.message !== "auth") { $("#out").innerHTML = `<p class="err">${esc(e.message)}</p>`; toast(e.message, "bad"); } }
      });
    };
    $("#up").onclick = () => {
      const f = $("#mis").files[0]; if (!f) return toast("Pehle CSV file chuno", "bad");
      busy($("#up"), "Uploading…", async () => {
        const fd = new FormData(); fd.append("file", f);
        const r = await fetch("/api/mis/upload", {method: "POST", body: fd, headers: {Authorization: "Bearer " + (localStorage.token || "")}});
        const j = await r.json().catch(() => ({}));
        r.ok ? toast(j.rows + " rows upload hue", "good") : toast(j.detail || "Upload fail", "bad");
      });
    };
  },
  settings() { drawSettings(); },
};

/* ---------- settings ---------- */
const YAML_TABS = {rules: "Rules (cadence, finance %, status)", templates: "Templates (WhatsApp / SMS / Email)"};
function fieldHtml(f) {
  const id = "f-" + f.key, src = `<span class="badge ${f.source === "ui" ? "b-sent" : ""}" title="value kahan se aa rahi hai">${esc(f.source)}</span>`;
  let input;
  if (f.type === "select") input = `<select id="${id}">${f.options.map(o => `<option ${o === f.value ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
  else if (f.type === "multi") {
    const cur = (f.value || f.options.join(",")).split(",").map(x => x.trim());
    input = `<div class="ck">${f.options.map(o => `<label><input type="checkbox" data-multi="${esc(f.key)}" value="${esc(o)}" ${cur.includes(o) ? "checked" : ""}> ${esc(o)}</label>`).join("")}</div>`;
  } else if (f.secret) input = `<input id="${id}" type="password" autocomplete="new-password" placeholder="${f.is_set ? esc(f.masked) + " (badalne ke liye naya daalo)" : "not set"}">`;
  else input = `<input id="${id}" type="${f.type === "number" ? "number" : "text"}" inputmode="${f.type === "number" ? "numeric" : "text"}" value="${esc(f.value)}">`;
  return `<div class="fld"><label for="${id}">${esc(f.label)} ${src}</label>${input}${f.help ? `<small class="muted">${esc(f.help)}</small>` : ""}</div>`;
}
function collect(g) {
  const v = {};
  g.fields.forEach(f => {
    v[f.key] = f.type === "multi" ? $$(`[data-multi="${f.key}"]:checked`).map(x => x.value).join(",") : $("#f-" + f.key).value;
  });
  return v;
}
async function drawSettings() {
  if (sub !== "" && !SET.groups.some(g => g.id === sub) && !YAML_TABS[sub]) sub = "";
  const cur = sub || SET.groups[0].id;
  $("#warns").innerHTML = SET.warnings.map(w => `<div class="warn">${esc(w)}</div>`).join("") + `<p class="muted">Settings store: <b>${esc(SET.backend)}</b></p>`;
  const tabs = [...SET.groups.map(g => [g.id, g.title]), ...Object.keys(YAML_TABS).map(k => [k, k[0].toUpperCase() + k.slice(1)])];
  $("#stabs").innerHTML = tabs.map(([id, t]) => `<a href="#settings/${id}" role="tab" aria-selected="${id === cur}" class="${id === cur ? "on" : ""}">${esc(t)}</a>`).join("");
  const g = SET.groups.find(x => x.id === cur), p = $("#spanel");
  const refresh = async () => { SET = await api("/settings"); drawSettings(); };
  if (g) {
    const testable = ["whatsapp", "sms", "email"].includes(g.id);
    p.innerHTML = `<h3>${esc(g.title)}</h3>${g.fields.map(fieldHtml).join("")}
      ${testable ? `<div class="fld"><label for="ttest">Test send (pehle Save karo)</label>
        <input type="text" id="ttest" placeholder="${g.id === "email" ? "test email address" : "10-digit test mobile"}" inputmode="${g.id === "email" ? "email" : "tel"}">
        ${g.id === "whatsapp" ? `<input type="text" id="tcamp" placeholder="AiSensy approved campaign name" aria-label="Campaign">` : ""}
        <div><button class="btn sec" id="tsend">Test message bhejo: ${esc(g.id)}</button></div><small class="muted">Saved credentials se REAL test message jaata hai.</small></div>` : ""}
      <div class="bar"><button class="btn" id="ssave">Save ${esc(g.title)}</button>${g.id === "mis" ? `<button class="btn sec" id="stest">Google Sheet connection check karo</button>` : ""}</div><div id="sout"></div>`;
    const show = (v, ok) => { $("#sout").innerHTML = typeof v === "string" ? `<p class="${ok === false ? "err" : "muted"}">${esc(v)}</p>` : `<pre>${esc(JSON.stringify(v, null, 2))}</pre>`; };
    $("#ssave").onclick = () => busy($("#ssave"), "Saving…", async () => {
      try { await api("/settings", {method: "PUT", body: JSON.stringify({values: collect(g)})}); toast(g.title + " saved", "good"); await refresh(); }
      catch (e) { if (e.message !== "auth") toast(e.message, "bad"); }
    });
    if (testable) $("#tsend").onclick = () => busy($("#tsend"), "Sending…", async () => {
      try { show(await api("/settings/test-channel", {method: "POST", body: JSON.stringify({channel: g.id, to: $("#ttest").value, campaign: $("#tcamp") ? $("#tcamp").value : ""})})); }
      catch (e) { show(e.message, false); }
    });
    if (g.id === "mis") $("#stest").onclick = () => busy($("#stest"), "Testing…", async () => {
      try { show(await api("/settings/test-mis", {method: "POST"})); } catch (e) { show(e.message, false); }
    });
  } else {
    p.innerHTML = `<div class="skel"></div>`;
    const j = await api("/config/" + cur);
    p.innerHTML = `<h3>${esc(YAML_TABS[cur])}</h3><textarea id="yaml" spellcheck="false" aria-label="${esc(cur)} yaml">${esc(j.yaml)}</textarea>
      <div class="bar" style="margin-top:10px"><button class="btn" id="ysave">Save</button><button class="btn sec" id="yreset">Reset to default</button>
      <span class="muted">${SET.yaml_overridden.includes(cur + ".yaml") ? "Custom version active" : "Default (repo) version"} · validate hokar save hota hai</span></div>`;
    $("#ysave").onclick = () => busy($("#ysave"), "Saving…", async () => {
      try { await api("/config/" + cur, {method: "PUT", body: JSON.stringify({yaml: $("#yaml").value})}); toast(cur + " saved", "good"); await refresh(); }
      catch (e) { if (e.message !== "auth") toast(e.message, "bad"); }
    });
    $("#yreset").onclick = async () => {
      if (!confirm("Default version par wapas jaana hai? Aapke changes hat jayenge.")) return;
      try { await api("/config/" + cur, {method: "DELETE"}); toast("Reset ho gaya", "good"); await refresh(); } catch (e) { if (e.message !== "auth") toast(e.message, "bad"); }
    };
  }
}

/* ---------- router / shell ---------- */
async function load() {
  const my = ++seq, meta = PAGES[page];
  $("#title").textContent = meta.title; document.title = meta.title + " · Udhaar Portal";
  $("#dateBox").classList.toggle("hidden", !meta.date);
  $$("#nav a").forEach(a => { a.classList.toggle("on", a.dataset.p === page); a.toggleAttribute("aria-current", a.dataset.p === page); });
  $("#page").innerHTML = `<div class="skel"></div><div class="skel"></div><div class="skel"></div>`;
  try {
    const html = await pages[page]();
    if (my !== seq) return;                         // beech me page badal gaya: purana response ignore
    $("#page").innerHTML = `<p class="hint">${esc(meta.hint)}</p>` + html; hooks[page] && hooks[page]();
  } catch (e) {
    if (my !== seq || e.message === "auth") return;
    $("#page").innerHTML = `<div class="card state"><p class="err">${esc(e.message)}</p><button class="btn" id="retry">Retry</button></div>`;
    $("#retry").onclick = load;
  }
}
function route() {
  const [p, s = ""] = location.hash.slice(1).split("/");
  page = PAGES[p] ? p : "dashboard"; sub = s;
  document.body.classList.remove("nav-open"); $("#menuBtn").setAttribute("aria-expanded", "false");
  load(); window.scrollTo(0, 0);
}
function showLogin(msg) {
  $("#app").classList.add("hidden"); $("#login").classList.remove("hidden");
  $("#loginErr").textContent = msg || ""; $("#token").focus();
}
async function start() {
  let h;
  try { h = await (await fetch("/api/health")).json(); }
  catch { $("#login").classList.add("hidden"); $("#app").classList.remove("hidden"); $("#page").innerHTML = `<div class="card state"><p class="err">Server se connect nahi ho paya.</p><button class="btn" onclick="location.reload()">Retry</button></div>`; return; }
  $("#modeBadge").textContent = h.mode.toUpperCase(); $("#modeBadge").className = "badge b-" + h.mode;
  $("#liveBanner").classList.toggle("hidden", h.mode !== "live");
  if (h.auth_required && !localStorage.token) return showLogin();
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  if (!$("#date").value) $("#date").value = new Date(Date.now() + 5.5 * 36e5).toISOString().slice(0, 10);
  route();
}
window.addEventListener("hashchange", () => { if (!$("#app").classList.contains("hidden")) route(); });
$("#date").onchange = () => PAGES[page].date && load();
$("#loginForm").onsubmit = e => { e.preventDefault(); localStorage.token = $("#token").value.trim(); $("#token").value = ""; start(); };
$("#logout").onclick = () => { localStorage.removeItem("token"); showLogin(); };
$("#menuBtn").onclick = () => { const o = document.body.classList.toggle("nav-open"); $("#menuBtn").setAttribute("aria-expanded", o); };
$("#backdrop").onclick = () => document.body.classList.remove("nav-open");
document.addEventListener("keydown", e => { if (e.key === "Escape") document.body.classList.remove("nav-open"); });
start();
