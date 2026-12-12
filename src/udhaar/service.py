"""Read-only/management helpers jo API use karti hai."""
import csv
import json
import shutil
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml
from . import config, source, followup, settings
from .cleaner import clean_rows, map_headers
from .rules import select_messages
from .sendlog import SendLog, open_sendlog
from .status import map_status
from .variables import build_vars, day_offset


def today():
    config.load_env()
    return datetime.now(ZoneInfo(config.env("TZ_NAME", "Asia/Kolkata"))).date()


def _rows():
    return source.read_rows(config.env("SOURCE", "csv"), config.source_env())


def _log():
    return open_sendlog()


def loans_view(run_date):
    cfg = config.load_rules()
    loans, issues = clean_rows(_rows(), cfg["columns"])
    out = []
    for l in loans:
        st, why = map_status(l, cfg)
        d = day_offset(l, run_date)
        v, raw = build_vars(l, run_date, cfg)
        out.append({"lead_id": l.lead_id, "loan_no": l.loan_no, "name": l.name, "mobile": l.mobile,
                    "email": l.email, "repayment_date": v["repayment_date"], "day": d,
                    "day_label": f"T{d:+d}" if d else "T", "status": st, "status_raw": l.status_raw,
                    "skip_reason": why, "repay_amount": l.repay_amount, "received": l.received,
                    "total_outstanding": raw["total_outstanding"], "penalty": raw["penalty"],
                    "messages": select_messages(st, d, cfg) if st != "SKIP" else [], "flags": l.flags})
    return out, issues


def overview(run_date):
    loans, issues = loans_view(run_date)
    by_msg, by_status, buckets = {}, {}, {"upcoming": 0, "due_today": 0, "overdue_1_20": 0, "overdue_20_plus": 0}
    for l in loans:
        by_status[l["status"]] = by_status.get(l["status"], 0) + 1
        for m in l["messages"]:
            by_msg[m] = by_msg.get(m, 0) + 1
        if l["status"] == "SKIP":
            continue
        d = l["day"]
        k = "upcoming" if d < 0 else "due_today" if d == 0 else "overdue_1_20" if d <= 20 else "overdue_20_plus"
        buckets[k] += 1
    log = _log().for_date(run_date)
    chan = {}
    for r in log:
        c = chan.setdefault(r["channel"], {"sent": 0, "failed": 0})
        c[r["status"]] = c.get(r["status"], 0) + 1
    return {"run_date": str(run_date), "mode": config.env("MODE", "mock"), "total_loans": len(loans),
            "by_status": by_status, "buckets": buckets, "planned_by_message": by_msg,
            "planned_total": sum(by_msg.values()), "sent_today": chan, "data_issues": issues,
            "outstanding_total": round(sum(l["total_outstanding"] for l in loans if l["status"] != "SKIP"))}


def sendlog_view(run_date=None, channel=None, status=None, limit=500):
    rows = list(_log().rows.values())
    if run_date:
        rows = [r for r in rows if r["run_date"] == str(run_date)]
    if channel:
        rows = [r for r in rows if r["channel"] == channel]
    if status:
        rows = [r for r in rows if r["status"] == status]
    rows.sort(key=lambda r: r["ts"], reverse=True)
    return rows[:limit]


def followup_view(run_date):
    cfg = config.load_rules()
    loans, _ = clean_rows(_rows(), cfg["columns"])
    counts = followup.build(_log(), run_date, {l.loan_no: l for l in loans})
    d = config.path(f"output/followup_{run_date}")
    lists = {}
    for name in counts:
        with (d / f"{name}.csv").open(encoding="utf-8", newline="") as f:
            lists[name] = list(csv.DictReader(f))
    return {"counts": counts, "lists": lists}


def alerts_view(n=100):
    p = config.path("output/alerts.log")
    return p.read_text(encoding="utf-8").splitlines()[-n:][::-1] if p.exists() else []


def outbox_view(n=100):
    p = config.path("output/outbox.jsonl")
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()[-n:]][::-1]


FILES = {"rules": "rules.yaml", "templates": "templates.yaml"}


def get_config(name):
    return config.yaml_text(FILES[name])


def save_config(name, text):
    """YAML validate + consistency check, phir settings store me save (host-independent)."""
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("YAML dict hona chahiye")
    rules = data if name == "rules" else config.load_rules()
    tpl = data if name == "templates" else config.load_templates()
    for m in rules["messages"]:
        for k in ("id", "statuses", "days"):
            if k not in m:
                raise ValueError(f"message me '{k}' missing: {m}")
        for ch in rules["channels"]:
            if ch not in tpl.get(m["id"], {}):
                raise ValueError(f"template missing: {m['id']}/{ch}")
    settings.set_yaml(FILES[name], text)


def reset_config(name):
    settings.reset_yaml(FILES[name])


def test_mis():
    rows = _rows()
    cfg = config.load_rules()
    hm = map_headers(rows[0].keys(), cfg["columns"]) if rows else {}
    loans, issues = clean_rows(rows, cfg["columns"])
    return {"rows": len(rows), "loans_ok": len(loans), "issues": issues[:10],
            "columns_found": hm, "columns_missing": [c for c in cfg["columns"] if c not in hm and c != "alt_mobile"]}


def test_channel(channel, to, campaign=""):
    """Saved credentials se ek REAL test message bhejta hai (user ne recipient diya hai; MODE ignore)."""
    from .channels import CHANNELS
    from .cleaner import clean_email, clean_mobile
    from .models import Loan
    if channel not in CHANNELS:
        raise ValueError("channel whatsapp/sms/email me se")
    ch = CHANNELS[channel]("live", config.load_templates())
    missing = [k for k in ch.required_env() if not config.env(k)]
    if missing:
        raise ValueError("pehle settings save karo: " + ", ".join(missing))
    mobile, mail = clean_mobile(to), clean_email(to)
    if channel == "email":
        if not mail:
            raise ValueError("valid email daalo")
        payload = {"to": mail, "subject": "Udhaar Portal – test email", "body": "Ye ek test message hai. Email integration chal raha hai."}
    else:
        if not mobile:
            raise ValueError("valid 10-digit mobile daalo")
        if channel == "sms":
            payload = {"mobile": mobile, "text": "Udhaar Portal test message. SMS integration chal raha hai."}
        else:
            if not campaign:
                raise ValueError("AiSensy campaign name daalo (approved campaign)")
            payload = {"campaignName": campaign, "templateParams": [], "destination": "91" + mobile}
    res = ch.send_live(Loan(row_no=0, loan_no="TEST", mobile=mobile, email=mail), payload)
    return {"ok": res.ok, "response": res.response}


def save_mis(content: bytes):
    if config.env("SOURCE", "csv") != "csv":
        raise ValueError("Upload sirf SOURCE=csv me")
    text = content.decode("utf-8-sig")
    rows = list(csv.DictReader(text.splitlines()))
    clean_rows(rows, config.load_rules()["columns"])          # parse check
    dst = config.path(config.env("MIS_PATH", "data/mis_dummy.csv"))
    shutil.copy(dst, dst.with_suffix(".csv.bak")) if dst.exists() else None
    dst.write_bytes(content)
    return len(rows)
