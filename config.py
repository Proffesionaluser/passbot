import logging

from dotenv import load_dotenv
import os

load_dotenv()

logger = logging.getLogger(__name__)

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
SPREADSHEET_ID: str = os.getenv("SPREADSHEET_ID", "")
RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
FROM_EMAIL: str = os.getenv("FROM_EMAIL", "")
CHANNEL_ID: str = os.getenv("CHANNEL_ID", "")
ADMIN_IDS: list[int] = [
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
]

# Column names in Google Sheets (sheet: PROFILES)
COL_EMAIL: str = os.getenv("COL_EMAIL", "email")
COL_LOGIN: str = os.getenv("COL_LOGIN", "login")
COL_STATUS: str = os.getenv("COL_STATUS", "Actual")
COL_FULLNAME: str = os.getenv("COL_FULLNAME", "full_name")
COL_TG_ID: str = os.getenv("COL_TG_ID", "telegram_id")
ACTIVE_VALUE: str = os.getenv("ACTIVE_VALUE", "active")


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        return int(raw)
    except ValueError:
        logger.warning(
            "Invalid integer for %s=%r, falling back to %d", name, raw, default,
        )
        return default


# Scheduler: time to auto-kick inactive users (UTC)
KICK_HOUR: int = _parse_int_env("KICK_HOUR", 9)
KICK_MINUTE: int = _parse_int_env("KICK_MINUTE", 0)


def validate_config() -> list[str]:
    """Return a list of missing critical env-var names."""
    required = {
        "BOT_TOKEN": BOT_TOKEN,
        "SPREADSHEET_ID": SPREADSHEET_ID,
        "RESEND_API_KEY": RESEND_API_KEY,
        "FROM_EMAIL": FROM_EMAIL,
    }
    return [name for name, value in required.items() if not value]
