"""User-facing texts in Spanish (LATAM) and English (Asia: PH, ID, TH).

The language of a conversation is chosen at /start from the Telegram language
and, once the email is found, overridden by the sheet's language column (COL_LANG)
when the row has one. MarkdownV2 texts are escaped; credential blocks are HTML.
"""

DEFAULT_LANG = "es"

# Telegram language codes that get English; anything else (es, pt, ru, none...) keeps Spanish.
_ENGLISH_CODES = {"en", "fil", "tl", "id", "in", "th", "ms"}

TEXT = {
    "es": {
        "start": (
            "👋 *¡Bienvenido al Sistema de Credenciales Corporativas\\!*\n\n"
            "🔐 Para acceder a sus credenciales de acceso, por favor ingrese su correo electrónico corporativo:"
        ),
        "cancel": "❌ *Operación cancelada*\n\nPara comenzar nuevamente, use /start",
        "bad_email": "❌ *Formato de correo inválido*\n\nPor favor, ingrese un correo electrónico válido:",
        "checking": "🔄 *Verificando información\\.\\.\\.*",
        "sheet_error": (
            "❌ *Error de conexión con el sistema*\n\n"
            "Por favor, inténtelo más tarde o contacte al administrador\\."
        ),
        "not_found": (
            "❌ *Correo no encontrado*\n\n"
            "Este correo electrónico no está registrado en el sistema\\. "
            "Por favor, contacte al administrador\\."
        ),
        "inactive": (
            "⛔ *Cuenta inactiva*\n\n"
            "Su cuenta se encuentra desactivada\\. Por favor, contacte al administrador\\."
        ),
        "send_failed": (
            "❌ *Error al enviar el código*\n\n"
            "No se pudo enviar el código de verificación\\. "
            "Por favor, inténtelo más tarde o contacte al administrador\\."
        ),
        "code_sent": (
            "📧 *Código de verificación enviado*\n\n"
            "📬 Se ha enviado un código de 6 dígitos a: `{email}`\n\n"
            "🔢 Por favor, ingrese el código recibido:\n"
            "_\\(El código es válido por 5 minutos\\)_"
        ),
        "bad_code": "❌ *Código incorrecto o expirado*\n\n🔄 Para intentar nuevamente, use: /start",
        "no_credentials": (
            "✅ *Verificación completada*\n\n"
            "⚠️ No se encontraron credenciales para su cuenta\\. "
            "Por favor, contacte al administrador\\."
        ),
        "format_error": "❌ *Error al preparar las credenciales*\n\nPor favor, contacte al administrador\\.",
        # HTML (credential messages)
        "cred_header": "✅ <b>¡Verificación exitosa!</b>\n\n🔑 <b>Sus credenciales de acceso:</b>\n\n",
        "cred_footer": "\n\n🔒 <i>Mantenga esta información segura y no la comparta.</i>",
        "cred_title": "Credencial",
        "cred_link": "Enlace",
        "cred_login": "Usuario",
        "cred_password": "Contraseña",
        # email
        "mail_subject": "🔐 Código de Verificación - Sistema de Credenciales",
        "mail_title": "🔐 Sistema de Credenciales",
        "mail_hello": "Hola, {name}",
        "mail_hello_anon": "Estimado/a colaborador/a",
        "mail_intro": "Su código de verificación para acceder al sistema de credenciales corporativas:",
        "mail_text": "Su código de verificación para acceder al sistema de credenciales corporativas es: {code}",
        "mail_expiry": "Este código es válido por 5 minutos únicamente",
        "mail_ignore": "Si no solicitó este código, ignore este mensaje.",
        "mail_security": "Seguridad:",
        "mail_support": "Para soporte técnico, contacte al administrador del sistema.",
    },
    "en": {
        "start": (
            "👋 *Welcome to the Corporate Credentials System\\!*\n\n"
            "🔐 To get your login details, please enter your email address:"
        ),
        "cancel": "❌ *Cancelled*\n\nTo start again, use /start",
        "bad_email": "❌ *Invalid email format*\n\nPlease enter a valid email address:",
        "checking": "🔄 *Checking\\.\\.\\.*",
        "sheet_error": (
            "❌ *Connection error*\n\n"
            "Please try again later or contact your administrator\\."
        ),
        "not_found": (
            "❌ *Email not found*\n\n"
            "This email is not registered in the system\\. "
            "Please contact your administrator\\."
        ),
        "inactive": (
            "⛔ *Account inactive*\n\n"
            "Your account is deactivated\\. Please contact your administrator\\."
        ),
        "send_failed": (
            "❌ *Could not send the code*\n\n"
            "The verification code could not be sent\\. "
            "Please try again later or contact your administrator\\."
        ),
        "code_sent": (
            "📧 *Verification code sent*\n\n"
            "📬 A 6\\-digit code was sent to: `{email}`\n\n"
            "🔢 Please enter the code:\n"
            "_\\(The code is valid for 5 minutes\\)_"
        ),
        "bad_code": "❌ *Wrong or expired code*\n\n🔄 To try again, use: /start",
        "no_credentials": (
            "✅ *Verification complete*\n\n"
            "⚠️ No login details were found for your account\\. "
            "Please contact your administrator\\."
        ),
        "format_error": "❌ *Could not prepare your login details*\n\nPlease contact your administrator\\.",
        "cred_header": "✅ <b>Verification successful!</b>\n\n🔑 <b>Your login details:</b>\n\n",
        "cred_footer": "\n\n🔒 <i>Keep this information safe and do not share it.</i>",
        "cred_title": "Account",
        "cred_link": "Link",
        "cred_login": "Login",
        "cred_password": "Password",
        "mail_subject": "🔐 Verification Code - Credentials System",
        "mail_title": "🔐 Credentials System",
        "mail_hello": "Hello, {name}",
        "mail_hello_anon": "Hello",
        "mail_intro": "Your verification code for the corporate credentials system:",
        "mail_text": "Your verification code for the corporate credentials system is: {code}",
        "mail_expiry": "This code is valid for 5 minutes only",
        "mail_ignore": "If you did not request this code, ignore this message.",
        "mail_security": "Security:",
        "mail_support": "For technical support, contact your system administrator.",
    },
}


def telegram_lang(language_code: str | None) -> str:
    """Conversation language from the Telegram app language; Spanish by default."""
    base = (language_code or "").lower().split("-")[0]
    return "en" if base in _ENGLISH_CODES else DEFAULT_LANG


def sheet_lang(value: str | None) -> str | None:
    """The sheet's language column: 'en'/'English' or 'es'/'Español'; anything else is ignored."""
    base = str(value or "").strip().lower()[:2]
    return base if base in TEXT else None
