import sys
from datetime import date, timedelta
sys.path.insert(0, "src")
from udhaar import config, gsheets, preflight, source
from udhaar.runner import process
from udhaar.sendlog import COLS, GSheetSendLog, open_sendlog
from tests.test_core import CFG, TPL, T, loan


class FakeWS:
    """gspread Worksheet ka minimal fake (list-of-lists)."""

    def __init__(self, values=None):
        self.values = values or []

    def get_all_values(self):
        return [list(r) for r in self.values]

    def update(self, range_name, values):
        self.values = [list(r) for r in values] + self.values[len(values):]

    def batch_update(self, data, **kw):
        for item in data:
            self.values[int(item["range"][1:]) - 1] = list(item["values"][0])

    def append_rows(self, rows, **kw):
        self.values += [list(r) for r in rows]


def test_gsheet_sendlog_persists_and_dedupes():
    ws = FakeWS()
    log = GSheetSendLog(ws)
    assert ws.values[0] == COLS                                   # header auto
    l = loan()
    s, f, _ = process([l], T - timedelta(days=3), CFG, TPL, "mock", log)
    log.save()
    assert s["sent:sms:pre_closure"] == 1 and len(ws.values) == 4  # header + wa/sms/email
    log2 = GSheetSendLog(ws)                                      # naya process, same sheet
    s2, _, _ = process([l], T - timedelta(days=3), CFG, TPL, "mock", log2)
    log2.save()
    assert s2["duplicate_skipped"] == 3 and len(ws.values) == 4   # kuch dobara nahi gaya


def test_gsheet_failed_row_updates_in_place():
    ws = FakeWS()
    log = GSheetSendLog(ws)
    key = log.make_key("2026-12-17", "L1", "overdue", "sms")
    log.record(key, run_date="2026-12-17", loan_no="L1", message_id="overdue", channel="sms", status="failed", attempts=3)
    log.save()
    log.record(key, status="sent", attempts=4)
    log.save()
    assert len(ws.values) == 2 and ws.values[1][COLS.index("status")] == "sent"


def test_gsheet_source_reads_dicts(monkeypatch):
    ws = FakeWS([["Lead Id", "Loan No"], ["1", "L1"], ["2", "L2"]])
    monkeypatch.setattr(gsheets, "worksheet", lambda *a, **k: ws)
    rows = source.read_rows("gsheet", {"GSHEET_ID": "x", "GSHEET_TAB": "t"})
    assert rows == [{"Lead Id": "1", "Loan No": "L1"}, {"Lead Id": "2", "Loan No": "L2"}]


def test_open_sendlog_factory(monkeypatch, tmp_path):
    monkeypatch.setenv("SEND_LOG_BACKEND", "gsheet")
    monkeypatch.setenv("GSHEET_ID", "sheet1")
    seen = {}
    monkeypatch.setattr(gsheets, "worksheet", lambda sid, tab, header=None: seen.update(sid=sid, tab=tab) or FakeWS())
    assert isinstance(open_sendlog(), GSheetSendLog) and seen == {"sid": "sheet1", "tab": "send_log"}


def test_preflight_blocks_ephemeral_csv_in_live(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("SEND_LOG_BACKEND", "csv")
    monkeypatch.setenv("SOURCE", "csv")
    rows = [{"Lead Id": "1", "Loan No": "L", "Customer Name": "A", "Mobile": "9", "Email": "e", "Loan Amount": 1,
             "Repay Amount": 1, "Repayment Date": "01-01-2027", "Collection Status": "x", "Received Amount": 0}]
    errs = preflight.run_checks("live", CFG, TPL, rows, "Asia/Kolkata")
    assert any("send log persist nahi" in e for e in errs)
