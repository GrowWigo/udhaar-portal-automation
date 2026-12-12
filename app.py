"""Vercel / ASGI entrypoint: `app` variable yahin se export hota hai."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from udhaar.api import app  # noqa: E402,F401
