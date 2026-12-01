"""Transactional email delivery helper via Resend (with dev-log fallback)."""
from __future__ import annotations

import logging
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
    return "Property Owner" if (role or "").strip().lower() == "landlord" else "Tenant"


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
        "to": [to_email],
    }

    if template_id:
        # Omit `from` unless explicitly overridden so Resend uses the template's configured sender.
        if settings.RESEND_FROM_EMAIL:
            payload["from"] = settings.RESEND_FROM_EMAIL
        # Resend rejects mixing `template` with `html`/`text` in the same payload.
        payload["template"] = {
            "id": template_id,
            "variables": variables or {},
        }
        if subject:
            payload["subject"] = subject
    else:
        payload["from"] = settings.RESEND_FROM_EMAIL or "RentMatch AI <onboarding@resend.dev>"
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


def send_password_reset_otp_email(
    to_email: str,
    otp: str,
    expires_minutes: int,
    user_name: str = "there",
) -> None:
    """Send 6-digit password reset OTP email via Resend template or dev-log fallback."""
    if settings.RESEND_API_KEY:
        _send_via_resend(
            to_email,
            template_id=settings.RESEND_FORGET_OTP_TEMPLATE_ID,
            variables={"USER_NAME": user_name, "FORGET_OTP": otp},
            subject=None if settings.RESEND_FORGET_OTP_TEMPLATE_ID else f"{settings.PROJECT_NAME} Password Reset Code",
            text_body=(
                f"Hi {user_name},\n\n"
                f"Your {settings.PROJECT_NAME} password reset code is: {otp}\n\n"
                f"This code expires in {expires_minutes} minutes."
            ),
        )
        return

    if settings.ENVIRONMENT.lower() == "production":
        raise EmailDeliveryError("Email service is not configured on the server.")

    logger.warning(
        "[DEV OTP] RESEND_API_KEY is not configured. Forget OTP for %s (%s) is %s (expires in %d min).",
        to_email,
        user_name,
        otp,
        expires_minutes,
    )


def send_welcome_email(to_email: str, user_name: str, role: str | None) -> None:
    """Best-effort welcome email sent on signup via Resend template or dev-log fallback."""
    account_type = format_account_type(role)
    try:
        if settings.RESEND_API_KEY:
            _send_via_resend(
                to_email,
                template_id=settings.RESEND_WELCOME_TEMPLATE_ID,
                variables={"USER_NAME": user_name, "ACCOUNT_TYPE": account_type},
                subject=None if settings.RESEND_WELCOME_TEMPLATE_ID else f"Welcome to {settings.PROJECT_NAME}!",
                text_body=f"Hi {user_name}, welcome to {settings.PROJECT_NAME}! Your {account_type} account is ready.",
            )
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
