"""Run se pehle checks. Koi fail -> run nahi chalega, alert jaayega."""
from datetime import datetime
from zoneinfo import ZoneInfo
from . import config
from .cleaner import map_headers
from .channels import CHANNELS

REQUIRED = ["lead_id", "loan_no", "name", "mobile", "email", "loan_amount", "repay_amount",
            "repayment_date", "status", "received"]


def run_checks(mode, cfg, templates, rows, tz):
    errs = []
    if not rows:
        errs.append("MIS khali / padhi nahi gayi")
    else:
        hm = map_headers(rows[0].keys(), cfg["columns"])
        errs += [f"MIS column missing: {c}" for c in REQUIRED if c not in hm]
    for m in cfg["messages"]:
        for ch in cfg["channels"]:
            if ch not in templates.get(m["id"], {}):
                errs.append(f"template missing: {m['id']}/{ch}")
    uses_gs = config.env("SOURCE", "csv") == "gsheet" or config.env("SEND_LOG_BACKEND", "csv") == "gsheet"
    uses_as = "appscript" in (config.env("SOURCE", "csv"), config.env("SEND_LOG_BACKEND", "csv"))
    if mode == "live" and uses_as:
        errs += [f"env missing: {k}" for k in ("APPSCRIPT_URL", "APPSCRIPT_TOKEN") if not config.env(k)]
    if mode == "live" and uses_gs:
        from . import gsheets
        if not config.env("GSHEET_ID"):
            errs.append("env missing: GSHEET_ID")
        if not gsheets.credentials_present():
            errs.append("Google service account credentials missing")
    if mode == "live" and config.env("SEND_LOG_BACKEND", "csv") == "csv" and (
            config.env("VERCEL") or config.env("GITHUB_ACTIONS")):
        errs.append("send log persist nahi hoga (ephemeral host): SEND_LOG_BACKEND=gsheet set karo")
    if mode == "live":
        for ch in cfg["channels"]:
            for k in CHANNELS[ch](mode, templates).required_env():
                if not config.env(k):
                    errs.append(f"env missing: {k}")
        h = datetime.now(ZoneInfo(tz)).hour
        lo, hi = int(config.env("WINDOW_START_HOUR", "8")), int(config.env("WINDOW_END_HOUR", "19"))
        if not lo <= h < hi:
            errs.append(f"time window ke bahar ({h}h IST; allowed {lo}-{hi})")
    return errs
