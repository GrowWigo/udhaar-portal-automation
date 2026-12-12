"""Send-log (duplicate guard). Abhi CSV; baad me Google Sheet / DB (same interface)."""
import csv
from datetime import datetime
from pathlib import Path

from . import config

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


class GSheetSendLog(SendLog):
    """Same interface, storage = Google Sheet tab (restart/ephemeral-safe)."""

    def __init__(self, ws):
        self.ws, self.path, self.rows, self.rownum, self.dirty = ws, None, {}, {}, set()
        self._load()

    def _load(self):
        vals = self.ws.get_all_values()
        if not vals or vals[0] != COLS:
            self.ws.update(range_name="A1", values=[COLS])
            vals = [COLS]
        self.rows, self.rownum = {}, {}
        for i, r in enumerate(vals[1:], start=2):
            d = dict(zip(COLS, r))
            if d["key"]:
                self.rows[d["key"]], self.rownum[d["key"]] = d, i

    def record(self, key, **kw):
        super().record(key, **kw)
        self.dirty.add(key)

    def save(self):
        upd, new = [], []
        for k in sorted(self.dirty):
            row = [str(self.rows[k].get(c, "")) for c in COLS]
            if k in self.rownum:
                upd.append({"range": f"A{self.rownum[k]}", "values": [row]})
            else:
                new.append(row)
        if upd:
            self.ws.batch_update(upd, value_input_option="RAW")
        if new:
            self.ws.append_rows(new, value_input_option="RAW")
        if self.dirty:
            self.dirty.clear()
            self._load()          # naye row numbers sync


class AppScriptSendLog(SendLog):
    """Send-log Google Sheet me, Apps Script ke through (service account ki zaroorat nahi)."""

    def __init__(self):
        from . import appscript
        self.call, self.path, self.dirty = appscript.call, None, set()
        self.rows = {r["key"]: {c: r.get(c, "") for c in COLS} for r in self.call("sendlog_get")["rows"] if r.get("key")}

    def record(self, key, **kw):
        super().record(key, **kw)
        self.dirty.add(key)

    def save(self):
        if self.dirty:
            self.call("sendlog_upsert", rows=[{c: str(self.rows[k].get(c, "")) for c in COLS} for k in sorted(self.dirty)])
            self.dirty.clear()


def open_sendlog():
    if config.env("SEND_LOG_BACKEND", "csv") == "appscript":
        return AppScriptSendLog()
    if config.env("SEND_LOG_BACKEND", "csv") == "gsheet":
        from . import gsheets
        sid = config.env("GSHEET_SENDLOG_ID") or config.env("GSHEET_ID")
        return GSheetSendLog(gsheets.worksheet(sid, config.env("GSHEET_SENDLOG_TAB", "send_log"), COLS))
    return SendLog(config.path(config.env("SEND_LOG_PATH", "data/send_log.csv")))
