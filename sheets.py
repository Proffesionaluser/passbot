import logging
import json
import os
import gspread
from google.oauth2.service_account import Credentials

from config import (
    SPREADSHEET_ID, SHEET_NAME,
    COL_EMAIL, COL_LOGIN, COL_LINK, COL_PASSWORD, COL_STATUS, COL_FULLNAME,
    COL_TG_ID,
    ACTIVE_VALUE,
)

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
CREDENTIALS_FILE = "credentials.json"


def _get_credentials() -> Credentials:
    # First try ENV variable (for Docker/Bunny)
    creds_json = os.getenv("GOOGLE_CREDENTIALS")
    if creds_json:
        creds_dict = json.loads(creds_json)
        return Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    # Fallback to file (for local dev)
    return Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)


def _get_worksheet() -> gspread.Worksheet:
    creds = _get_credentials()
    client = gspread.authorize(creds)
    return client.open_by_key(SPREADSHEET_ID).worksheet(SHEET_NAME)


def find_by_email(email: str) -> list[dict]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    return [
        r for r in records
        if str(r.get(COL_EMAIL, "")).strip().lower() == email.strip().lower()
    ]


def is_active(record: dict) -> bool:
    if COL_STATUS not in record:
        return False
    status_value = str(record.get(COL_STATUS, "")).strip()
    if COL_STATUS.strip().lower() == "inactive":
        return not status_value
    return status_value.lower() == ACTIVE_VALUE.lower()


def get_logins_for_email(email: str) -> list[str]:
    records = find_by_email(email)
    return [
        str(r[COL_LOGIN])
        for r in records
        if is_active(r) and r.get(COL_LOGIN)
    ]


def get_credentials_for_email(email: str) -> list[dict[str, str]]:
    records = find_by_email(email)
    return [
        {
            "link": str(record.get(COL_LINK, "")).strip(),
            "login": str(record.get(COL_LOGIN, "")).strip(),
            "password": str(record.get(COL_PASSWORD, "")).strip(),
        }
        for record in records
        if is_active(record) and record.get(COL_LOGIN)
    ]


def get_fullname_for_email(email: str) -> str:
    records = find_by_email(email)
    active = [r for r in records if is_active(r)]
    if active:
        return str(active[0].get(COL_FULLNAME, "")).strip()
    return ""


def save_telegram_id(email: str, tg_id: int) -> None:
    ws = _get_worksheet()
    headers = ws.row_values(1)

    if COL_TG_ID in headers:
        tg_col_idx = headers.index(COL_TG_ID) + 1
    else:
        tg_col_idx = len(headers) + 1
        ws.update_cell(1, tg_col_idx, COL_TG_ID)
        logger.info("Created column '%s' in sheet", COL_TG_ID)

    email_col_idx = headers.index(COL_EMAIL) if COL_EMAIL in headers else None
    if email_col_idx is None:
        logger.error("Column '%s' not found in sheet headers", COL_EMAIL)
        return

    all_values = ws.get_all_values()
    for row_num, row in enumerate(all_values[1:], start=2):
        cell_email = row[email_col_idx].strip().lower() if len(row) > email_col_idx else ""
        if cell_email == email.strip().lower():
            ws.update_cell(row_num, tg_col_idx, str(tg_id))

    logger.info("Saved telegram_id=%s for email=%s", tg_id, email)


def get_inactive_with_tg_id() -> list[dict]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    result = []
    for r in records:
        raw_tg = str(r.get(COL_TG_ID, "")).strip()
        if raw_tg and not is_active(r):
            try:
                result.append({**r, COL_TG_ID: int(raw_tg)})
            except ValueError:
                logger.warning("Invalid telegram_id value: %s", raw_tg)
    return result
