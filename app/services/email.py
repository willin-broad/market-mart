import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import get_settings

logger = logging.getLogger(__name__)


def send_password_reset_email(to: str, reset_url: str) -> None:
    cfg = get_settings()
    msg = MIMEMultipart("alternative")
    msg["Subject"] = "MarketMart — Password Reset"
    msg["From"] = cfg.EMAIL_HOST_USER
    msg["To"] = to

    body = (
        f"<p>Click the link below to reset your password. "
        f"It expires in 30 minutes.</p>"
        f"<p><a href='{reset_url}'>{reset_url}</a></p>"
    )
    msg.attach(MIMEText(body, "html"))

    try:
        with smtplib.SMTP(cfg.EMAIL_HOST, cfg.EMAIL_PORT) as server:
            if cfg.EMAIL_USE_TLS:
                server.starttls()
            server.login(cfg.EMAIL_HOST_USER, cfg.EMAIL_HOST_PASSWORD)
            server.sendmail(cfg.EMAIL_HOST_USER, to, msg.as_string())
        logger.info("Password reset email sent to %s", to)
    except Exception:
        logger.exception("Failed to send password reset email to %s", to)
        raise
