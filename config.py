from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
SPREADSHEET_ID: str = os.getenv("SPREADSHEET_ID", "")
SHEET_NAME: str = os.getenv("SHEET_NAME", "PROFILES")


def _parse_extra_spreadsheets(raw: str, default_tab: str) -> list[tuple[str, str]]:
    """"ID[:TAB],ID2[:TAB]" -> [(ID, TAB), ...]; TAB defaults to SHEET_NAME."""
    result = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        sheet_id, _, tab = item.partition(":")
        if sheet_id.strip():
            result.append((sheet_id.strip(), tab.strip() or default_tab))
    return result


# Extra credential sheets read alongside the main one (e.g. a separate Asia file).
# Same column names as the main sheet. A broken extra sheet is logged and skipped.
EXTRA_SPREADSHEETS: list[tuple[str, str]] = _parse_extra_spreadsheets(
    os.getenv("EXTRA_SPREADSHEETS", ""), SHEET_NAME
)
RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
FROM_EMAIL: str = os.getenv("FROM_EMAIL", "")
CHANNEL_ID: str = os.getenv("CHANNEL_ID", "")
ADMIN_IDS: list[int] = [
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
]

# Column names in Google Sheets (sheet: PROFILES)
COL_EMAIL: str = os.getenv("COL_EMAIL", "email")
COL_LOGIN: str = os.getenv("COL_LOGIN", "login")
COL_LINK: str = os.getenv("COL_LINK", "CRM/Dashboard")
COL_PASSWORD: str = os.getenv("COL_PASSWORD", "Password")
COL_STATUS: str = os.getenv("COL_STATUS", "Actual")
COL_FULLNAME: str = os.getenv("COL_FULLNAME", "full_name")
# Optional: "en" / "es" per row (Asia rows: en). Empty or missing column -> Telegram language.
COL_LANG: str = os.getenv("COL_LANG", "Language")
COL_TG_ID: str = os.getenv("COL_TG_ID", "telegram_id")
ACTIVE_VALUE: str = os.getenv("ACTIVE_VALUE", "active")

# Scheduler: time to auto-kick inactive users (UTC)
KICK_HOUR: int = int(os.getenv("KICK_HOUR", "9"))
KICK_MINUTE: int = int(os.getenv("KICK_MINUTE", "0"))
