
import hashlib
import json
import logging
import os
import secrets
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app import limits, models, security
from app.database import get_db

router = APIRouter()

NEEDED = ("RESEND_API_KEY", "RESEND_FROM", "FRONTEND_URL")


class Forgot(BaseModel):
    email: EmailStr


class Reset(BaseModel):
    token: str
    password: str


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def send_email(to, link):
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

    missing = [v for v in NEEDED if not os.getenv(v)]
    if missing:
        logging.error("Password reset disabled; set %s", ", ".join(missing))
        raise HTTPException(
            503,
            "Password reset email is not set up on this server.",
        )

    user = db.query(models.User).filter(
        models.User.email == body.email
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
