"""Tool settings: schema, persistent store (file / Apps Script sheet) aur runtime overlay.

UI se save ki hui values env vars ko override karti hain (config.env). Secrets API me masked jaate hain.
"""
import json
import os
import time
from pathlib import Path
from . import config

MODES = ["mock", "live"]
CHANNELS = ["whatsapp", "sms", "email"]


def F(key, label, type="text", options=None, secret=False, help="", default=""):
    return {"key": key, "label": label, "type": type, "options": options or [], "secret": secret,
            "help": help, "default": default}


SCHEMA = [
    {"id": "general", "title": "General", "fields": [
        F("MODE", "Mode", "select", MODES, help="mock = koi real message nahi jaata. live = real send.", default="mock"),
        F("CHANNELS_ENABLED", "Active channels", "multi", CHANNELS, help="Jo channel band karna ho uska tick hatao."),
        F("TZ_NAME", "Timezone", default="Asia/Kolkata"),
        F("WINDOW_START_HOUR", "Send window start (hour)", "number", default="8"),
        F("WINDOW_END_HOUR", "Send window end (hour)", "number", default="19"),
        F("TEST_ALLOWLIST", "Test allowlist – mobiles", help="Live me sirf ye numbers (comma separated). Khali = sabko. Testing me apna number daalo."),
        F("TEST_EMAIL_ALLOWLIST", "Test allowlist – emails", help="Live me sirf ye emails. Khali = sabko."),
    ]},
    {"id": "mis", "title": "MIS Source", "fields": [
        F("SOURCE", "MIS source", "select", ["appscript", "csv", "xlsx", "gsheet"], default="csv",
          help="appscript = Google Sheet, Apps Script web app ke through (recommended)."),
        F("APPSCRIPT_URL", "Apps Script web app URL", help="Deploy → Web app → URL (…/exec)"),
        F("APPSCRIPT_TOKEN", "Apps Script API token", secret=True, help="Script Property API_TOKEN wali value."),
        F("APPSCRIPT_MIS_TAB", "MIS tab name", help="Sheet ka tab jisme MIS data hai. Khali = pehla tab."),
        F("SEND_LOG_BACKEND", "Send-log storage", "select", ["csv", "appscript", "gsheet"], default="csv",
          help="Vercel/GitHub Actions/production par appscript use karo (csv persist nahi hota)."),
        F("MIS_PATH", "CSV/XLSX path (csv/xlsx source)", default="data/mis_dummy.csv"),
        F("GSHEET_ID", "Google Sheet ID (gsheet source)"),
        F("GSHEET_TAB", "Google Sheet tab (gsheet source)", default="Sheet1"),
    ]},
    {"id": "schedule", "title": "Schedule", "fields": [
        F("SCHEDULE_ENABLED", "Daily auto-run", "select", ["on", "off"], default="on",
          help="off = sirf manual run. Scheduler (scheduler.py / `run.py tick`) isi setting ko padhta hai."),
        F("SCHEDULE_TIME", "Run time (HH:MM, IST)", default="08:30",
          help="Send window (General tab) ke andar rakho, jaise 08:30. Late hone par bhi window ke andar chalega."),
    ]},
    {"id": "whatsapp", "title": "WhatsApp (AiSensy)", "fields": [
        F("AISENSY_API_KEY", "AiSensy API key", secret=True),
        F("AISENSY_USER_NAME", "AiSensy user name", default="Udhaar Portal"),
        F("AISENSY_URL", "AiSensy API URL", default="https://backend.aisensy.com/campaign/t1/api/v2"),
    ]},
    {"id": "sms", "title": "SMS (PRPSMS)", "fields": [
        F("PRPSMS_URL", "PRPSMS API URL"),
        F("PRPSMS_API_KEY", "PRPSMS API key", secret=True),
        F("PRPSMS_SENDER_ID", "Sender ID"),
        F("PRPSMS_ENTITY_ID", "DLT Entity ID"),
    ]},
    {"id": "email", "title": "Email (SMTP)", "fields": [
        F("SMTP_HOST", "SMTP host"),
        F("SMTP_PORT", "SMTP port", "number", default="587"),
        F("SMTP_USER", "SMTP user"),
        F("SMTP_PASSWORD", "SMTP password", secret=True),
        F("EMAIL_FROM", "From address", default="Udhaar Portal <noreply@example.com>"),
    ]},
    {"id": "alerts", "title": "Alerts", "fields": [
        F("ALERT_WHATSAPP_NUMBER", "Alert WhatsApp number", help="Failure/summary alerts is number par jaate hain (10 digit)."),
        F("ALERT_AISENSY_CAMPAIGN", "Alert AiSensy campaign", default="ops_alert"),
    ]},
]
FIELDS = {f["key"]: f for g in SCHEMA for f in g["fields"]}
YAML_PREFIX = "yaml:"


# ---------------- stores ----------------
class FileStore:
    name = "file"

    @property
    def path(self):
        return config.path(os.getenv("SETTINGS_PATH", "data/settings.json"))

    def load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(self.path, 0o600)           # secrets hain: sirf owner padh sake
        except OSError:
            pass


