from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from hashlib import sha256
from pathlib import Path
import os
import secrets
import smtplib
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import get_settings
from .database import get_db
from .models import User, ResetToken
from .schemas import Register, Login, EmailRequest, ResetRequest
from .security import hasher, dummy_hash, verify_password, set_session, current_user, COOKIE, limit

router = APIRouter(prefix='/api/auth', tags=['authentication'])
settings = get_settings()


def public_user(user):
    return {'id': user.id, 'name': user.name, 'email': user.email}


@router.post('/register', status_code=201)
def register(data: Register, request: Request, response: Response, db: Session = Depends(get_db)):
    limit(request, 'auth', 15, 300)
    email = str(data.email).lower()
    user = User(name=data.name, email=email, password_hash=hasher.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'An account with this email already exists.') from None
    set_session(response, user)
    return public_user(user)


@router.post('/login')
def login(data: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    limit(request, 'auth', 15, 300)
    user = db.scalar(select(User).where(User.email == str(data.email).lower()))
    valid = verify_password(user.password_hash if user else dummy_hash, data.password)
    if not user or not valid:
        raise HTTPException(401, 'Invalid email or password.')
    set_session(response, user)
    return public_user(user)


@router.post('/logout')
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    try:
        user = current_user(request, db)
    except HTTPException:
        user = None
    if user:
        user.token_version += 1
        db.commit()
    response.delete_cookie(COOKIE, path='/', secure=settings.cookie_secure, httponly=True, samesite='lax')
    return {'ok': True}


@router.get('/me')
def me(user: User = Depends(current_user)):
    return public_user(user)


def deliver_reset(email: str, token: str):
    link = f'{settings.frontend_url.rstrip("/")}/reset-password?token={token}'
    message = EmailMessage()
    message['Subject'] = 'Reset your DOCUMIND AI password'
    message['From'] = settings.smtp_from or 'no-reply@localhost'
    message['To'] = email
    message.set_content(f'Use this link within 30 minutes to reset your password:\n{link}')
    if settings.smtp_host:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    elif settings.environment != 'production' and settings.reset_mailbox_dir:
        directory = Path(settings.reset_mailbox_dir)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f'{secrets.token_hex(12)}.eml'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            out.write(message.as_string())


@router.post('/forgot-password')
def forgot(data: EmailRequest, request: Request, db: Session = Depends(get_db)):
    limit(request, 'reset', 5, 900)
    user = db.scalar(select(User).where(User.email == str(data.email).lower()))
    if user and (settings.smtp_host or (settings.environment != 'production' and settings.reset_mailbox_dir)):
        token = secrets.token_urlsafe(40)
        db.execute(delete(ResetToken).where(ResetToken.user_id == user.id))
        db.add(ResetToken(user_id=user.id, digest=sha256(token.encode()).hexdigest(),
                          expires_at=datetime.now(timezone.utc) + timedelta(minutes=30)))
        db.commit()
        try:
            deliver_reset(user.email, token)
        except (OSError, smtplib.SMTPException):
            pass  # Keep the response identical for existing and unknown accounts.
    return {'message': 'If an account exists and email delivery is configured, a reset link will be sent.'}


@router.post('/reset-password')
def reset(data: ResetRequest, request: Request, db: Session = Depends(get_db)):
    limit(request, 'reset', 5, 900)
    digest = sha256(data.token.encode()).hexdigest()
    token = db.scalar(select(ResetToken).where(ResetToken.digest == digest))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not token or token.expires_at.replace(tzinfo=None) < now:
        raise HTTPException(400, 'This reset link is invalid or expired.')
    user = db.get(User, token.user_id)
    if not user:
        raise HTTPException(400, 'This reset link is invalid or expired.')
    user.password_hash = hasher.hash(data.password)
    user.token_version += 1
    db.execute(delete(ResetToken).where(ResetToken.user_id == user.id))
    db.commit()
    return {'ok': True}
