import json
from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi.testclient import TestClient
from udhaar import runs, runner, schedule, settings
from udhaar.api import app

IST = ZoneInfo("Asia/Kolkata")
c = TestClient(app)


def at(h, m=0, d=17):
    return datetime(2026, 12, d, h, m, tzinfo=IST)


def entry(status, ts, trigger="scheduled", date="2026-12-17", mode="mock"):
    return {"ts": ts, "trigger": trigger, "date": date, "mode": mode, "status": status}


def test_decide_flow():
    assert schedule.decide(at(8, 0), []) == "wait"                       # 8:30 se pehle
    assert schedule.decide(at(8, 30), []) == "run"
    assert schedule.decide(at(11, 0), []) == "run"                       # late/restart: catch-up
    done = [entry("ok", at(8, 31).isoformat())]
    assert schedule.decide(at(9, 0), done) == "done"
    assert schedule.decide(at(9, 0), [entry("failed", at(8, 31).isoformat())]) == "done"
    blocked = [entry("blocked", at(8, 31).isoformat())]
    assert schedule.decide(at(8, 40), blocked) == "retry_wait"           # 15 min ruko
    assert schedule.decide(at(8, 50), blocked) == "run"
    assert schedule.decide(at(19, 5), blocked) == "missed"               # window khatam
    four = [entry("blocked", at(8, 31 + i).isoformat()) for i in range(4)]
    assert schedule.decide(at(12, 0), four) == "gave_up"
    assert schedule.decide(at(9, 0), [entry("ok", at(8, 31).isoformat(), trigger="manual")]) == "run"   # manual run schedule nahi rokta
    assert schedule.decide(at(9, 0), [entry("dry", at(8, 31).isoformat())]) == "run"


def test_disabled_and_time_setting():
    settings.update({"SCHEDULE_ENABLED": "off"})
    assert schedule.decide(at(9), []) == "disabled" and schedule.next_run(at(9), []) is None
    settings.update({"SCHEDULE_ENABLED": "on", "SCHEDULE_TIME": "09:15"})
    assert schedule.decide(at(9, 0), []) == "wait" and schedule.decide(at(9, 15), []) == "run"
    for bad in ("25:00", "6:00", "0830", "20:00"):                       # format / window ke bahar
        try:
            settings.update({"SCHEDULE_TIME": bad})
            assert False, bad
        except ValueError:
            pass


def test_next_run_rolls_to_tomorrow_after_done():
    done = [entry("ok", at(8, 31).isoformat())]
    assert schedule.next_run(at(9), done).startswith("2026-12-18T08:30")
    assert schedule.next_run(at(7), []).startswith("2026-12-17T08:30")


def test_tick_runs_once_and_records_history(monkeypatch):
    today = datetime.now(IST).date()                                     # run hamesha asli "aaj" ke liye hota hai
    t = lambda h, m: datetime(today.year, today.month, today.day, h, m, tzinfo=IST)
    monkeypatch.setattr(runs, "now", lambda: t(8, 45))
    assert schedule.tick(now=t(8, 45)) == "run"                          # real mock run (dummy MIS)
    hist = runs.list_runs()
    assert hist[0]["trigger"] == "scheduled" and hist[0]["status"] == "ok" and hist[0]["date"] == str(today)
    assert schedule.tick(now=t(8, 50)) == "done"                         # dobara nahi chalta


def test_missed_alert_sent_once(monkeypatch):
    sent = []
    monkeypatch.setattr(schedule, "send_alert", lambda msg, mode: sent.append(msg))
    monkeypatch.setattr(runs, "now", lambda: at(19, 30))
    assert schedule.tick(now=at(19, 30)) == "missed" and schedule.tick(now=at(19, 40)) == "missed"
    assert len(sent) == 1 and "MISSED" in sent[0]


def test_manual_run_recorded_and_schedule_api():
    r = c.post("/api/run", json={"date": "2026-12-17", "dry_run": True}).json()
    assert r["mode"] == "dry"
    s = c.get("/api/schedule").json()
    assert s["history"][0]["trigger"] == "manual" and s["history"][0]["status"] == "dry"
    assert s["time"] == "08:30" and s["enabled"] is True and s["last_run"] is None   # dry-run 'last run' nahi
    assert c.post("/api/schedule/tick").status_code == 200


def test_next_run_tomorrow_when_window_closed():
    assert schedule.next_run(at(23, 20), []).startswith("2026-12-18T08:30")
