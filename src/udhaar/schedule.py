"""Daily schedule logic. `tick()` ko kahin se bhi baar-baar bulao (scheduler.py loop, cron, GitHub Actions):
wahi decide karta hai ki abhi run karna hai ya nahi. Isse restart / late cron par bhi run miss nahi hota."""
from datetime import datetime, timedelta
from . import config, runner, runs, settings
from .alerts import send_alert

MAX_ATTEMPTS = 4          # ek din me scheduled attempts (blocked hone par)
RETRY_MINUTES = 15


def conf():
    hh, mm = (int(x) for x in config.env("SCHEDULE_TIME", "08:30").split(":"))
    return config.env("SCHEDULE_ENABLED", "on") == "on", hh, mm


def _today_scheduled(history, today):
    return [r for r in history if r["trigger"] == "scheduled" and r["date"] == str(today) and r["status"] != "dry"]


def decide(now, history):
    """returns: disabled | wait | run | done | retry_wait | gave_up | missed"""
    enabled, hh, mm = conf()
    if not enabled:
        return "disabled"
    if (now.hour, now.minute) < (hh, mm):
        return "wait"
    today = _today_scheduled(history, now.date())
    if any(r["status"] in ("ok", "failed") for r in today):
        return "done"
    if now.hour >= int(config.env("WINDOW_END_HOUR", "19")):
        return "missed"
    if len(today) >= MAX_ATTEMPTS:
        return "gave_up"
    if today and now - datetime.fromisoformat(today[0]["ts"]) < timedelta(minutes=RETRY_MINUTES):
        return "retry_wait"
    return "run"


def next_run(now, history):
    enabled, hh, mm = conf()
    if not enabled:
        return None
    slot = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    finished = any(r["status"] in ("ok", "failed") for r in _today_scheduled(history, now.date()))
    if now >= slot and (finished or now.hour >= int(config.env("WINDOW_END_HOUR", "19"))):
        slot += timedelta(days=1)             # aaj ka slot nikal gaya (ho chuka ya window band)
    return slot.isoformat(timespec="minutes")


def status():
    now, hist = runs.now(), runs.list_runs()
    enabled, hh, mm = conf()
    last = next((r for r in hist if r["status"] != "dry"), None)
    return {"enabled": enabled, "time": f"{hh:02d}:{mm:02d}", "timezone": config.env("TZ_NAME", "Asia/Kolkata"),
            "state_today": decide(now, hist), "next_run": next_run(now, hist), "last_run": last,
            "mode": config.env("MODE", "mock"), "history": hist}


def tick(now=None):
    settings.apply()
    now, hist = now or runs.now(), runs.list_runs()
    action = decide(now, hist)
    if action == "run":
        runner.execute(trigger="scheduled")
    elif action in ("missed", "gave_up"):
        key = f"{now.date()}:{action}"
        if settings.get_state("alerted") != key:       # din me ek baar alert
            settings.set_state("alerted", key)
            send_alert(f"Udhaar {now.date()}: scheduled run {action.upper()} – dashboard me Run Console check karo", config.env("MODE", "mock"))
    return action
