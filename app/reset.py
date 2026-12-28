
import hashlib
import json
import logging
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import brevo, limits, models, security
from app.database import get_db

router = APIRouter()

def missing_settings():
    if brevo.is_selected():
        needed = (*brevo.SETTINGS, "FRONTEND_URL")
    elif os.getenv("SMTP_HOST"):
        needed = ("SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "FRONTEND_URL")
    else:
        needed = ("RESEND_API_KEY", "RESEND_FROM", "FRONTEND_URL")
    return [v for v in needed if not os.getenv(v)]


def send_smtp(to, link):
    msg = EmailMessage()
    msg["From"], msg["To"] = os.getenv("SMTP_FROM"), to
    msg["Subject"] = "Reset your TaskFlow AI password"
    msg.set_content(f"Reset your password (expires in 30 minutes):\n{link}\n\nIgnore this if you did not ask.")
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST"), int(os.getenv("SMTP_PORT", "587")), timeout=20) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD"))
            smtp.send_message(msg)
    except Exception:
        logging.exception("SMTP password reset email failed")


class Forgot(BaseModel):
    email: EmailStr


class Reset(BaseModel):
    token: str
    password: str


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def send_email(to, link):
    if brevo.is_selected():
        return brevo.send_reset_email(to, link)
    if os.getenv("SMTP_HOST"):
        return send_smtp(to, link)
    payload = {
        "from": os.getenv("RESEND_FROM"),
        "to": [to],
        "subject": "Reset your TaskFlow AI password",
        "text": (
            "Reset your password (link expires in 30 minutes):\n"
            f"{link}\n\n"
            "Ignore this if you did not ask for it."
        ),
    }

    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {os.getenv('RESEND_API_KEY')}",
            "Content-Type": "application/json",
            "User-Agent": "taskflow-ai/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            logging.info("Password reset email sent. Resend status: %s", response.status)

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        logging.error(
            "Resend email API failed. Status: %s, Response: %s",
            exc.code,
            error_body,
        )

    except Exception:
        logging.exception("Password reset email failed")


@router.post("/forgot-password")
def forgot(body: Forgot, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    limits.check(f"forgot:{body.email.lower()}", 3)

    missing = missing_settings()
    if missing:
        logging.error("Password reset disabled; set %s", ", ".join(missing))
        raise HTTPException(
            503,
            "Password reset email is not set up on this server.",
        )

    user = db.query(models.User).filter(
        func.lower(models.User.email) == body.email.lower()
    ).first()

    T = models.ResetToken
    now = datetime.utcnow()

    if user and not db.query(T).filter(
        T.user_id == user.id,
        T.created_at > now - timedelta(minutes=1),
    ).first():

        token = secrets.token_urlsafe(32)

        db.add(
            T(
                user_id=user.id,
                token_hash=digest(token),
                created_at=now,
                expires_at=now + timedelta(minutes=30),
            )
        )
        db.commit()

        link = (
            f"{os.getenv('FRONTEND_URL').rstrip('/')}"
            f"/reset.html#token={token}"
        )

        tasks.add_task(send_email, user.email, link)

    return {
        "message": "If that email is registered, a reset link is on its way."
    }


@router.post("/reset-password")
def reset(body: Reset, db: Session = Depends(get_db)):
    if len(body.password) < 8 or len(body.password.encode()) > 72:
        raise HTTPException(400, "Use 8 to 72 characters.")

    T = models.ResetToken
    now = datetime.utcnow()

    row = db.query(T).filter(
        T.token_hash == digest(body.token)
    ).first()

    claimed = row and db.query(T).filter(
        T.id == row.id,
        T.used_at.is_(None),
        T.expires_at > now,
    ).update({"used_at": now})

    if not claimed:
        raise HTTPException(
            400,
            "This reset link is invalid or has expired. Request a new one.",
        )

    db.get(models.User, row.user_id).hashed_password = (
        security.hash_password(body.password)
    )

    db.query(T).filter(
        T.user_id == row.user_id,
        T.used_at.is_(None),
    ).update({"used_at": now})

    db.commit()

    return {"message": "Password updated. You can sign in now."}