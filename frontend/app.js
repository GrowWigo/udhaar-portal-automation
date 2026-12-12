const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const inr = n => "₹" + Math.round(n || 0).toLocaleString("en-IN");
let page = "dashboard", cache = {}, SET = null, stab = "general";
const titles = {dashboard:"Dashboard",loans:"Loans",sendlog:"Send Log",followup:"Follow-up Lists",run:"Run Console",settings:"Settings",alerts:"Alerts & Outbox"};
const MSG = {pre_closure:"Pre-closure",due_date:"Due date",overdue:"Overdue",cibil:"CIBIL",part_payment:"Part-payment",debt_relief:"Debt relief"};

function toast(t){const e=$("#toast");e.textContent=t;e.classList.remove("hidden");setTimeout(()=>e.classList.add("hidden"),3500)}
async function api(path, opt = {}) {
  const h = {"Authorization": "Bearer " + (localStorage.token || "")};
  if (opt.body && typeof opt.body === "string") h["Content-Type"] = "application/json";
  const r = await fetch("/api" + path, {...opt, headers: h});
  if (r.status === 401 || r.status === 503) { showLogin(r.status === 503 ? "Server par ADMIN_TOKEN set karo" : "Invalid token"); throw new Error("auth"); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}
const q = () => "date=" + $("#date").value;
const badge = s => `<span class="badge b-${esc(s)}">${esc(s)}</span>`;
function table(cols, rows, keys) {
  return `<div class="tw"><table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join("")}</tr></thead><tbody>` +
    rows.map(r => `<tr>${keys.map(k => `<td>${typeof k === "function" ? k(r) : esc(r[k])}</td>`).join("")}</tr>`).join("") +
    `</tbody></table></div>` + (rows.length ? "" : `<p class="muted">Koi data nahi</p>`);
}
function bars(obj, fmt = x => x) {
  const m = Math.max(1, ...Object.values(obj));
  return Object.entries(obj).map(([k, v]) => `<div class="hb"><span class="n">${esc(fmt(k))}</span><span class="t"><i style="width:${v/m*100}%"></i></span><b>${v}</b></div>`).join("") || `<p class="muted">—</p>`;
}

const pages = {
  async dashboard() {
    const o = await api("/overview?" + q());
    const sent = Object.entries(o.sent_today).map(([c, v]) => `${c}: ${v.sent || 0} sent / ${v.failed || 0} failed`).join("<br>") || "Aaj abhi kuch nahi bheja";
    return `<div class="grid">
      ${[["Total loans", o.total_loans], ["Planned messages", o.planned_total], ["Active outstanding", inr(o.outstanding_total)],
         ["Data issues", o.data_issues.length]].map(([l, v]) => `<div class="card kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("")}</div>
      <div class="row2">
        <div class="card"><h3>Aaj kis message ke kitne</h3>${bars(o.planned_by_message, k => MSG[k] || k)}</div>
        <div class="card"><h3>Portfolio buckets</h3>${bars(o.buckets, k => ({upcoming:"Upcoming (T-)",due_today:"Due today",overdue_1_20:"Overdue 1-20 days",overdue_20_plus:"Overdue 20+ (no automation)"}[k]))}<h3>Status</h3>${bars(o.by_status)}</div>
      </div>
      <div class="card" style="margin-top:14px"><h3>Aaj ka send status</h3><p>${sent}</p></div>`;
  },
  async loans() {
    const j = await api("/loans?" + q()); cache.loans = j.loans;
    return `<div class="bar"><input id="f" placeholder="Search name / loan / lead…" style="min-width:260px">
      <select id="fs"><option value="">All status</option><option>OPEN</option><option>PART_PAYMENT</option><option>SKIP</option></select>
      <label><input type="checkbox" id="fm"> sirf aaj message wale</label><span class="muted" id="cnt"></span></div><div id="lt"></div>`;
  },
  async sendlog() {
    return `<div class="bar"><select id="sc"><option value="">All channels</option><option>whatsapp</option><option>sms</option><option>email</option></select>
      <select id="ss"><option value="">All status</option><option>sent</option><option>failed</option></select><button class="btn sec" id="sgo">Filter</button></div><div id="st"></div>`;
  },
  async followup() {
    const j = await api("/followup?" + q()); const names = {call_list: "Call list (reachable)", call_sms_email_list: "Call + SMS + Email (delivered, not read)", tracing_list: "Tracing list (failed)"};
    return Object.entries(j.lists).map(([k, rows]) => `<div class="card" style="margin-bottom:14px"><h3>${names[k]} <span class="badge">${rows.length}</span></h3>` +
      table(["Lead", "Loan", "Message", "Result", "Mobile", "Alt", "Action"], rows, ["lead_id", "loan_no", "message", "whatsapp_result", "mobile", "alt_mobile", "action"]) + `</div>`).join("");
  },
  async run() {
    const sc = await api("/schedule");
    const stBadge = {wait: "b-warn", run: "b-warn", done: "b-sent", disabled: "b-SKIP", missed: "b-failed", gave_up: "b-failed", retry_wait: "b-warn"}[sc.state_today] || "";
    const fmt = t => t ? esc(t.replace("T", " ").slice(0, 16)) : "—";
    const last = sc.last_run ? `${fmt(sc.last_run.ts)} · ${esc(sc.last_run.trigger)} · <span class="badge b-${sc.last_run.status === "ok" ? "sent" : sc.last_run.status === "dry" ? "SKIP" : "failed"}">${esc(sc.last_run.status)}</span>` : "abhi tak koi run nahi";
    return `<div class="grid">
      <div class="card kpi"><div class="l">Schedule</div><div class="v">${sc.enabled ? esc(sc.time) : "OFF"}</div><div class="muted">${esc(sc.timezone)} · mode ${esc(sc.mode)}</div></div>
      <div class="card kpi"><div class="l">Next scheduled run</div><div class="v" style="font-size:18px">${sc.enabled ? fmt(sc.next_run) : "—"}</div><span class="badge ${stBadge}">aaj: ${esc(sc.state_today)}</span></div>
      <div class="card kpi"><div class="l">Last run</div><div style="margin-top:8px">${last}</div></div></div>
      <div class="card"><h3>Manual trigger</h3><p class="muted">Upar ki date (selected date) ke liye abhi run karo. Dry-run kuch nahi bhejta. Dobara run karne par sirf failed/naye messages jaate hain (duplicate guard).
        Schedule on/off aur time: <a href="#" id="gosched">Settings → Schedule</a>.</p>
      <div class="bar"><label><input type="checkbox" id="dry" checked> Dry-run</label><button class="btn" id="go">Run now</button></div>
      <pre id="out">Result yahan dikhega…</pre></div>
      <div class="card" style="margin-top:14px"><h3>Run history</h3>${table(["Time", "Trigger", "For date", "Mode", "Status", "Loans", "Sent", "Failed", "Note"], sc.history,
        [r => esc(r.ts.replace("T", " ").slice(0, 16)), "trigger", "date", "mode", r => badge(r.status === "ok" ? "sent" : r.status === "dry" ? "SKIP" : "failed") + " " + esc(r.status), "loans", "sent", "failed", "note"])}</div>
      <div class="card" style="margin-top:14px"><h3>MIS upload (CSV)</h3><div class="bar"><input type="file" id="mis" accept=".csv"><button class="btn sec" id="up">Upload</button></div></div>`;
  },
  async settings() { SET = await api("/settings"); return `<div id="warns"></div><div class="tabs" id="stabs"></div><div class="card" id="spanel"></div>`; },
  async alerts() {
    const j = await api("/alerts");
    return `<div class="card"><h3>Alerts</h3><pre>${esc(j.alerts.join("\n") || "—")}</pre></div>
      <div class="card" style="margin-top:14px"><h3>Mock outbox (latest)</h3>${table(["Time", "Channel", "Message", "Loan", "Payload"], j.outbox, ["ts", "channel", "message_id", "loan_no", r => esc(JSON.stringify(r.payload)).slice(0, 140)])}</div>`;
  }
};

const hooks = {
  loans() {
    const draw = () => {
      const t = $("#f").value.toLowerCase(), s = $("#fs").value, m = $("#fm").checked;
      const rows = cache.loans.filter(l => (!s || l.status === s) && (!m || l.messages.length) &&
        (!t || (l.name + l.loan_no + l.lead_id).toLowerCase().includes(t)));
      $("#cnt").textContent = rows.length + " loans";
      $("#lt").innerHTML = table(["Lead", "Loan", "Name", "Due", "Day", "Status", "Repay", "Outstanding", "Messages today", "Flags"], rows.slice(0, 400),
        ["lead_id", "loan_no", "name", "repayment_date", "day_label", l => badge(l.status) + (l.skip_reason ? ` <span class="muted">${esc(l.skip_reason)}</span>` : ""),
         l => inr(l.repay_amount), l => inr(l.total_outstanding), l => l.messages.map(x => MSG[x]).join(", "), l => l.flags.map(f => `<span class="badge b-warn">${esc(f)}</span>`).join(" ")]);
    };
    ["#f", "#fs", "#fm"].forEach(s => $(s).addEventListener("input", draw)); draw();
  },
  sendlog() {
    const go = async () => {
      const rows = await api(`/sendlog?${q()}&channel=${$("#sc").value}&status=${$("#ss").value}`);
      $("#st").innerHTML = table(["Time", "Loan", "Message", "Channel", "Status", "Delivery", "Tries", "Response"], rows,
        ["ts", "loan_no", "message_id", "channel", r => badge(r.status), "delivery_status", "attempts", "response"]);
    };
    $("#sgo").onclick = go; go();
  },
  run() {
    $("#gosched").onclick = e => { e.preventDefault(); page = "settings"; stab = "schedule"; load(); };
    $("#go").onclick = async () => {
      const dry = $("#dry").checked;
      if (!dry && !confirm("LIVE run: real messages jayenge (mode ke hisaab se). Continue?")) return;
      $("#go").disabled = true; $("#out").textContent = "Running…";
      try { const j = await api("/run", {method: "POST", body: JSON.stringify({date: $("#date").value, dry_run: dry})});
        delete j.planned; $("#out").textContent = JSON.stringify(j, null, 2); toast(j.blocked ? "Run BLOCKED – preflight fail" : "Run complete"); setTimeout(load, 1500); }
      catch (e) { $("#out").textContent = e.message; } $("#go").disabled = false;
    };
    $("#up").onclick = async () => {
      const f = $("#mis").files[0]; if (!f) return toast("File chuno");
      const fd = new FormData(); fd.append("file", f);
      const r = await fetch("/api/mis/upload", {method: "POST", body: fd, headers: {Authorization: "Bearer " + (localStorage.token || "")}});
      const j = await r.json(); toast(r.ok ? j.rows + " rows upload hue" : j.detail);
    };
  },
  settings() { drawSettings(); }
};

const YAML_TABS = {rules: "Rules (cadence, finance %, status)", templates: "Templates (WhatsApp / SMS / Email)"};
function fieldHtml(f) {
  const id = "f-" + f.key, src = `<span class="badge ${f.source === "ui" ? "b-sent" : ""}" title="value kahan se aa rahi hai">${f.source}</span>`;
  let input;
  if (f.type === "select") input = `<select id="${id}">${f.options.map(o => `<option ${o === f.value ? "selected" : ""}>${o}</option>`).join("")}</select>`;
  else if (f.type === "multi") { const cur = (f.value || f.options.join(",")).split(",").map(x => x.trim());
    input = `<div class="ck">${f.options.map(o => `<label><input type="checkbox" data-multi="${f.key}" value="${o}" ${cur.includes(o) ? "checked" : ""}> ${o}</label>`).join("")}</div>`; }
  else if (f.secret) input = `<input id="${id}" type="password" autocomplete="new-password" placeholder="${f.is_set ? esc(f.masked) + " (badalne ke liye naya daalo)" : "not set"}">`;
  else input = `<input id="${id}" type="${f.type === "number" ? "number" : "text"}" value="${esc(f.value)}">`;
  return `<div class="fld"><label>${esc(f.label)} ${src}</label>${input}${f.help ? `<small class="muted">${esc(f.help)}</small>` : ""}</div>`;
}
function collect(g) {
  const v = {};
  g.fields.forEach(f => {
    if (f.type === "multi") v[f.key] = [...document.querySelectorAll(`[data-multi="${f.key}"]:checked`)].map(x => x.value).join(",");
    else v[f.key] = $("#f-" + f.key).value;
  });
  return v;
}
async function drawSettings() {
  $("#warns").innerHTML = SET.warnings.map(w => `<div class="warn">${esc(w)}</div>`).join("") +
    `<p class="muted">Settings store: <b>${SET.backend}</b></p>`;
  const tabs = [...SET.groups.map(g => [g.id, g.title]), ...Object.keys(YAML_TABS).map(k => [k, k[0].toUpperCase() + k.slice(1)])];
  $("#stabs").innerHTML = tabs.map(([id, t]) => `<a data-t="${id}" class="${id === stab ? "on" : ""}">${t}</a>`).join("");
  document.querySelectorAll("#stabs a").forEach(a => a.onclick = () => { stab = a.dataset.t; drawSettings(); });
  const g = SET.groups.find(x => x.id === stab), p = $("#spanel");
  if (g) {
    p.innerHTML = `<h3>${esc(g.title)}</h3>${g.fields.map(fieldHtml).join("")}
      ${["whatsapp", "sms", "email"].includes(g.id) ? `<div class="fld"><label>Test send (pehle Save karo)</label>
        <input type="text" id="ttest" placeholder="${g.id === "email" ? "test email address" : "10-digit test mobile"}">
        ${g.id === "whatsapp" ? `<input type="text" id="tcamp" placeholder="AiSensy approved campaign name">` : ""}
        <div><button class="btn sec" id="tsend">Send test ${esc(g.id)}</button></div><small class="muted">Saved credentials se REAL test message jaata hai.</small></div>` : ""}
      <div class="bar"><button class="btn" id="ssave">Save ${esc(g.title)}</button>${g.id === "mis" ? `<button class="btn sec" id="stest">Test MIS connection</button>` : ""}</div><pre id="sout" class="hidden"></pre>`;
    $("#ssave").onclick = async () => {
      try { await api("/settings", {method: "PUT", body: JSON.stringify({values: collect(g)})}); toast(g.title + " saved"); SET = await api("/settings"); drawSettings(); }
      catch (e) { toast("Error: " + e.message); }
    };
    if ($("#tsend")) $("#tsend").onclick = async () => {
      $("#sout").classList.remove("hidden"); $("#sout").textContent = "Sending…";
      try { $("#sout").textContent = JSON.stringify(await api("/settings/test-channel", {method: "POST", body: JSON.stringify({channel: g.id, to: $("#ttest").value, campaign: $("#tcamp") ? $("#tcamp").value : ""})}), null, 2); }
      catch (e) { $("#sout").textContent = e.message; }
    };
    if (g.id === "mis") $("#stest").onclick = async () => {
      $("#sout").classList.remove("hidden"); $("#sout").textContent = "Testing… (pehle Save karo)";
      try { $("#sout").textContent = JSON.stringify(await api("/settings/test-mis", {method: "POST"}), null, 2); } catch (e) { $("#sout").textContent = e.message; }
    };
  } else {
    const j = await api("/config/" + stab);
    p.innerHTML = `<h3>${YAML_TABS[stab]}</h3><textarea id="yaml">${esc(j.yaml)}</textarea>
      <div class="bar" style="margin-top:8px"><button class="btn" id="ysave">Save</button><button class="btn sec" id="yreset">Reset to default</button>
      <span class="muted">${SET.yaml_overridden.includes(stab + ".yaml") ? "Custom version active" : "Default (repo) version"} · validate hokar save hota hai</span></div>`;
    $("#ysave").onclick = async () => { try { await api("/config/" + stab, {method: "PUT", body: JSON.stringify({yaml: $("#yaml").value})}); toast(stab + " saved"); SET = await api("/settings"); drawSettings(); } catch (e) { toast("Error: " + e.message); } };
    $("#yreset").onclick = async () => { if (!confirm("Default version par wapas jaana hai?")) return; await api("/config/" + stab, {method: "DELETE"}); toast("Reset"); SET = await api("/settings"); drawSettings(); };
  }
}

async function load() {
  $("#title").textContent = titles[page];
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.dataset.p === page));
  $("#page").innerHTML = `<p class="muted">Loading…</p>`;
  try { $("#page").innerHTML = await pages[page](); hooks[page] && hooks[page](); }
  catch (e) { if (e.message !== "auth") $("#page").innerHTML = `<p class="err">${esc(e.message)}</p>`; }
}
function showLogin(msg) { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); $("#loginErr").textContent = msg || ""; }
async function start() {
  const h = await (await fetch("/api/health")).json();
  $("#modeBadge").textContent = h.mode.toUpperCase(); $("#modeBadge").className = "badge b-" + h.mode;
  if (h.auth_required && !localStorage.token) return showLogin();
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  $("#date").value ||= new Date(Date.now() + 5.5 * 36e5).toISOString().slice(0, 10);
  load();
}
document.querySelectorAll("nav a").forEach(a => a.onclick = () => { page = a.dataset.p; load(); });
$("#date").onchange = load;
$("#loginBtn").onclick = () => { localStorage.token = $("#token").value; start(); };
$("#logout").onclick = () => { localStorage.removeItem("token"); showLogin(); };
start();
