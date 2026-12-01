"""Transactional email delivery helper for OTP verification codes."""
from __future__ import annotations

from email.message import EmailMessage
import logging
import smtplib

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when sending a required transactional email fails."""


def send_password_reset_otp_email(to_email: str, otp: str, expires_minutes: int) -> None:
    """Send a 6-digit password reset OTP email via SMTP, or log it in non-production when SMTP is unset."""
    if not settings.SMTP_HOST:
        if settings.ENVIRONMENT.lower() == "production":
            raise EmailDeliveryError("Email service is not configured on the server.")
        logger.warning(
            "[DEV OTP] SMTP_HOST is not configured. Password reset OTP for %s is %s (expires in %d min).",
            to_email,
            otp,
            expires_minutes,
        )
        return

    from_addr = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or "noreply@rentmatch.ai"
    msg = EmailMessage()
    msg["Subject"] = f"{settings.PROJECT_NAME} Password Reset Code"
    msg["From"] = from_addr
    msg["To"] = to_email
    msg.set_content(
        f"Your {settings.PROJECT_NAME} password reset code is: {otp}\n\n"
        f"This code expires in {expires_minutes} minutes. "
        "If you did not request a password reset, you can safely ignore this email."
    )
    msg.add_alternative(
        f"""
        <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto; color: #18181b;">
          <h2 style="margin-bottom: 8px;">Reset your password</h2>
          <p style="font-size: 14px; color: #52525b;">
            Use the 6-digit verification code below to reset your {settings.PROJECT_NAME} password:
          </p>
          <div style="margin: 24px 0; padding: 16px; background: #f4f4f5; border-radius: 12px; text-align: center; font-family: monospace; font-size: 28px; font-weight: 700; letter-spacing: 6px;">
            {otp}
          </div>
          <p style="font-size: 12px; color: #71717a;">
            This code expires in {expires_minutes} minutes. If you didn&apos;t request this, you can safely ignore this message.
          </p>
        </div>
        """,
        subtype="html",
    )

    try:
        if settings.SMTP_PORT == 465 and not settings.SMTP_USE_TLS:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
    except Exception as exc:
        logger.exception("Failed to send password reset OTP email to %s", to_email)
        raise EmailDeliveryError("Unable to deliver verification email right now. Please try again.") from exc

