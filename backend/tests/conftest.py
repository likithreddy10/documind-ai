import os
import tempfile
from pathlib import Path

_root = Path(tempfile.mkdtemp(prefix='documind-tests-'))
os.environ['DATABASE_URL'] = f"sqlite:///{(_root / 'test.db').as_posix()}"
os.environ['UPLOAD_DIR'] = str(_root / 'uploads')
os.environ['SECRET_KEY'] = 'test-only-secret-key-with-more-than-32-characters'
os.environ['GEMINI_API_KEY'] = ''

import pytest
import numpy as np
from hashlib import sha256
from fastapi.testclient import TestClient
from sqlalchemy import delete
from app.main import app
from app.database import SessionLocal, Base, engine
from app.security import _requests
from app import documents, retrieval, chat


def test_vector(text):
    vector = np.zeros(128, dtype='float32')
    for word in text.lower().split():
        vector[int.from_bytes(sha256(word.encode()).digest()[:2], 'big') % 128] += 1
    if not vector.any():
        vector[0] = 1
    return vector / np.linalg.norm(vector)


@pytest.fixture
def client(monkeypatch):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        db.commit()
    _requests.clear()
    monkeypatch.setattr(documents, 'embed_passages', lambda texts: np.stack([test_vector(t) for t in texts]))
    monkeypatch.setattr(retrieval, 'embed_query', lambda q: np.stack([test_vector(q)]))
    # Substitute only the external generation provider for deterministic integration tests.
    monkeypatch.setattr(chat, 'generate', lambda q, evidence, **kwargs: (
        (evidence[0][0].text + ' [S1]', evidence[:1]) if evidence else
        ('I could not find a reliable answer in the uploaded documents.', [])))
    with TestClient(app) as test_client:
        yield test_client
