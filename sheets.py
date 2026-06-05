import logging
import json
import os
from dataclasses import dataclass

import gspread
from google.oauth2.service_account import Credentials

from config import (
    SPREADSHEET_ID,
    COL_EMAIL, COL_LOGIN, COL_STATUS, COL_FULLNAME, COL_TG_ID,
    ACTIVE_VALUE,
)
from utils import normalize_email

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEET_NAME = "PROFILES"
CREDENTIALS_FILE = "credentials.json"


# ─── Credentials / worksheet helpers ──────────────────────────────────────────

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


# ─── Record helpers ───────────────────────────────────────────────────────────

def _is_active(record: dict) -> bool:
    """Check if a single record has active status."""
    return normalize_email(str(record.get(COL_STATUS, ""))) == ACTIVE_VALUE.lower()


def _find_by_email(email: str, records: list[dict]) -> list[dict]:
    """Filter records matching the given email (case-insensitive)."""
    target = normalize_email(email)
    return [
        r for r in records
        if normalize_email(str(r.get(COL_EMAIL, ""))) == target
    ]


# Keep module-level aliases for backward compatibility
is_active = _is_active
find_by_email_from_records = _find_by_email


# ─── Public API ───────────────────────────────────────────────────────────────

def find_by_email(email: str) -> list[dict]:
    """Fetch all records for a given email (hits the Sheets API)."""
    ws = _get_worksheet()
    records = ws.get_all_records()
    return _find_by_email(email, records)


@dataclass
class UserData:
    """Aggregated data for a verified user — avoids multiple API calls."""
    records: list[dict]
    active_records: list[dict]
    fullname: str
    logins: list[str]

    @property
    def is_registered(self) -> bool:
        return len(self.records) > 0

    @property
    def has_active(self) -> bool:
        return len(self.active_records) > 0


def get_user_data(email: str) -> UserData:
    """Single API call to fetch all user-related data for an email.

    Replaces the previous pattern of calling find_by_email(),
    get_logins_for_email(), and get_fullname_for_email() separately.
    """
    ws = _get_worksheet()
    all_records = ws.get_all_records()
    records = _find_by_email(email, all_records)
    active_records = [r for r in records if _is_active(r)]
    fullname = str(active_records[0].get(COL_FULLNAME, "")).strip() if active_records else ""
    logins = [
        str(r[COL_LOGIN])
        for r in active_records
        if r.get(COL_LOGIN)
    ]
    return UserData(
        records=records,
        active_records=active_records,
        fullname=fullname,
        logins=logins,
    )


# ─── Legacy single-purpose functions (now thin wrappers) ─────────────────────

def get_logins_for_email(email: str) -> list[str]:
    return get_user_data(email).logins


def get_fullname_for_email(email: str) -> str:
    return get_user_data(email).fullname


# ─── Write operations ─────────────────────────────────────────────────────────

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

    target = normalize_email(email)
    all_values = ws.get_all_values()
    for row_num, row in enumerate(all_values[1:], start=2):
        cell_email = normalize_email(row[email_col_idx]) if len(row) > email_col_idx else ""
        if cell_email == target:
            ws.update_cell(row_num, tg_col_idx, str(tg_id))

    logger.info("Saved telegram_id=%s for email=%s", tg_id, email)


def get_inactive_with_tg_id() -> list[dict]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    result = []
    for r in records:
        raw_tg = str(r.get(COL_TG_ID, "")).strip()
        if raw_tg and not _is_active(r):
            try:
                result.append({**r, COL_TG_ID: int(raw_tg)})
            except ValueError:
                logger.warning("Invalid telegram_id value: %s", raw_tg)
    return result
