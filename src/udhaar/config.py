import os
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def load_env():
    load_dotenv(ROOT / ".env")


_overlay = {}      # UI se save ki hui settings (env ko override karti hain)


def set_overlay(d):
    global _overlay
    _overlay = dict(d or {})


def overlay():
    return _overlay


def env(key, default=""):
    v = _overlay.get(key)
    if v not in (None, ""):
        return str(v)
    return os.getenv(key, default) or default


def path(p):
    p = Path(p)
    if p.is_absolute():
        return p
    # Vercel/serverless: filesystem read-only, sirf /tmp writable (data persist nahi hota)
    if os.getenv("VERCEL") and (p.parts[0] == "output" or p.name in ("send_log.csv", "settings.json")):
        return Path("/tmp/udhaar") / p
    return ROOT / p


def yaml_text(name):
    """UI override (settings store) pehle, warna repo ki config/ file."""
    return _overlay.get("yaml:" + name) or (ROOT / "config" / name).read_text(encoding="utf-8")


def load_yaml(name):
    return yaml.safe_load(yaml_text(name))


def load_rules():
    r = load_yaml("rules.yaml")
    enabled = csv_list(env("CHANNELS_ENABLED"))
    if enabled:
        r["channels"] = [c for c in r["channels"] if c in enabled]
    return r


def load_templates():
    return load_yaml("templates.yaml")


def csv_list(value):
    return [x.strip() for x in value.split(",") if x.strip()]


def source_env():
    """MIS source settings with safe defaults (Vercel par .env nahi hota)."""
    return {"MIS_PATH": env("MIS_PATH", "data/mis_dummy.csv"), "APPSCRIPT_MIS_TAB": env("APPSCRIPT_MIS_TAB"), "GSHEET_ID": env("GSHEET_ID"),
            "GSHEET_TAB": env("GSHEET_TAB", "Sheet1"),
            "GOOGLE_SERVICE_ACCOUNT_FILE": env("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")}
