import os
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def load_env():
    load_dotenv(ROOT / ".env")


def env(key, default=""):
    return os.getenv(key, default) or default


def path(p):
    p = Path(p)
    if p.is_absolute():
        return p
    # Vercel/serverless: filesystem read-only, sirf /tmp writable (data persist nahi hota)
    if os.getenv("VERCEL") and (p.parts[0] == "output" or p.name == "send_log.csv"):
        return Path("/tmp/udhaar") / p
    return ROOT / p


def load_yaml(name):
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


def load_rules():
    return load_yaml("rules.yaml")


def load_templates():
    return load_yaml("templates.yaml")


def csv_list(value):
    return [x.strip() for x in value.split(",") if x.strip()]


def source_env():
    """MIS source settings with safe defaults (Vercel par .env nahi hota)."""
    return {"MIS_PATH": env("MIS_PATH", "data/mis_dummy.csv"), "GSHEET_ID": env("GSHEET_ID"),
            "GSHEET_TAB": env("GSHEET_TAB", "Sheet1"),
            "GOOGLE_SERVICE_ACCOUNT_FILE": env("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")}
