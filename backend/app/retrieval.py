from functools import lru_cache
from threading import Lock
import numpy as np
import faiss
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import get_settings
from .models import Chunk, Document

settings = get_settings()
_embedding_lock = Lock()


@lru_cache(maxsize=1)
def embedding_model():
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=settings.embedding_model, cache_dir=settings.embedding_cache_dir)


def normalize(vectors) -> np.ndarray:
    array = np.ascontiguousarray(vectors, dtype='float32')
    if array.ndim != 2 or not len(array):
        raise ValueError('Invalid embedding output.')
    faiss.normalize_L2(array)
    return array


def embed_passages(texts: list[str]) -> np.ndarray:
    with _embedding_lock:
        return normalize(list(embedding_model().passage_embed(texts)))


def embed_query(question: str) -> np.ndarray:
    with _embedding_lock:
        return normalize(list(embedding_model().query_embed([question])))


def search(db: Session, user_id: str, question: str) -> list[tuple[Chunk, Document, float]]:
    rows = db.execute(select(Chunk, Document).join(Document, Chunk.document_id == Document.id).where(
        Document.user_id == user_id, Document.status == 'processed', Chunk.model == settings.embedding_model
    )).all()
    if not rows:
        return []
    vectors = normalize(np.stack([np.frombuffer(chunk.vector, dtype='float32') for chunk, _ in rows]))
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    query = embed_query(question)
    scores, indices = index.search(query, min(settings.top_k, len(rows)))
    return [(rows[i][0], rows[i][1], float(score)) for score, i in zip(scores[0], indices[0])
            if i >= 0 and score >= settings.relevance_threshold]
