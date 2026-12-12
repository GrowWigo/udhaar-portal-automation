import sys
sys.path.insert(0, "src")
from fastapi.testclient import TestClient
from udhaar.api import app

c = TestClient(app)
D = "2026-12-17"


def test_health_and_ui():
    assert c.get("/api/health").json()["ok"]
    assert "Udhaar" in c.get("/").text and c.get("/static/app.js").status_code == 200


def test_overview_loans_dryrun(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "")
    o = c.get(f"/api/overview?date={D}").json()
    assert o["total_loans"] == 133 and o["planned_total"] > 0
    assert len(c.get(f"/api/loans?date={D}").json()["loans"]) == 133
    r = c.post("/api/run", json={"date": D, "dry_run": True}).json()
    assert r["mode"] == "dry" and not r["blocked"] and r["planned"]


def test_auth_enforced(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "s3cret")
    assert c.get("/api/overview").status_code == 401
    assert c.get("/api/overview", headers={"Authorization": "Bearer s3cret"}).status_code == 200


def test_config_validation(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "")
    assert c.put("/api/config/rules", json={"yaml": "x: ["}).status_code == 422
    assert c.get("/api/config/rules").json()["yaml"].startswith("# =====")
