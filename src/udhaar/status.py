"""Layer 2: raw status -> OPEN / PART_PAYMENT / CLOSED(skip)."""


def map_status(loan, cfg):
    """returns (status, reason). status in OPEN, PART_PAYMENT, SKIP."""
    s = cfg["status"]
    raw = loan.status_raw.lower()
    if any(k in raw for k in s["closed_keywords"]):
        return "SKIP", "closed/paid/settled"
    if loan.total_outstanding_mis is not None and loan.total_outstanding_mis <= 0:
        return "SKIP", "outstanding<=0"
    if "not in" in raw:
        loan.flags.append("stale_mis")
        if s["stale_mis_policy"] == "skip":
            return "SKIP", "stale_mis_policy=skip"
    if 0 < loan.received < loan.repay_amount:
        return "PART_PAYMENT", ""
    if loan.received >= loan.repay_amount:
        return "SKIP", "fully received"
    return "OPEN", ""
