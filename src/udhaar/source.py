"""MIS readers: csv | xlsx | gsheet -> list[dict]."""
import csv
from . import config


def read_rows(kind, cfg_env):
    if kind == "csv":
        with config.path(cfg_env.get("MIS_PATH") or "data/mis_dummy.csv").open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    if kind == "xlsx":
        import openpyxl
        ws = openpyxl.load_workbook(config.path(cfg_env.get("MIS_PATH") or "data/mis_dummy.csv"), data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        return [dict(zip(rows[0], r)) for r in rows[1:]]
    if kind == "gsheet":
        import gspread  # optional dep
        gc = gspread.service_account(filename=str(config.path(cfg_env["GOOGLE_SERVICE_ACCOUNT_FILE"])))
        ws = gc.open_by_key(cfg_env["GSHEET_ID"]).worksheet(cfg_env["GSHEET_TAB"])
        return ws.get_all_records()
    raise ValueError(f"unknown SOURCE {kind}")
