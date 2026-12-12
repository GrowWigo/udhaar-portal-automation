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
    return p if p.is_absolute() else ROOT / p


def load_yaml(name):
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


def load_rules():
    return load_yaml("rules.yaml")


def load_templates():
    return load_yaml("templates.yaml")


def csv_list(value):
    return [x.strip() for x in value.split(",") if x.strip()]
