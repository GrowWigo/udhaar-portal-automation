"""Run history (manual / scheduled / cli). Settings store me 'state:runs' key me JSON (last 30)."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from . import config, settings

KEEP = 30


def now():
    return datetime.now(ZoneInfo(config.env("TZ_NAME", "Asia/Kolkata")))


def list_runs():
    raw = settings.get_state("runs")
    return json.loads(raw) if raw else []


def record(summary, code, trigger):
    if summary.get("blocked"):
        status = "blocked"
    elif summary.get("mode") == "dry":
        status = "dry"
    else:
        status = "failed" if code else "ok"
    entry = {"ts": now().isoformat(timespec="seconds"), "trigger": trigger, "date": summary.get("run_date", ""),
             "mode": summary.get("mode", ""), "status": status, "loans": summary.get("loans_read", 0),
             "sent": 0 if status == "dry" else summary.get("sent", 0), "failed": len(summary.get("failures", [])),
             "note": ("planned %d messages" % len(summary.get("planned", [])) if status == "dry"
                      else "; ".join(summary.get("preflight_errors", []))[:300])}
    settings.set_state("runs", json.dumps([entry] + list_runs()[:KEEP - 1]))
    return entry
