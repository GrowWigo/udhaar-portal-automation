"""WhatsApp delivery result -> action lists (call / call+sms+email / tracing)."""
import csv
from . import config

ACTION = {"read": "call_list", "replied": "call_list", "clicked": "call_list",
          "delivered": "call_sms_email_list", "failed": "tracing_list"}
HINT = {"call_list": "Call karke payment date confirm karo",
        "call_sms_email_list": "Call + SMS + Email",
        "tracing_list": "Alternate number / references (locate only) / field visit"}


def build(log, run_date, loans_by_no):
    out = {k: [] for k in HINT}
    for r in log.for_date(run_date):
        if r["channel"] != "whatsapp" or r["status"] not in ("sent", "failed"):
            continue
        res = "failed" if r["status"] == "failed" else r["delivery_status"]
        a = ACTION.get(res)
        if not a:
            continue
        ln = loans_by_no.get(r["loan_no"])
        out[a].append({"lead_id": r["lead_id"], "loan_no": r["loan_no"], "message": r["message_id"],
                       "whatsapp_result": res, "mobile": ln.mobile if ln else "",
                       "alt_mobile": ln.alt_mobile if ln else "", "action": HINT[a]})
    d = config.path(f"output/followup_{run_date}")
    d.mkdir(parents=True, exist_ok=True)
    for name, rows in out.items():
        with (d / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["lead_id", "loan_no", "message", "whatsapp_result",
                                              "mobile", "alt_mobile", "action"])
            w.writeheader(); w.writerows(rows)
    return {k: len(v) for k, v in out.items()}
