"""Server par daily trigger. Time / on-off dashboard → Settings → Schedule se aata hai.
Har 30s `schedule.tick()` – wahi decide karta hai (restart / late hone par bhi run miss nahi hota)."""
import sys
import time
import traceback

sys.path.insert(0, "src")
from udhaar import config, schedule

config.load_env()
print("scheduler started")
while True:
    try:
        action = schedule.tick()
        if action in ("run", "missed", "gave_up"):
            print("tick:", action)
    except Exception:
        traceback.print_exc()
    time.sleep(30)
