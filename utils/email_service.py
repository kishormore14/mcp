import os
import smtplib

from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()


def send_email(
    recipient: str,
    subject: str,
    body: str
) -> dict:

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")

    # Validate configuration
    if not smtp_user or not smtp_password:
        return {
            "success": False,
            "message": "Gmail SMTP credentials are missing."
        }

    if not recipient or "@" not in recipient:
        return {
            "success": False,
            "message": "Invalid recipient email address."
        }

    if not subject.strip() or not body.strip():
        return {
            "success": False,
            "message": "Email subject and body are required."
        }

    message = EmailMessage()

    message["From"] = smtp_user
    message["To"] = recipient
    message["Subject"] = subject

    message.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:

            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(smtp_user, smtp_password)

            server.send_message(message)

        return {
            "success": True,
            "message": "Email sent successfully.",
            "recipient": recipient,
            "subject": subject
        }

    except (smtplib.SMTPException, OSError) as error:
        return {
            "success": False,
            "message": f"Email sending failed: {error}"
        }
