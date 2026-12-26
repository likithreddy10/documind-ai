from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .database import get_db
from .models import User, Document, ChatSession
from .security import current_user, verify_password, hasher, set_session, COOKIE, settings, limit
from .auth import public_user
from .schemas import SettingsUpdate, PasswordChange, DeleteAccount
from .documents import storage_path, document_view
from .chat import session_view

router = APIRouter(tags=['account'])


@router.get('/api/dashboard/stats')
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    docs = list(db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())))
    sessions = list(db.scalars(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc())))
    return {'total_documents': len(docs), 'total_conversations': len(sessions),
            'documents': [document_view(d) for d in docs], 'sessions': [session_view(db, s) for s in sessions]}


@router.get('/api/settings')
def get_account(user: User = Depends(current_user)):
    return public_user(user)


@router.patch('/api/settings')
def update_account(data: SettingsUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(data.name.strip()) < 2:
        raise HTTPException(400, 'Enter your full name.')
    user.name = data.name.strip()
    db.commit()
    return public_user(user)


@router.post('/api/settings/password')
def change_password(data: PasswordChange, request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(request, 'account-security', 10, 900)
    if not verify_password(user.password_hash, data.current_password):
        raise HTTPException(400, 'Current password is incorrect.')
    user.password_hash = hasher.hash(data.new_password)
    user.token_version += 1
    db.commit()
    set_session(response, user)
    return {'ok': True}


@router.delete('/api/settings')
def delete_account(data: DeleteAccount, request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(request, 'account-security', 10, 900)
    if not verify_password(user.password_hash, data.password):
        raise HTTPException(400, 'Password is incorrect.')
    paths = [storage_path(name) for name in db.scalars(select(Document.storage_name).where(Document.user_id == user.id))]
    db.delete(user)
    db.commit()
    for path in paths:
        path.unlink(missing_ok=True)
    response.delete_cookie(COOKIE, path='/', secure=settings.cookie_secure, httponly=True, samesite='lax')
    return {'ok': True}
