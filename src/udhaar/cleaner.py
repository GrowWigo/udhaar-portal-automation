"""Layer 1: raw MIS rows -> clean Loan objects + issues list."""
import re
from datetime import date, datetime
from .models import Loan

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def clean_mobile(v):
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    elif len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if re.fullmatch(r"[6-9]\d{9}", d) else ""


def clean_email(v):
    v = str(v or "").strip()
    return v if EMAIL_RE.match(v) else ""


def clean_name(v):
    return " ".join(str(v or "").split()).title()


def to_num(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[₹,\s]", "", str(v))
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def map_headers(headers, columns_cfg):
    """canonical -> actual header (prefix match, case-insensitive)."""
    out = {}
    for canon, aliases in columns_cfg.items():
        for h in headers:
            hl = str(h or "").strip().lower()
            if any(hl.startswith(a.lower()) for a in aliases):
                out.setdefault(canon, h)
    return out


def clean_rows(rows, columns_cfg):
    """rows: list[dict]. returns (loans, issues). issues: dict(row_no, loan_no, reason)."""
    if not rows:
        return [], []
    hmap = map_headers(rows[0].keys(), columns_cfg)
    loans, issues, seen = [], [], set()

    def g(r, k):
        return r.get(hmap[k]) if k in hmap else None

    for i, r in enumerate(rows, start=2):
        lead = str(g(r, "lead_id") or "").strip()
        loan_no = str(g(r, "loan_no") or "").strip()
        if lead.lower() == "total" or not lead and not loan_no:
            continue                                   # Total/blank row
        def bad(reason):
            issues.append({"row": i, "lead_id": lead, "loan_no": loan_no, "reason": reason})
        if not loan_no:
            bad("loan_no blank"); continue
        if loan_no in seen:
            bad("duplicate loan_no"); continue
        seen.add(loan_no)
        rd = parse_date(g(r, "repayment_date"))
        if not rd:
            bad("repayment_date invalid"); continue
        la, ra = to_num(g(r, "loan_amount")), to_num(g(r, "repay_amount"))
        if not la or not ra or la <= 0 or ra <= 0:
            bad("loan/repay amount invalid"); continue
        ln = Loan(row_no=i, lead_id=lead, loan_no=loan_no, name=clean_name(g(r, "name")),
                  mobile=clean_mobile(g(r, "mobile")), alt_mobile=clean_mobile(g(r, "alt_mobile")),
                  email=clean_email(g(r, "email")), loan_amount=la, repay_amount=ra,
                  received=to_num(g(r, "received")) or 0, repayment_date=rd,
                  status_raw=str(g(r, "status") or "").strip(),
                  total_outstanding_mis=to_num(g(r, "total_outstanding")))
        if not ln.mobile:
            ln.flags.append("invalid_mobile")
        if not ln.email:
            ln.flags.append("invalid_email")
        if ra < la:
            ln.flags.append("repay_lt_loan_amount")
        loans.append(ln)
    return loans, issues
