import json
from datetime import timedelta
from fastapi.testclient import TestClient
from udhaar import appscript, config, preflight, settings, source
from udhaar.api import app
from udhaar.runner import process
from udhaar.sendlog import AppScriptSendLog, COLS, open_sendlog
from tests.test_core import CFG, TPL, T, loan

c = TestClient(app)


def test_overlay_overrides_env_and_secret_is_masked(monkeypatch):
    monkeypatch.setenv("AISENSY_URL", "https://env.example")
    settings.update({"AISENSY_API_KEY": "abcd-secret-1234", "AISENSY_URL": "https://ui.example"})
    assert config.env("AISENSY_URL") == "https://ui.example" and config.env("AISENSY_API_KEY") == "abcd-secret-1234"
    v = {f["key"]: f for g in settings.view()["groups"] for f in g["fields"]}
    assert v["AISENSY_API_KEY"]["masked"] == "••••1234" and v["AISENSY_API_KEY"]["value"] == ""   # secret kabhi plain nahi
    assert v["AISENSY_URL"]["source"] == "ui"
    settings.update({"AISENSY_API_KEY": ""})                          # khali secret = purani value rehti hai
    assert config.env("AISENSY_API_KEY") == "abcd-secret-1234"
    settings.update({}, clear=["AISENSY_API_KEY"])
    assert config.env("AISENSY_API_KEY") == ""


def test_validation_rejects_bad_values():
    for k, v in [("MODE", "prod"), ("WINDOW_START_HOUR", "abc"), ("AISENSY_URL", "http://x"),
                 ("CHANNELS_ENABLED", "fax"), ("TZ_NAME", "Mars/Base"), ("NOPE", "1")]:
        try:
            settings.update({k: v})
            assert False, k
        except Exception as e:
            assert "assert" not in str(type(e)).lower(), k


def test_channels_enabled_filters_rules():
    settings.update({"CHANNELS_ENABLED": "whatsapp,sms"})
    assert config.load_rules()["channels"] == ["whatsapp", "sms"]


def test_yaml_override_persists_and_resets():
    text = config.yaml_text("rules.yaml").replace("penalty_pct_per_day: 2", "penalty_pct_per_day: 3")
    c.put("/api/config/rules", json={"yaml": text})
    assert config.load_rules()["finance"]["penalty_pct_per_day"] == 3
    config.set_overlay({})                                            # naya request: store se wapas load
    assert c.get("/api/config/rules").json()["yaml"] == text
    c.delete("/api/config/rules")
    assert c.get("/api/config/rules").json()["yaml"] != text


def test_settings_api_roundtrip_and_errors(monkeypatch):
    r = c.put("/api/settings", json={"values": {"MODE": "live"}})
    assert r.status_code == 422 and "ADMIN_TOKEN" in r.json()["detail"]       # token ke bina live save nahi
    monkeypatch.setenv("ADMIN_TOKEN", "tok")
    h = {"Authorization": "Bearer tok"}
    r = c.put("/api/settings", json={"values": {"MODE": "live", "TEST_ALLOWLIST": "9000000001"}}, headers=h)
    assert r.status_code == 200
    j = c.get("/api/settings", headers=h).json()
    assert j["backend"] == "file" and any("live" in w for w in j["warnings"])
    assert c.put("/api/settings", json={"values": {"MODE": "bogus"}}, headers=h).status_code == 422


def test_test_mis_endpoint():
    j = c.post("/api/settings/test-mis").json()
    assert j["ok"] and j["rows"] == 134 and j["columns_missing"] == []


class FakeScript:
    """Apps Script web app ka fake: settings + send_log + mis."""

    def __init__(self):
        self.settings, self.log, self.calls = {}, {}, []

    def __call__(self, action, **kw):
        self.calls.append(action)
        if action == "mis":
            return {"ok": True, "rows": [{"Lead Id": "1", "Loan No": "L1", "tab": kw.get("tab")}]}
        if action == "sendlog_get":
            return {"ok": True, "rows": list(self.log.values())}
        if action == "sendlog_upsert":
            self.log.update({r["key"]: r for r in kw["rows"]})
            return {"ok": True}
        if action == "settings_get":
            return {"ok": True, "settings": dict(self.settings)}
        if action == "settings_set":
            self.settings = dict(kw["settings"])
            return {"ok": True}


def test_appscript_source_sendlog_and_settings_store(monkeypatch):
    fake = FakeScript()
    monkeypatch.setattr(appscript, "call", fake)
    monkeypatch.setenv("SETTINGS_BACKEND", "appscript")
    settings.update({"SOURCE": "appscript", "SEND_LOG_BACKEND": "appscript", "APPSCRIPT_MIS_TAB": "MIS Dec"})
    assert fake.settings["SOURCE"] == "appscript"                      # settings Sheet me gayi
    rows = source.read_rows(config.env("SOURCE"), config.source_env())
    assert rows[0]["tab"] == "MIS Dec"
    log = open_sendlog()
    assert isinstance(log, AppScriptSendLog)
    s, _, _ = process([loan()], T - timedelta(days=1), CFG, TPL, "mock", log)
    log.save()
    assert len(fake.log) == 3 and set(next(iter(fake.log.values()))) == set(COLS)
    s2, _, _ = process([loan()], T - timedelta(days=1), CFG, TPL, "mock", open_sendlog())
    assert s2["duplicate_skipped"] == 3                                # naye process me bhi dedupe


def test_preflight_needs_appscript_creds_in_live(monkeypatch):
    settings.update({"SOURCE": "appscript"})
    rows = [{"Lead Id": "1", "Loan No": "L", "Customer Name": "A", "Mobile": "9", "Email": "e", "Loan Amount": 1,
             "Repay Amount": 1, "Repayment Date": "01-01-2027", "Collection Status": "x", "Received Amount": 0}]
    errs = preflight.run_checks("live", CFG, TPL, rows, "Asia/Kolkata")
    assert "env missing: APPSCRIPT_URL" in errs and "env missing: APPSCRIPT_TOKEN" in errs


def test_channel_test_send(monkeypatch):
    from udhaar.channels.sms import Sms
    from udhaar.channels.base import SendResult
    sent = {}
    monkeypatch.setattr(Sms, "send_live", lambda self, loan, payload: sent.update(payload) or SendResult(True, "ok"))
    r = c.post("/api/settings/test-channel", json={"channel": "sms", "to": "9876543210"})
    assert r.status_code == 422 and "PRPSMS" in r.json()["detail"]            # creds ke bina nahi jaata
    settings.update({"PRPSMS_URL": "https://sms.example", "PRPSMS_API_KEY": "k", "PRPSMS_SENDER_ID": "UDHAAR"})
    assert c.post("/api/settings/test-channel", json={"channel": "sms", "to": "12"}).status_code == 422
    r = c.post("/api/settings/test-channel", json={"channel": "sms", "to": "9876543210"})
    assert r.json()["ok"] and sent["mobile"] == "9876543210"
