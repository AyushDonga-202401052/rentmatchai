"""Transactional email delivery helper via Resend (with SMTP and dev-log fallbacks)."""
from __future__ import annotations

from email.message import EmailMessage
import logging
import smtplib
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_EMAILS_URL = "https://api.resend.com/emails"


class EmailDeliveryError(RuntimeError):
    """Raised when sending a required transactional email fails."""


def format_user_name(first_name: str | None, last_name: str | None = None) -> str:
    """Builds a clean display name for email template {{{USER_NAME}}} variables."""
    parts = [p.strip() for p in (first_name, last_name) if p and p.strip() and p.strip() != "User"]
    return " ".join(parts) or "there"


def format_account_type(role: str | None) -> str:
    """Maps internal account role ('tenant' | 'landlord') to email template {{{ACCOUNT_TYPE}}}."""
    return "property owner" if role == "landlord" else "tenant"


def _send_via_resend(
    to_email: str,
    *,
    template_id: str | None = None,
    variables: dict[str, Any] | None = None,
    subject: str | None = None,
    text_body: str | None = None,
    html_body: str | None = None,
) -> None:
    payload: dict[str, Any] = {
        "from": settings.RESEND_FROM_EMAIL,
        "to": [to_email],
    }
    if template_id:
        # Resend rejects mixing `template` with `html`/`text` in the same payload.
        payload["template"] = {
            "id": template_id,
            "variables": variables or {},
        }
        if subject:
            payload["subject"] = subject
    else:
        payload["subject"] = subject or settings.PROJECT_NAME
        if text_body:
            payload["text"] = text_body
        if html_body:
            payload["html"] = html_body

    try:
        resp = httpx.post(
            RESEND_EMAILS_URL,
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=10.0,
        )
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error("Resend API error (%s) for %s: %s", exc.response.status_code, to_email, exc.response.text)
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.") from exc
    except Exception as exc:
        logger.exception("Resend request failed for %s", to_email)
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.") from exc


def _send_via_smtp(to_email: str, subject: str, text_body: str, html_body: str) -> None:
    from_addr = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or "noreply@rentmatch.ai"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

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
        logger.exception("SMTP delivery failed for %s", to_email)
        raise EmailDeliveryError("Unable to deliver email right now. Please try again.") from exc


def send_password_reset_otp_email(
    to_email: str,
    otp: str,
    expires_minutes: int,
    user_name: str = "there",
) -> None:
    """Send 6-digit password reset OTP email via Resend template, SMTP, or dev-log fallback."""
    subject = f"{settings.PROJECT_NAME} Password Reset Code"
    text_body = (
        f"Hi {user_name},\n\n"
        f"Your {settings.PROJECT_NAME} password reset code is: {otp}\n\n"
        f"This code expires in {expires_minutes} minutes. "
        "If you did not request a password reset, you can safely ignore this email."
    )
    html_body = (
        f"<div style=\"font-family: sans-serif; max-width: 480px; margin: 0 auto; color: #18181b;\">"
        f"<h2 style=\"margin-bottom: 8px;\">Reset your password</h2>"
        f"<p style=\"font-size: 14px; color: #52525b;\">Hi {user_name}, use this 6-digit code to reset your password:</p>"
        f"<div style=\"margin: 24px 0; padding: 16px; background: #f4f4f5; border-radius: 12px; text-align: center; font-family: monospace; font-size: 28px; font-weight: 700; letter-spacing: 6px;\">{otp}</div>"
        f"<p style=\"font-size: 12px; color: #71717a;\">Expires in {expires_minutes} minutes.</p>"
        f"</div>"
    )

    if settings.RESEND_API_KEY:
        _send_via_resend(
            to_email,
            template_id=settings.RESEND_FORGET_OTP_TEMPLATE_ID,
            variables={"USER_NAME": user_name, "FORGET_OTP": otp},
            subject=None if settings.RESEND_FORGET_OTP_TEMPLATE_ID else subject,
            text_body=text_body,
            html_body=html_body,
        )
        return

    if settings.SMTP_HOST:
        _send_via_smtp(to_email, subject, text_body, html_body)
        return

    if settings.ENVIRONMENT.lower() == "production":
        raise EmailDeliveryError("Email service is not configured on the server.")

    logger.warning(
        "[DEV OTP] Email provider not configured. Forget OTP for %s (%s) is %s (expires in %d min).",
        to_email,
        user_name,
        otp,
        expires_minutes,
    )


def send_welcome_email(to_email: str, user_name: str, role: str | None) -> None:
    """Best-effort welcome email sent on signup via Resend template, SMTP, or dev-log fallback."""
    account_type = format_account_type(role)
    subject = f"Welcome to {settings.PROJECT_NAME}!"
    text_body = (
        f"Hi {user_name},\n\n"
        f"Welcome to {settings.PROJECT_NAME}! Your {account_type} account is ready."
    )
    html_body = (
        f"<div style=\"font-family: sans-serif; max-width: 480px; margin: 0 auto; color: #18181b;\">"
        f"<h2>Welcome to {settings.PROJECT_NAME}, {user_name}!</h2>"
        f"<p style=\"font-size: 14px; color: #52525b;\">Your {account_type} account is all set up.</p>"
        f"</div>"
    )

    try:
        if settings.RESEND_API_KEY:
            _send_via_resend(
                to_email,
                template_id=settings.RESEND_WELCOME_TEMPLATE_ID,
                variables={"USER_NAME": user_name, "ACCOUNT_TYPE": account_type},
                subject=None if settings.RESEND_WELCOME_TEMPLATE_ID else subject,
                text_body=text_body,
                html_body=html_body,
            )
            return

        if settings.SMTP_HOST:
            _send_via_smtp(to_email, subject, text_body, html_body)
            return

        if settings.ENVIRONMENT.lower() != "production":
            logger.info(
                "[DEV WELCOME EMAIL] To: %s | USER_NAME=%s | ACCOUNT_TYPE=%s",
                to_email,
                user_name,
                account_type,
            )
    except Exception:
        logger.warning("Best-effort welcome email failed for %s", to_email, exc_info=True)
