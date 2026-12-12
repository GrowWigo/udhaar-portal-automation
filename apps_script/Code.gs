/**
 * Udhaar Portal – Apps Script web app (MIS read + send-log + settings store)
 *
 * SETUP (MIS wali Google Sheet me):
 *  1. Extensions → Apps Script → is file ka poora code paste karo → Save.
 *  2. Project Settings → Script Properties → Add: API_TOKEN = <lamba random secret>
 *  3. Deploy → New deployment → type "Web app"
 *       Execute as: Me   |   Who has access: Anyone   (token ke bina kuch nahi milta)
 *  4. Web app URL (…/exec) aur API_TOKEN ko tool ke Settings → MIS Source me daalo.
 *
 * Sheet me do tabs apne aap ban jaate hain: "send_log" aur "settings".
 * ⚠ "settings" tab me API keys save hoti hain: is Sheet ko sirf trusted logon ke saath share karo.
 */
const SENDLOG_TAB = 'send_log';
const SETTINGS_TAB = 'settings';
const SENDLOG_COLS = ['key', 'run_date', 'lead_id', 'loan_no', 'message_id', 'channel', 'status',
                      'attempts', 'response', 'delivery_status', 'ts'];

function doGet() {
  return out({ ok: true, service: 'udhaar-portal-apps-script' });
}

function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    const req = JSON.parse(e.postData.contents);
    const token = PropertiesService.getScriptProperties().getProperty('API_TOKEN');
    if (!token || req.token !== token) return out({ ok: false, error: 'unauthorized' });
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    lock.waitLock(20000);
    switch (req.action) {
      case 'ping':
        return out({ ok: true, sheets: ss.getSheets().map(function (s) { return s.getName(); }) });
      case 'mis':
        return out({ ok: true, rows: readRows(misSheet(ss, req.tab)) });
      case 'sendlog_get':
        return out({ ok: true, rows: readRows(tab(ss, SENDLOG_TAB, SENDLOG_COLS)) });
      case 'sendlog_upsert':
        return out({ ok: true, written: upsert(tab(ss, SENDLOG_TAB, SENDLOG_COLS), req.rows || []) });
      case 'settings_get':
        return out({ ok: true, settings: getSettings(tab(ss, SETTINGS_TAB, ['key', 'value'])) });
      case 'settings_set':
        return out({ ok: true, n: setSettings(tab(ss, SETTINGS_TAB, ['key', 'value']), req.settings || {}) });
      default:
        return out({ ok: false, error: 'unknown action: ' + req.action });
    }
  } catch (err) {
    return out({ ok: false, error: String(err) });
  } finally {
    try { lock.releaseLock(); } catch (x) {}
  }
}

function out(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function misSheet(ss, name) {
  const sh = name ? ss.getSheetByName(name) : ss.getSheets()[0];
  if (!sh) throw new Error('MIS tab nahi mila: ' + name);
  return sh;
}

function tab(ss, name, header) {
  let sh = ss.getSheetByName(name);
  if (!sh) {
    sh = ss.insertSheet(name);
    sh.getRange(1, 1, 1, header.length).setValues([header]);
    sh.getRange(1, 1, 1, header.length).setFontWeight('bold');
  }
  return sh;
}

// Locale-independent: Date -> dd-MM-yyyy, number -> plain string (mobile/amount jaise sheet me hain)
function cellText(v) {
  if (Object.prototype.toString.call(v) === '[object Date]') {
    return Utilities.formatDate(v, Session.getScriptTimeZone(), 'dd-MM-yyyy');
  }
  return v === null || v === undefined ? '' : String(v);
}

function readRows(sh) {
  const vals = sh.getDataRange().getValues();
  if (vals.length < 2) return [];
  const head = vals[0].map(cellText);
  const rows = [];
  for (let i = 1; i < vals.length; i++) {
    const line = vals[i].map(cellText);
    if (line.join('') === '') continue;
    const o = {};
    for (let c = 0; c < head.length; c++) if (head[c] !== '') o[head[c]] = line[c];
    rows.push(o);
  }
  return rows;
}

function upsert(sh, rows) {
  const head = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
  const keyCol = head.indexOf('key');
  const last = sh.getLastRow();
  const existing = {};
  if (last > 1) {
    sh.getRange(2, keyCol + 1, last - 1, 1).getValues().forEach(function (r, i) { existing[r[0]] = i + 2; });
  }
  const appendRows = [];
  rows.forEach(function (o) {
    const line = head.map(function (h) { return o[h] === undefined ? '' : String(o[h]); });
    if (existing[o.key]) sh.getRange(existing[o.key], 1, 1, head.length).setNumberFormat('@').setValues([line]);
    else appendRows.push(line);
  });
  if (appendRows.length) {
    sh.getRange(sh.getLastRow() + 1, 1, appendRows.length, head.length).setNumberFormat('@').setValues(appendRows);
  }
  return rows.length;
}

function getSettings(sh) {
  const o = {};
  readRows(sh).forEach(function (r) { if (r.key) o[r.key] = r.value; });
  return o;
}

function setSettings(sh, obj) {
  const keys = Object.keys(obj);
  sh.getRange(2, 1, Math.max(sh.getMaxRows() - 1, 1), 2).clearContent();
  if (keys.length) {
    sh.getRange(2, 1, keys.length, 2).setNumberFormat('@')
      .setValues(keys.map(function (k) { return [k, String(obj[k])]; }));
  }
  return keys.length;
}
