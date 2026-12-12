"""Layer 3+5: day offset + all message variables (calculated for run_date)."""


def day_offset(loan, run_date):
    """d = run_date - T. negative = before due, positive = overdue."""
    return (run_date - loan.repayment_date).days


def _amt(x):
    return f"{int(round(x)):,}"


def build_vars(loan, run_date, cfg):
    f = cfg["finance"]
    d = day_offset(loan, run_date)
    overdue = max(d, 0)
    days_left = max(-d, 0)
    interest_saved = loan.loan_amount * f["interest_saved_pct_per_day"] / 100 * days_left
    penalty = loan.loan_amount * f["penalty_pct_per_day"] / 100 * overdue
    repay_amount = loan.repay_amount - loan.received
    total_out = loan.repay_amount + penalty - loan.received
    raw = {"overdue_days": overdue, "interest_saved": interest_saved, "penalty": penalty,
           "repay_amount": repay_amount, "total_outstanding": total_out,
           "amount_received": loan.received, "balance_due": loan.repay_amount - loan.received}
    v = {k: (str(val) if k == "overdue_days" else _amt(val)) for k, val in raw.items()}
    v.update({"lead_id": loan.lead_id, "name": loan.name, "mobile": loan.mobile,
              "alt_mobile": loan.alt_mobile, "email": loan.email, "loan_no": loan.loan_no,
              "repayment_date": loan.repayment_date.strftime("%d-%m-%Y"), "brand": cfg["brand"]})
    return v, raw