class AppScriptStore:
    name = "appscript"

    def load(self):
        from . import appscript
        return appscript.call("settings_get").get("settings", {})

    def save(self, data):
        from . import appscript
        appscript.call("settings_set", settings=data)


def store():
    return AppScriptStore() if os.getenv("SETTINGS_BACKEND", "file") == "appscript" else FileStore()


_cache = {"t": 0.0, "data": {}}


def apply(force=False):
    """Store se overlay load karke config me lagata hai (appscript store 30s cache)."""
    s = store()
    if s.name == "appscript" and not force and time.time() - _cache["t"] < 30 and _cache["t"]:
        config.set_overlay(_cache["data"])
        return
    try:
        data = s.load()
        _cache.update(t=time.time(), data=data)
    except Exception as e:                      # store down: purana overlay chalao, run na toote
        print("[settings] load failed:", e)
        data = _cache["data"]
    config.set_overlay(data)


# ---------------- view / update ----------------
def _mask(v):
    return "••••" + v[-4:] if len(v) > 4 else "••••"


def view():
    st = store()
    overlay = config.overlay()
    groups = []
    for g in SCHEMA:
        fields = []
        for f in g["fields"]:
            ui = str(overlay.get(f["key"], "") or "")
            envv = os.getenv(f["key"], "")
            val = ui or envv or f["default"]
            src = "ui" if ui else "env" if envv else "default"
            d = {k: f[k] for k in ("key", "label", "type", "options", "secret", "help")}
            d.update(source=src, is_set=bool(ui or envv),
                     value="" if f["secret"] else val, masked=_mask(ui or envv) if f["secret"] and (ui or envv) else "")
            fields.append(d)
        groups.append({"id": g["id"], "title": g["title"], "fields": fields})
    warnings = []
    if st.name == "file" and (os.getenv("VERCEL") or os.getenv("GITHUB_ACTIONS")):
        warnings.append("Is host par file store persist nahi hota. SETTINGS_BACKEND=appscript set karo (env var) "
                        "taaki settings Google Sheet me save hon.")
    if overlay.get("MODE") == "live" or config.env("MODE") == "live":
        warnings.append("MODE = live: real messages jayenge. Pehle Test allowlist me apna number daalo.")
    return {"backend": st.name, "groups": groups, "warnings": warnings,
            "yaml_overridden": [k[len(YAML_PREFIX):] for k in overlay if k.startswith(YAML_PREFIX)]}


def _validate(key, value):
    f = FIELDS.get(key)
    if not f:
        raise ValueError(f"unknown setting: {key}")
    v = str(value).strip()
    if f["type"] == "select" and v not in f["options"]:
        raise ValueError(f"{key}: {f['options']} me se chuno")
    if key == "MODE" and v == "live" and not os.getenv("ADMIN_TOKEN"):
        raise ValueError("MODE=live ke liye server par ADMIN_TOKEN env var set karo (warna dashboard lock ho jaata hai)")
    if f["type"] == "multi":
        bad = [x for x in config.csv_list(v) if x not in f["options"]]
        if bad or not config.csv_list(v):
            raise ValueError(f"{key}: valid channels chuno {f['options']}")
    if f["type"] == "number" and not v.isdigit():
        raise ValueError(f"{key}: number chahiye")
    if key in ("WINDOW_START_HOUR", "WINDOW_END_HOUR") and not 0 <= int(v) <= 24:
        raise ValueError(f"{key}: 0-24")
    if key == "SCHEDULE_TIME":
        import re
        m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", v)
        if not m:
            raise ValueError("SCHEDULE_TIME: HH:MM format (jaise 08:30)")
        lo, hi = int(config.env("WINDOW_START_HOUR", "8")), int(config.env("WINDOW_END_HOUR", "19"))
        if not lo <= int(m.group(1)) < hi:
            raise ValueError(f"SCHEDULE_TIME send window ({lo}:00-{hi}:00) ke andar hona chahiye")
        v = f"{int(m.group(1)):02d}:{m.group(2)}"
    if key == "TZ_NAME":
        from zoneinfo import ZoneInfo
        ZoneInfo(v)
    if key.endswith("_URL") and v and not v.startswith("https://"):
        raise ValueError(f"{key}: https:// URL chahiye")
    return v


def update(values, clear=()):
    data = dict(store().load())
    for k, v in values.items():
        f = FIELDS.get(k)
        if f is None:
            raise ValueError(f"unknown setting: {k}")
        if f["secret"] and (v is None or str(v).strip() == ""):
            continue                              # secret khali = purani value rakho
        if v is None or str(v).strip() == "":
            data.pop(k, None)
            continue
        data[k] = _validate(k, v)
    for k in clear:
        data.pop(k, None)
    store().save(data)
    apply(force=True)


def set_yaml(name, text):
    data = dict(store().load())
    data[YAML_PREFIX + name] = text
    store().save(data)
    apply(force=True)


def reset_yaml(name):
    data = dict(store().load())
    data.pop(YAML_PREFIX + name, None)
    store().save(data)
    apply(force=True)


# ---------------- internal state (run history etc.) ----------------
def get_state(name):
    return store().load().get("state:" + name, "")


def set_state(name, value):
    data = dict(store().load())
    data["state:" + name] = value
    store().save(data)
