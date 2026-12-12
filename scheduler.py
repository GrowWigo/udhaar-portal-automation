"""Server par daily trigger: roz 08:30 IST par ek baar run (GitHub Actions ki jagah)."""
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, "src")
from udhaar import config
from udhaar.runner import execute

config.load_env()
HOUR, MINUTE = 8, 30
last_run = None
while True:
    now = datetime.now(ZoneInfo(config.env("TZ_NAME", "Asia/Kolkata")))
    if (now.hour, now.minute) >= (HOUR, MINUTE) and now.hour < 19 and last_run != now.date():
        last_run = now.date()          # missed minute bhi catch: 8:30 ke baad pehli loop par chalega
        execute()
    time.sleep(30)
