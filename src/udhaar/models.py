from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Loan:
    row_no: int
    lead_id: str = ""
    loan_no: str = ""
    name: str = ""
    mobile: str = ""          # cleaned 10-digit ya "" (invalid)
    alt_mobile: str = ""
    email: str = ""           # cleaned ya "" (invalid)
    loan_amount: float = 0
    repay_amount: float = 0   # MIS: Loan Repay Amount (gross)
    received: float = 0
    repayment_date: Optional[date] = None
    status_raw: str = ""
    total_outstanding_mis: Optional[float] = None
    flags: list = field(default_factory=list)
