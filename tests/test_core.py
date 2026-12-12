import sys
from datetime import date, timedelta
sys.path.insert(0, "src")
from udhaar import config
from udhaar.cleaner import clean_rows, clean_mobile
from udhaar.models import Loan
from udhaar.rules import select_messages
from udhaar.runner import process
from udhaar.sendlog import SendLog
from udhaar.status import map_status
from udhaar.variables import build_vars

CFG, TPL = config.load_rules(), config.load_templates()
T = date(2026, 12, 20)


def loan(**kw):
    base = dict(row_no=2, lead_id="1", loan_no="L1", name="A B", mobile="9000000001", email="a@b.co",
                loan_amount=10000, repay_amount=12000, repayment_date=T, status_raw="Not yet due")
    base.update(kw)
    return Loan(**base)


def msgs(status, d):
    return select_messages(status, d, CFG)


def test_open_cadence_every_day():
    exp = {-7: ["pre_closure"], -5: ["pre_closure"], -3: ["pre_closure"], -1: ["pre_closure"],
           0: ["pre_closure", "due_date"], 1: ["overdue"], 2: ["overdue"], 3: ["overdue"],
           4: ["cibil"], 5: ["overdue", "cibil"], 7: ["overdue"], 15: ["overdue", "debt_relief"],
           17: ["debt_relief"], 20: ["debt_relief"]}
    for d in range(-20, 30):
        assert msgs("OPEN", d) == exp.get(d, []), d


def test_part_payment_only_t5():
    for d in range(-20, 30):
        assert msgs("PART_PAYMENT", d) == (["part_payment"] if d == 5 else []), d


def test_skip_and_after_t20():
    assert msgs("SKIP", 5) == [] and msgs("OPEN", 21) == []


def test_status_mapping():
    assert map_status(loan(status_raw="Paid", received=9982), CFG)[0] == "SKIP"
    assert map_status(loan(total_outstanding_mis=-5), CFG)[0] == "SKIP"
    assert map_status(loan(status_raw="Overdue"), CFG)[0] == "OPEN"
    assert map_status(loan(received=500), CFG)[0] == "PART_PAYMENT"
    l = loan(status_raw="Overdue (not in 7-Dec MIS)")
    assert map_status(l, CFG)[0] == "OPEN" and "stale_mis" in l.flags


def test_variables_match_mis_sample():
    # Sheet sample: loan 11000, repay 12100, 3 days overdue -> outstanding 12,760
    l = loan(loan_amount=11000, repay_amount=12100)
    v, raw = build_vars(l, T + timedelta(days=3), CFG)
    assert raw["penalty"] == 660 and v["total_outstanding"] == "12,760" and v["overdue_days"] == "3"
    v, raw = build_vars(loan(), T - timedelta(days=5), CFG)
    assert raw["interest_saved"] == 500 and raw["penalty"] == 0
    v, raw = build_vars(loan(), T, CFG)
    assert raw["interest_saved"] == 0
    v, raw = build_vars(loan(received=2000), T + timedelta(days=1), CFG)
    assert raw["balance_due"] == 10000 and raw["total_outstanding"] == 10200


def test_cleaning():
    rows = [
        {"Lead Id": "1", "Loan No": "A", "Customer Name": "RAM  KUMAR", "Mobile": "+91 98765 43210", "Email": "x@y.com",
         "Loan Amount": "10000", "Repay Amount": "12,000", "Repayment Date": "30-12-2026",
         "Collection Status (7 Dec)": "Overdue", "Received Amount": 0},
        {"Lead Id": "2", "Loan No": "A", "Customer Name": "dup"},
        {"Lead Id": "3", "Loan No": "B", "Customer Name": "x", "Mobile": "12345", "Email": "bad",
         "Loan Amount": 100, "Repay Amount": 120, "Repayment Date": "garbage"},
        {"Lead Id": "Total", "Loan Amount": 99999},
    ]
    loans, issues = clean_rows(rows, CFG["columns"])
    assert len(loans) == 1 and loans[0].name == "Ram Kumar" and loans[0].mobile == "9876543210"
    assert [i["reason"] for i in issues] == ["duplicate loan_no", "repayment_date invalid"]
    assert clean_mobile("5876543210") == "" and clean_mobile("09876543210") == "9876543210"


def test_invalid_channel_skipped_and_no_duplicates(tmp_path):
    log = SendLog(tmp_path / "log.csv")
    l = loan(email="")                                  # email invalid -> sirf wa+sms
    s, f, _ = process([l], T - timedelta(days=3), CFG, TPL, "mock", log)
    assert not f and s["sent:whatsapp:pre_closure"] == 1 and s["sent:sms:pre_closure"] == 1
    assert "sent:email:pre_closure" not in s
    s2, _, _ = process([l], T - timedelta(days=3), CFG, TPL, "mock", log)   # re-run same day
    assert s2["duplicate_skipped"] == 2 and not any(k.startswith("sent") for k in s2)


def test_allowlist_blocks_live_send(tmp_path):
    log = SendLog(tmp_path / "log.csv")
    s, _, _ = process([loan()], T - timedelta(days=1), CFG, TPL, "mock", log, allow_m=["1111111111"])
    assert s["sent:whatsapp:pre_closure"] == 1          # allowlist sirf live me lagti hai
