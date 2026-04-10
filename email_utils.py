import random
import time
import logging
import httpx

from config import RESEND_API_KEY, FROM_EMAIL

logger = logging.getLogger(__name__)

OTP_EXPIRY_SECONDS = 300  # 5 minutes

# In-memory store: {telegram_user_id: {"code": str, "email": str, "expires": float}}
_otp_store: dict[int, dict] = {}


def _generate_code() -> str:
    return str(random.randint(100000, 999999))


def create_otp(tg_id: int, email: str) -> str:
    code = _generate_code()
    _otp_store[tg_id] = {
        "code": code,
        "email": email,
        "expires": time.time() + OTP_EXPIRY_SECONDS,
    }
    return code


def verify_otp(tg_id: int, code: str) -> tuple[bool, str]:
    entry = _otp_store.get(tg_id)
    if not entry:
        return False, ""
    if time.time() > entry["expires"]:
        del _otp_store[tg_id]
        return False, ""
    if entry["code"] != code.strip():
        return False, ""
    email = entry["email"]
    del _otp_store[tg_id]
    return True, email


async def send_otp(to_email: str, code: str, name: str = "") -> bool:
    greeting = f"Привіт, {name}!" if name else "Привіт!"
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 420px; margin: 0 auto; padding: 24px;">
        <h2 style="color: #1e293b;">{greeting}</h2>
        <p style="color: #475569;">Ваш код підтвердження для Telegram-бота:</p>
        <div style="background: #f1f5f9; border-radius: 8px; padding: 20px; text-align: center; margin: 20px 0;">
            <span style="font-size: 36px; font-weight: bold; color: #2563eb; letter-spacing: 10px;">{code}</span>
        </div>
        <p style="color: #64748b; font-size: 14px;">Код дійсний протягом 5 хвилин.</p>
        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;">
        <p style="color: #94a3b8; font-size: 12px;">
            Якщо ви не запитували цей код — просто ігноруйте цей лист.
        </p>
    </div>
    """
    payload = {
        "from": FROM_EMAIL,
        "to": [to_email],
        "subject": "Ваш код підтвердження",
        "html": html_body,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            if resp.status_code in (200, 201):
                logger.info("OTP sent to %s", to_email)
                return True
            logger.error("Resend error %s: %s", resp.status_code, resp.text)
            return False
    except Exception as e:
        logger.error("Failed to send OTP: %s", e)
        return False
