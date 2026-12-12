import argparse
import sys
from datetime import date, datetime
from . import config, source, runner, followup
from .cleaner import clean_rows
from .sendlog import SendLog


def main(argv=None):
    p = argparse.ArgumentParser(prog="udhaar")
    sub = p.add_subparsers(dest="cmd")
    for name in ("run", "followup"):
        s = sub.add_parser(name)
        s.add_argument("--date", help="YYYY-MM-DD (test/simulation ke liye)")
    sv = sub.add_parser("serve")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sub.choices["run"].add_argument("--dry-run", action="store_true", help="kuch bheje bina plan dikhao")
    a = p.parse_args(argv)
    if a.cmd == "serve":
        import uvicorn
        uvicorn.run("udhaar.api:app", host=a.host, port=a.port)
        return 0
    d = datetime.strptime(a.date, "%Y-%m-%d").date() if getattr(a, "date", None) else None
    if a.cmd == "followup":
        config.load_env()
        cfg = config.load_rules()
        rows = source.read_rows(config.env("SOURCE", "csv"), {k: config.env(k) for k in
            ["MIS_PATH", "GSHEET_ID", "GSHEET_TAB", "GOOGLE_SERVICE_ACCOUNT_FILE"]})
        loans, _ = clean_rows(rows, cfg["columns"])
        log = SendLog(config.path(config.env("SEND_LOG_PATH", "data/send_log.csv")))
        print(followup.build(log, d or date.today(), {l.loan_no: l for l in loans}))
        return 0
    return runner.run(run_date=d, dry_run=getattr(a, "dry_run", False))


if __name__ == "__main__":
    sys.exit(main())
