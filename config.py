from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
SPREADSHEET_ID: str = os.getenv("SPREADSHEET_ID", "")
SHEET_NAME: str = os.getenv("SHEET_NAME", "PROFILES")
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
