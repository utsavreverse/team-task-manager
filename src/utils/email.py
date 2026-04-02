from email.message import EmailMessage
import smtplib
import structlog
import ssl

from src.core.config import get_settings


settings = get_settings()
logger = structlog.get_logger()


def send_email(subject: str, recipient: str, html_content: str, text_content: str = ""):
    """Utility function to send a multi-part HTML email."""

    # Get the instance of EmailMessage and set the necessary headers and content for the email
    msg = EmailMessage()

    msg["Subject"] = subject  # Subject of the email
    msg["From"] = str(settings.SMTP_EMAIL)  # Sender email address
    msg["To"] = recipient  # Recipient email address

    # Set the plain text content of the email (fallback for email clients that do not support HTML)
    msg.set_content(text_content)
    msg.add_alternative(html_content, subtype="html")

    # Create a secure SSL context
    context = ssl.create_default_context()

    try:
        # Establish a connection to the SMTP server
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls(
                context=context
            )  # Upgrade the connection to a secure encrypted SSL/TLS connection
            server.login(
                settings.SMTP_EMAIL, settings.SMTP_PASSWORD
            )  # Authenticate with the SMTP server
            server.send_message(msg)  # Send the email message

        # Log the successful email sending event with the recipient's email address
        logger.info("Email sent successfully", recipient=recipient)

    except Exception as exc:
        # Log the email sending failure event with the recipient's email address and the error message
        logger.error("Email delivery failed", error=str(exc), recipient=recipient)

        raise exc
