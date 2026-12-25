import hashlib, logging, os, secrets, smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app import limits, models, security
from app.database import get_db

router = APIRouter()
NEEDED = ("SMTP_HOST", "SMTP_FROM", "FRONTEND_URL")

class Forgot(BaseModel):
    email: EmailStr

class Reset(BaseModel):
    token: str
    password: str

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def send_email(to, link):
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Reset your TaskFlow AI password", os.getenv("SMTP_FROM"), to
    msg.set_content(f"Reset your password (link expires in 30 minutes):\n{link}\n\nIgnore this if you did not ask for it.")
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST"), int(os.getenv("SMTP_PORT", "587")), timeout=15) as s:
            s.starttls()
            if os.getenv("SMTP_USER"):
                s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
            s.send_message(msg)
    except Exception:
        logging.exception("Password reset email failed")

@router.post("/forgot-password")
def forgot(body: Forgot, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    limits.check(f"forgot:{body.email.lower()}", 3)
    missing = [v for v in NEEDED if not os.getenv(v)]
    if missing:
        logging.error("Password reset disabled; set %s", ", ".join(missing))
        raise HTTPException(503, "Password reset email is not set up on this server.")
    user = db.query(models.User).filter(models.User.email == body.email).first()
    T = models.ResetToken
    now = datetime.utcnow()
    if user and not db.query(T).filter(T.user_id == user.id, T.created_at > now - timedelta(minutes=1)).first():
        token = secrets.token_urlsafe(32)
        db.add(T(user_id=user.id, token_hash=digest(token), created_at=now, expires_at=now + timedelta(minutes=30)))
        db.commit()
        tasks.add_task(send_email, user.email, f"{os.getenv('FRONTEND_URL').rstrip('/')}/reset.html#token={token}")
    return {"message": "If that email is registered, a reset link is on its way."}

@router.post("/reset-password")
def reset(body: Reset, db: Session = Depends(get_db)):
    if len(body.password) < 8 or len(body.password.encode()) > 72:
        raise HTTPException(400, "Use 8 to 72 characters.")
    T = models.ResetToken
    now = datetime.utcnow()
    row = db.query(T).filter(T.token_hash == digest(body.token)).first()
    claimed = row and db.query(T).filter(T.id == row.id, T.used_at.is_(None), T.expires_at > now).update({"used_at": now})
    if not claimed:
        raise HTTPException(400, "This reset link is invalid or has expired. Request a new one.")
    db.get(models.User, row.user_id).hashed_password = security.hash_password(body.password)
    db.query(T).filter(T.user_id == row.user_id, T.used_at.is_(None)).update({"used_at": now})
    db.commit()
    return {"message": "Password updated. You can sign in now."}
