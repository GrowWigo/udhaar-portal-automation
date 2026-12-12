import json
import sys
import time
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from . import config, source, preflight, settings, runs
from .alerts import send_alert
from .channels import CHANNELS
from .cleaner import clean_rows
from .rules import select_messages
from .sendlog import SendLog, open_sendlog
from .status import map_status
from .variables import build_vars, day_offset


def process(loans, run_date, cfg, templates, mode, log, allow_m=(), allow_e=()):
    """Core loop. returns stats Counter + failures list. Pure logic: testable."""
    chans = {c: CHANNELS[c](mode, templates) for c in cfg["channels"]}
    stats, failures, plan = Counter(), [], []
    for ln in loans:
        status, why = map_status(ln, cfg)
        if status == "SKIP":
            stats[f"skip:{why}"] += 1
            continue
        d = day_offset(ln, run_date)
        for mid in select_messages(status, d, cfg):
            v, _ = build_vars(ln, run_date, cfg)
            for cname, ch in chans.items():
                if not ch.valid(ln):
                    stats[f"skip_channel:{cname}:invalid"] += 1
                    continue
                if mode == "live" and ((cname != "email" and allow_m and ln.mobile not in allow_m) or
                                       (cname == "email" and allow_e and ln.email not in allow_e)):
                    stats["skip_channel:not_in_allowlist"] += 1
                    continue
                key = SendLog.make_key(run_date, ln.loan_no, mid, cname)
                plan.append((ln.loan_no, mid, cname))
                if log.already_sent(key):
                    stats["duplicate_skipped"] += 1
                    continue
                res, attempts = None, 0
                for attempts in range(1, cfg["retry"]["attempts"] + 1):
                    res = ch.send(ln, mid, v)
                    if res.ok:
                        break
                    time.sleep(cfg["retry"]["backoff_seconds"] if mode == "live" else 0)
                log.record(key, run_date=str(run_date), lead_id=ln.lead_id, loan_no=ln.loan_no,
                           message_id=mid, channel=cname, status="sent" if res.ok else "failed",
                           attempts=attempts, response=res.response, delivery_status=res.delivery_status)
                stats[f"{'sent' if res.ok else 'failed'}:{cname}:{mid}"] += 1
                if not res.ok:
                    failures.append(f"{ln.loan_no} {mid}/{cname}: {res.response}")
    return stats, failures, plan


def _execute(run_date=None, mode=None, dry_run=False):
    """Engine entry. returns (exit_code, summary dict). API aur CLI dono yahi use karte hain."""
    config.load_env()
    settings.apply()
    mode = mode or config.env("MODE", "mock")
    cfg, templates = config.load_rules(), config.load_templates()
    tz = config.env("TZ_NAME", "Asia/Kolkata")
    run_date = run_date or datetime.now(ZoneInfo(tz)).date()
    alert_mode = mode
    try:
        rows = source.read_rows(config.env("SOURCE", "csv"), config.source_env())
    except Exception as e:
        rows = []
        send_alert(f"Udhaar run {run_date}: MIS read fail: {e}", alert_mode)
    errs = preflight.run_checks(mode, cfg, templates, rows, tz)
    if errs:
        send_alert(f"Udhaar run {run_date} BLOCKED: " + "; ".join(errs), alert_mode)
        return 1, {"run_date": str(run_date), "mode": mode, "blocked": True, "preflight_errors": errs}
    loans, issues = clean_rows(rows, cfg["columns"])
    log = open_sendlog()
    eff = mode
    if dry_run:
        class _Mem(SendLog):                      # dry-run: log ya outbox ko touch nahi karta
            def __init__(s): s.rows = {}; s.path = None
            def save(s): pass
        log, eff = _Mem(), "dry"
    stats, failures, plan = process(loans, run_date, cfg, templates, "mock" if eff == "dry" else eff, log,
                                    config.csv_list(config.env("TEST_ALLOWLIST")),
                                    config.csv_list(config.env("TEST_EMAIL_ALLOWLIST")))
    log.save()
    summary = {"run_date": str(run_date), "mode": eff, "blocked": False, "loans_read": len(loans),
               "data_issues": issues, "stats": dict(stats), "failures": failures,
               "stale_mis_loans": sum("stale_mis" in l.flags for l in loans),
               "sent": sum(v for k, v in stats.items() if k.startswith("sent")),
               "planned": [list(p) for p in plan] if eff == "dry" else []}
    out = config.path(f"output/summary_{run_date}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    msg = (f"Udhaar {run_date} [{eff}]: loans={len(loans)} sent={summary['sent']} failed={len(failures)} "
           f"data_issues={len(issues)} stale_mis={summary['stale_mis_loans']}")
    print(msg)
    if eff != "dry":
        send_alert(msg + (" | FAILURES: " + "; ".join(failures[:5]) if failures else ""), alert_mode)
    return (1 if failures else 0), summary


def execute(run_date=None, mode=None, dry_run=False, trigger="manual"):
    """_execute + run history (trigger: manual | scheduled | cli)."""
    code, summary = _execute(run_date, mode, dry_run)
    try:
        runs.record(summary, code, trigger)
    except Exception as e:            # history fail hone se run nahi tootna chahiye
        print("[runs] record failed:", e)
    return code, summary


def run(run_date=None, mode=None, dry_run=False):
    return execute(run_date, mode, dry_run, trigger="cli")[0]
