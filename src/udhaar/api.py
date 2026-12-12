"""FastAPI backend. UI `frontend/` yahin se serve hoti hai."""
import hmac
from datetime import date, datetime
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import config, runner, schedule, service, settings

config.load_env()


def load_settings():
    settings.apply()


app = FastAPI(title="Udhaar Portal Automation", version="1.1.0", dependencies=[Depends(load_settings)])
FRONTEND = config.ROOT / "frontend"


def auth(authorization: str = Header(default="")):
    token = config.env("ADMIN_TOKEN")
    if not token:
        if config.env("MODE", "mock") == "live":
            raise HTTPException(503, "ADMIN_TOKEN set karo (live mode)")
        return
    if not hmac.compare_digest(authorization.removeprefix("Bearer ").strip(), token):
        raise HTTPException(401, "invalid token")


def d(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date() if s else service.today()
    except ValueError:
        raise HTTPException(422, "date YYYY-MM-DD")


@app.get("/api/health")
def health():
    return {"ok": True, "mode": config.env("MODE", "mock"), "auth_required": bool(config.env("ADMIN_TOKEN"))}


@app.get("/api/overview", dependencies=[Depends(auth)])
def overview(date: str = ""):
    return service.overview(d(date))


@app.get("/api/loans", dependencies=[Depends(auth)])
def loans(date: str = ""):
    rows, issues = service.loans_view(d(date))
    return {"loans": rows, "issues": issues}


@app.get("/api/sendlog", dependencies=[Depends(auth)])
def sendlog(date: str = "", channel: str = "", status: str = ""):
    return service.sendlog_view(date or None, channel or None, status or None)


@app.get("/api/followup", dependencies=[Depends(auth)])
def followup(date: str = ""):
    return service.followup_view(d(date))


@app.get("/api/alerts", dependencies=[Depends(auth)])
def alerts():
    return {"alerts": service.alerts_view(), "outbox": service.outbox_view()}


class RunReq(BaseModel):
    date: str = ""
    dry_run: bool = True


@app.post("/api/run", dependencies=[Depends(auth)])
def run(req: RunReq):
    code, summary = runner.execute(run_date=d(req.date), dry_run=req.dry_run, trigger="manual")
    summary["exit_code"] = code
    return summary


@app.get("/api/schedule", dependencies=[Depends(auth)])
def get_schedule():
    return schedule.status()


@app.post("/api/schedule/tick", dependencies=[Depends(auth)])
def schedule_tick():
    return {"action": schedule.tick()}


@app.get("/api/config/{name}", dependencies=[Depends(auth)])
def get_cfg(name: str):
    if name not in service.FILES:
        raise HTTPException(404)
    return {"name": name, "yaml": service.get_config(name)}


class CfgReq(BaseModel):
    yaml: str


@app.put("/api/config/{name}", dependencies=[Depends(auth)])
def put_cfg(name: str, body: CfgReq):
    if name not in service.FILES:
        raise HTTPException(404)
    try:
        service.save_config(name, body.yaml)
    except Exception as e:
        raise HTTPException(422, str(e))
    return {"saved": True}


@app.delete("/api/config/{name}", dependencies=[Depends(auth)])
def reset_cfg(name: str):
    if name not in service.FILES:
        raise HTTPException(404)
    service.reset_config(name)
    return {"reset": True}


@app.get("/api/settings", dependencies=[Depends(auth)])
def get_settings():
    return settings.view()


class SettingsReq(BaseModel):
    values: dict = {}
    clear: list = []


@app.put("/api/settings", dependencies=[Depends(auth)])
def put_settings(body: SettingsReq):
    try:
        settings.update(body.values, body.clear)
    except Exception as e:
        raise HTTPException(422, str(e))
    return {"saved": True}


@app.post("/api/settings/test-mis", dependencies=[Depends(auth)])
def test_mis():
    try:
        return {"ok": True, **service.test_mis()}
    except Exception as e:
        return {"ok": False, "error": str(e)}


class ChannelTest(BaseModel):
    channel: str
    to: str
    campaign: str = ""


@app.post("/api/settings/test-channel", dependencies=[Depends(auth)])
def test_channel(req: ChannelTest):
    try:
        return service.test_channel(req.channel, req.to, req.campaign)
    except Exception as e:
        raise HTTPException(422, str(e))


@app.post("/api/mis/upload", dependencies=[Depends(auth)])
async def upload(file: UploadFile = File(...)):
    try:
        n = service.save_mis(await file.read())
    except Exception as e:
        raise HTTPException(422, str(e))
    return {"rows": n}


@app.get("/")
def index():
    f = FRONTEND / "index.html"
    if not f.exists():
        raise HTTPException(404, "frontend/ bundle me nahi mila")
    return FileResponse(f)


if FRONTEND.is_dir():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
