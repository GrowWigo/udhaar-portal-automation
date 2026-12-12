"""Failure / summary alerts -> WhatsApp (mock me output/alerts.log)."""
from datetime import datetime
import requests
from . import config
from .cleaner import clean_mobile


def send_alert(text, mode):
    line = f"{datetime.now().isoformat(timespec='seconds')} {text}"
    print("[ALERT]", text)
    log = config.path("output/alerts.log")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    num, key = config.env("ALERT_WHATSAPP_NUMBER"), config.env("AISENSY_API_KEY")
    if mode != "live" or not (num and key):
        return False
    try:   # AiSensy alert campaign: 1 param = text
        r = requests.post(config.env("AISENSY_URL"), timeout=20, json={
            "apiKey": key, "userName": config.env("AISENSY_USER_NAME"),
            "campaignName": config.env("ALERT_AISENSY_CAMPAIGN", "ops_alert"),
            "destination": "91" + clean_mobile(num), "templateParams": [text[:900]]})
        return r.ok
    except requests.RequestException:
        return False
