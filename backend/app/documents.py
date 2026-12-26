from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import get_settings
from .database import get_db
from .models import User, Document, Chunk
from .security import current_user, limit
from .extraction import DocumentError, validate_file, extract, chunk_pages
from .retrieval import embed_passages
from fastapi import Request

router = APIRouter(prefix='/api/documents', tags=['documents'])
settings = get_settings()


def storage_path(name: str) -> Path:
    root = settings.upload_dir.resolve()
    path = (root / name).resolve()
    if path.parent != root:
        raise ValueError('Invalid storage path.')
    return path


def document_view(doc: Document):
    return {'id': doc.id, 'name': doc.name, 'kind': doc.kind, 'status': doc.status,
            'pages': doc.pages, 'created_at': doc.created_at}


def owned_document(db: Session, user_id: str, document_id: str) -> Document:
    doc = db.scalar(select(Document).where(Document.id == document_id, Document.user_id == user_id))
    if not doc:
        raise HTTPException(404, 'Document not found.')
    return doc


@router.get('')
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    docs = db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()))
    return [document_view(doc) for doc in docs]


@router.post('', status_code=201)
@router.post('/upload', status_code=201)
def upload(request: Request, file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(request, 'upload', 30, 300)
    name = (file.filename or '').replace('\\', '/').split('/')[-1][:255]
    data = file.file.read(settings.max_file_size_mb * 1024 * 1024 + 1)
    try:
        ext = validate_file(name, file.content_type, data)
    except DocumentError as exc:
        raise HTTPException(400, str(exc)) from None
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    storage_name = f'{uuid4().hex}{ext}'
    path = storage_path(storage_name)
    doc = Document(user_id=user.id, name=name, kind=ext[1:], storage_name=storage_name, status='extracting')
    db.add(doc)
    try:
        with path.open('xb') as output:
            output.write(data)
        db.commit()
        pages = extract(path, ext)
        parts = chunk_pages(pages)
        doc.pages = len(pages)
        doc.status = 'embedding'
        db.commit()
        vectors = embed_passages([text for _, _, text in parts])
        if len(vectors) != len(parts):
            raise ValueError('Embedding generation failed.')
        doc.status = 'indexing'
        db.commit()
        for (page, position, text), vector in zip(parts, vectors):
            db.add(Chunk(document_id=doc.id, page=page, position=position, text=text,
                         vector=vector.astype('float32').tobytes(), model=settings.embedding_model))
        doc.status = 'processed'
        db.commit()
        return document_view(doc)
    except Exception as exc:
        db.rollback()
        path.unlink(missing_ok=True)
        if doc.id:
            db.delete(doc)
            db.commit()
        detail = str(exc) if isinstance(exc, DocumentError) else 'Document processing failed. Check the backend setup and try again.'
        raise HTTPException(422, detail) from None


@router.get('/{document_id}')
def get_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return document_view(owned_document(db, user.id, document_id))


@router.get('/{document_id}/status')
def document_status(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user.id, document_id)
    return {'id': doc.id, 'status': doc.status, 'pages': doc.pages}


@router.delete('/{document_id}')
def delete_document(document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user.id, document_id)
    path = storage_path(doc.storage_name)
    db.delete(doc)
    db.commit()
    path.unlink(missing_ok=True)
    return {'ok': True}
