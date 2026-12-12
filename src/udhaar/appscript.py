"""Google Apps Script web-app client. Ek hi endpoint: MIS read, send-log, settings store."""
import json
import requests
from . import config


def call(action, **payload):
    url, token = config.env("APPSCRIPT_URL"), config.env("APPSCRIPT_TOKEN")
    if not url or not token:
        raise RuntimeError("APPSCRIPT_URL / APPSCRIPT_TOKEN set nahi hain")
    r = requests.post(url, data=json.dumps({"token": token, "action": action, **payload}),
                      headers={"Content-Type": "text/plain"}, timeout=60, allow_redirects=True)
    r.raise_for_status()
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError("Apps Script ne JSON nahi diya (Web app deploy / access 'Anyone' check karo): " + r.text[:120])
    if not j.get("ok"):
        raise RuntimeError("Apps Script: " + str(j.get("error", "unknown error")))
    return j
