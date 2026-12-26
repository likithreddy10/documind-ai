from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from .models import User, Document, Chunk, ChatSession, Message, Citation
from .schemas import Question
from .security import current_user, limit
from .retrieval import search
from .rag import generate

router = APIRouter(prefix='/api/chat/sessions', tags=['chat'])


def owned_session(db: Session, user_id: str, session_id: str):
    session = db.scalar(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    if not session:
        raise HTTPException(404, 'Conversation not found.')
    return session


def citation_view(citation: Citation, chunk: Chunk, doc: Document):
    return {'id': citation.id, 'document_id': doc.id, 'document_name': doc.name, 'kind': doc.kind,
            'page': chunk.page, 'chunk_id': chunk.id, 'supporting_text': chunk.text, 'similarity_score': citation.score}


def message_view(db: Session, message: Message):
    rows = db.execute(select(Citation, Chunk, Document).join(Chunk, Citation.chunk_id == Chunk.id)
        .join(Document, Chunk.document_id == Document.id).where(Citation.message_id == message.id)).all()
    return {'id': message.id, 'role': message.role, 'text': message.text, 'created_at': message.created_at,
            'citations': [citation_view(c, chunk, doc) for c, chunk, doc in rows]}


def session_view(db: Session, session: ChatSession):
    from sqlalchemy import func
    count = db.scalar(select(func.count()).select_from(Message).where(Message.session_id == session.id))
    return {'id': session.id, 'title': session.title, 'created_at': session.created_at, 'message_count': count}


@router.get('')
def list_sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [session_view(db, s) for s in db.scalars(select(ChatSession).where(ChatSession.user_id == user.id)
        .order_by(ChatSession.created_at.desc()))]


@router.post('', status_code=201)
def create_session(user: User = Depends(current_user), db: Session = Depends(get_db)):
    session = ChatSession(user_id=user.id)
    db.add(session)
    db.commit()
    return session_view(db, session)


@router.get('/{session_id}/messages')
def messages(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned_session(db, user.id, session_id)
    return [message_view(db, m) for m in db.scalars(select(Message).where(Message.session_id == session_id)
        .order_by(Message.created_at, Message.id))]


@router.get('/{session_id}')
def get_session(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return session_view(db, owned_session(db, user.id, session_id))


@router.post('/{session_id}/ask')
@router.post('/{session_id}/messages')
def ask(session_id: str, data: Question, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(request, 'ask', 30, 300)
    session = owned_session(db, user.id, session_id)
    doc = db.scalar(select(Document.id).where(Document.user_id == user.id, Document.status == 'processed').limit(1))
    if not doc:
        raise HTTPException(400, 'Please upload a document before asking a question.')
    try:
        previous = db.scalar(select(Message).where(Message.session_id == session.id, Message.role == 'user')
            .order_by(Message.created_at.desc()).limit(1))
        context = previous.text if previous and len(data.question.split()) <= 6 else None
        query = f'{data.question}\nPrevious question: {context}' if context else data.question
        evidence = search(db, user.id, query)
        answer, sources = generate(data.question, evidence, previous_question=context)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc) if str(exc).startswith('Gemini is not configured') else 'The AI service is unavailable. Please try again.') from None
    except Exception:
        raise HTTPException(503, 'The AI service is unavailable. Check the backend configuration and try again.') from None
    question = Message(session_id=session.id, role='user', text=data.question)
    response = Message(session_id=session.id, role='assistant', text=answer)
    db.add_all([question, response])
    if session.title == 'New conversation':
        session.title = data.question[:100]
    db.flush()
    for chunk, _, score in sources:
        db.add(Citation(message_id=response.id, chunk_id=chunk.id, score=score))
    db.commit()
    return [message_view(db, question), message_view(db, response)]


@router.delete('/{session_id}')
def delete_session(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    session = owned_session(db, user.id, session_id)
    db.delete(session)
    db.commit()
    return {'ok': True}


citations = APIRouter(prefix='/api/citations', tags=['citations'])


@citations.get('/{citation_id}')
def get_citation(citation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.execute(select(Citation, Chunk, Document, Message).join(Chunk, Citation.chunk_id == Chunk.id)
        .join(Document, Chunk.document_id == Document.id).join(Message, Citation.message_id == Message.id)
        .join(ChatSession, Message.session_id == ChatSession.id)
        .where(Citation.id == citation_id, ChatSession.user_id == user.id, Document.user_id == user.id)).first()
    if not row:
        raise HTTPException(404, 'Citation not found.')
    citation, chunk, doc, message = row
    previous = db.scalar(select(Message).where(Message.session_id == message.session_id, Message.role == 'user',
        Message.created_at <= message.created_at).order_by(Message.created_at.desc()).limit(1))
    return {**citation_view(citation, chunk, doc), 'question': previous.text if previous else '', 'answer': message.text}
