"""Google Sheets access (service account). Credentials: JSON env (Vercel/Actions) ya file (server)."""
import json
from . import config


def client():
    import gspread
    raw = config.env("GOOGLE_SERVICE_ACCOUNT_JSON")
    if raw:
        return gspread.service_account_from_dict(json.loads(raw))
    return gspread.service_account(
        filename=str(config.path(config.env("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json"))))


def worksheet(sheet_id, tab, header=None):
    """Tab kholta hai; header di ho aur tab na mile to bana deta hai."""
    import gspread
    sh = client().open_by_key(sheet_id)
    try:
        return sh.worksheet(tab)
    except gspread.WorksheetNotFound:
        if not header:
            raise
        ws = sh.add_worksheet(title=tab, rows=1000, cols=len(header))
        ws.update(range_name="A1", values=[header])
        return ws


def credentials_present():
    return bool(config.env("GOOGLE_SERVICE_ACCOUNT_JSON")) or config.path(
        config.env("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")).exists()
