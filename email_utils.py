import secrets
import time
import logging
import html as html_mod
import httpx

from config import RESEND_API_KEY, FROM_EMAIL

logger = logging.getLogger(__name__)

OTP_EXPIRY_SECONDS = 300  # 5 minutes
MAX_OTP_REQUESTS = 5  # per user within the cooldown window
OTP_RATE_WINDOW = 600  # 10-minute sliding window for rate limiting

# In-memory store: {telegram_user_id: {"code": str, "email": str, "expires": float}}
_otp_store: dict[int, dict] = {}
# Rate-limit tracker: {telegram_user_id: [timestamp, ...]}
_otp_rate: dict[int, list[float]] = {}


def _generate_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def is_rate_limited(tg_id: int) -> bool:
    now = time.time()
    timestamps = _otp_rate.get(tg_id, [])
    timestamps = [t for t in timestamps if now - t < OTP_RATE_WINDOW]
    _otp_rate[tg_id] = timestamps
    return len(timestamps) >= MAX_OTP_REQUESTS


def create_otp(tg_id: int, email: str) -> str:
    now = time.time()
    timestamps = _otp_rate.get(tg_id, [])
    timestamps = [t for t in timestamps if now - t < OTP_RATE_WINDOW]
    timestamps.append(now)
    _otp_rate[tg_id] = timestamps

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
    safe_name = html_mod.escape(name) if name else ""
    greeting = f"Hola, {safe_name}" if safe_name else "Estimado/a colaborador/a"
    html_body = f"""
    <div style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; max-width: 500px; margin: 0 auto; padding: 30px; background: #ffffff; border-radius: 12px; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
        <div style="text-align: center; margin-bottom: 30px;">
            <h1 style="color: #1f2937; margin: 0; font-size: 24px; font-weight: 600;">🔐 Sistema de Credenciales</h1>
        </div>
        
        <h2 style="color: #374151; font-size: 18px; margin-bottom: 16px;">{greeting},</h2>
        
        <p style="color: #6b7280; font-size: 16px; line-height: 1.5; margin-bottom: 24px;">
            Su código de verificación para acceder al sistema de credenciales corporativas:
        </p>
        
        <div style="background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%); border-radius: 12px; padding: 24px; text-align: center; margin: 24px 0; box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);">
            <span style="font-size: 32px; font-weight: bold; color: #ffffff; letter-spacing: 8px; font-family: 'Courier New', monospace;">{code}</span>
        </div>
        
        <div style="background: #fef3c7; border-left: 4px solid #f59e0b; padding: 16px; border-radius: 6px; margin: 20px 0;">
            <p style="color: #92400e; font-size: 14px; margin: 0; font-weight: 500;">
                ⏰ Este código es válido por 5 minutos únicamente
            </p>
        </div>
        
        <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 24px 0;">
        
        <div style="background: #f9fafb; padding: 16px; border-radius: 8px;">
            <p style="color: #6b7280; font-size: 12px; margin: 0; text-align: center;">
                🔒 <strong>Seguridad:</strong> Si no solicitó este código, ignore este mensaje.<br>
                Para soporte técnico, contacte al administrador del sistema.
            </p>
        </div>
    </div>
    """
    payload = {
        "from": FROM_EMAIL,
        "to": [to_email],
        "subject": "🔐 Código de Verificación - Sistema de Credenciales",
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
