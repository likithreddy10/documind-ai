from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque
from threading import Lock
import time
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from .config import get_settings
from .database import get_db
from .models import User

settings = get_settings()
hasher = PasswordHasher()
dummy_hash = hasher.hash('unused-constant-for-timing')
COOKIE = 'documind_session'
_requests = defaultdict(deque)
_lock = Lock()


def verify_password(stored: str, password: str) -> bool:
    try:
        return hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False


def set_session(response: Response, user: User):
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    token = jwt.encode({'sub': user.id, 'ver': user.token_version, 'exp': expires}, settings.secret_key, algorithm='HS256')
    response.set_cookie(COOKIE, token, httponly=True, secure=settings.cookie_secure, samesite='lax',
                        max_age=settings.access_token_expire_minutes * 60, path='/')


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    try:
        claims = jwt.decode(request.cookies.get(COOKIE, ''), settings.secret_key, algorithms=['HS256'])
        user = db.get(User, claims['sub'])
        if user is None or user.token_version != claims['ver']:
            raise ValueError()
        return user
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(401, 'Please sign in to continue.') from None


def limit(request: Request, category: str, count: int, seconds: int):
    key = (category, request.client.host if request.client else 'unknown')
    t = time.monotonic()
    with _lock:
        if len(_requests) > 10000:
            for old in list(_requests):
                if not _requests[old] or t - _requests[old][-1] > 3600:
                    del _requests[old]
        q = _requests[key]
        while q and t - q[0] >= seconds:
            q.popleft()
        if len(q) >= count:
            raise HTTPException(429, 'Too many requests. Please try again later.', headers={'Retry-After': str(seconds)})
        q.append(t)
