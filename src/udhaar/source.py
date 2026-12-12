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
    if kind == "appscript":
        from . import appscript
        return appscript.call("mis", tab=cfg_env.get("APPSCRIPT_MIS_TAB", "")).get("rows", [])
    if kind == "gsheet":
        from . import gsheets
        vals = gsheets.worksheet(cfg_env["GSHEET_ID"], cfg_env["GSHEET_TAB"]).get_all_values()
        return [dict(zip(vals[0], r)) for r in vals[1:]] if vals else []
    raise ValueError(f"unknown SOURCE {kind}")
