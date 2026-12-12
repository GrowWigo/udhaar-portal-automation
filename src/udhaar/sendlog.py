"""Send-log (duplicate guard). Abhi CSV; baad me Google Sheet / DB (same interface)."""
import csv
from datetime import datetime
from pathlib import Path

COLS = ["key", "run_date", "lead_id", "loan_no", "message_id", "channel", "status",
        "attempts", "response", "delivery_status", "ts"]


class SendLog:
    def __init__(self, path):
        self.path = Path(path)
        self.rows = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    self.rows[r["key"]] = r
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def make_key(run_date, loan_no, message_id, channel):
        return f"{run_date}|{loan_no}|{message_id}|{channel}"

    def already_sent(self, key):
        return self.rows.get(key, {}).get("status") == "sent"

    def record(self, key, **kw):
        row = {c: "" for c in COLS}
        row.update(self.rows.get(key, {}))
        row.update(kw, key=key, ts=datetime.now().isoformat(timespec="seconds"))
        self.rows[key] = row

    def save(self):
        with self.path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(self.rows.values())

    def for_date(self, run_date):
        return [r for r in self.rows.values() if r["run_date"] == str(run_date)]
