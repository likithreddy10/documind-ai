import json
import os
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import documents, retrieval, chat, rag
from app.config import get_settings
from test_workflow import register, pdf_bytes

real_embed_query = retrieval.embed_query


@pytest.mark.skipif(os.getenv('RUN_MODEL_TEST') != '1', reason='Downloads and runs the FastEmbed model')
def test_real_embeddings_with_simulated_gemini(client, monkeypatch):
    monkeypatch.setattr(documents, 'embed_passages', retrieval.embed_passages)
    monkeypatch.setattr(retrieval, 'embed_query', real_embed_query)
    monkeypatch.setattr(chat, 'generate', rag.generate)
    monkeypatch.setattr(get_settings(), 'gemini_api_key', 'test-provider-only')

    def generate_content(**kwargs):
        payload = json.loads(kwargs['contents'])
        assert kwargs['model'] == 'gemini-2.5-flash'
        if 'seat' in payload['question'].lower():
            answer = {'answer': rag.NOT_FOUND, 'source_ids': []}
        else:
            source = payload['evidence'][0]
            answer = {'answer': source['text'] + ' [' + source['id'] + ']', 'source_ids': [source['id']]}
        return SimpleNamespace(text=json.dumps(answer))

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(rag, 'gemini_client', lambda: fake_client)
    assert register(client).status_code == 201
    upload = client.post('/api/documents', files={'file':('ticket.pdf', pdf_bytes(), 'application/pdf')})
    assert upload.status_code == 201, upload.text
    session = client.post('/api/chat/sessions').json()
    endpoint = f"/api/chat/sessions/{session['id']}/ask"
    response = client.post(endpoint, json={'question':'When is the journey scheduled?'})
    assert response.status_code == 200, response.text
    citation = response.json()[1]['citations'][0]
    assert citation['similarity_score'] > 0
    assert client.get(f"/api/citations/{citation['id']}").json()['document_name'] == 'ticket.pdf'
    response = client.post(endpoint, json={'question':'What is my seat number?'})
    assert response.status_code == 200
    assert response.json()[1]['citations'] == []
