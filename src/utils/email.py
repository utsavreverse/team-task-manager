from email.message import EmailMessage
import smtplib
import structlog
import ssl

from src.core.config import get_settings


settings = get_settings()
logger = structlog.get_logger()


def send_email(subject: str, recipient: str, html_content: str, text_content: str = ""):
    """Utility function to send a multi-part HTML email."""

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = str(settings.SMTP_EMAIL)
    msg["To"] = recipient
    msg.set_content(text_content)
    msg.add_alternative(html_content, subtype="html")

    context = ssl.create_default_context()
    try:
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls(context=context)
            server.login(settings.SMTP_EMAIL, settings.SMTP_PASSWORD)
            server.send_message(msg)

        logger.info("Email sent successfully", recipient=recipient)

    except Exception as exc:
        logger.error("Email delivery failed", error=str(exc), recipient=recipient)
        raise exc
