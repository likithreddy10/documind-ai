from io import BytesIO
from pathlib import Path
from uuid import uuid4
from email import policy
from email.parser import BytesParser
import re
from PIL import Image
import pymupdf
from docx import Document as WordDocument
from pptx import Presentation
from pptx.util import Inches
from fastapi.testclient import TestClient
from app.main import app
from app.extraction import validate_file, extract
from app import rag, extraction
from app.config import get_settings

PASSWORD = 'Example-password-123!'


def register(client, email='first@example.com'):
    return client.post('/api/auth/register', json={'name':'Test User', 'email':email, 'password':PASSWORD})


def pdf_bytes():
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), 'Your journey is scheduled for 26-Nov-2026. The departure location is Bengaluru. The train departure time is 08:30 AM.')
    data = pdf.tobytes()
    pdf.close()
    return data


def test_full_workflow_and_isolation(client):
    assert client.get('/api/documents').status_code == 401
    assert register(client).status_code == 201
    assert register(client).status_code == 409
    upload = client.post('/api/documents', files={'file':('ticket.pdf', pdf_bytes(), 'application/pdf')})
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert doc['status'] == 'processed' and doc['pages'] == 1
    session = client.post('/api/chat/sessions').json()
    answer = client.post(f"/api/chat/sessions/{session['id']}/ask", json={'question':'journey scheduled'})
    assert answer.status_code == 200, answer.text
    messages = answer.json()
    assert messages[1]['citations'][0]['document_name'] == 'ticket.pdf'
    citation = messages[1]['citations'][0]
    inspected = client.get(f"/api/citations/{citation['id']}")
    assert inspected.status_code == 200
    assert '26-Nov-2026' in inspected.json()['supporting_text']
    assert inspected.json()['question'] == 'journey scheduled'
    assert len(client.get(f"/api/chat/sessions/{session['id']}/messages").json()) == 2
    with TestClient(app) as other:
        assert register(other, 'other@example.com').status_code == 201
        assert other.get('/api/documents').json() == []
        assert other.get(f"/api/citations/{citation['id']}").status_code == 404
        assert other.get(f"/api/chat/sessions/{session['id']}/messages").status_code == 404
        assert other.delete(f"/api/documents/{doc['id']}").status_code == 404
        assert other.post(f"/api/chat/sessions/{session['id']}/ask", json={'question':'hello'}).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 200
    assert client.get(f"/api/citations/{citation['id']}").status_code == 404
    assert client.delete(f"/api/chat/sessions/{session['id']}").status_code == 200
    assert client.post('/api/auth/logout').status_code == 200
    assert client.post('/api/auth/login', json={'email':'first@example.com', 'password':'wrong'}).status_code == 401
    assert client.post('/api/auth/login', json={'email':'first@example.com', 'password':PASSWORD}).status_code == 200


def test_upload_validation_and_origin(client):
    register(client)
    assert client.post('/api/documents', files={'file':('bad.pdf', b'not a PDF', 'application/pdf')}).status_code == 400
    assert client.post('/api/documents', files={'file':('bad.pdf', pdf_bytes(), 'image/png')}).status_code == 400
    assert client.patch('/api/settings', json={'name':'Changed'}, headers={'Origin':'https://evil.example'}).status_code == 403
    session = client.post('/api/chat/sessions').json()
    assert client.post(f"/api/chat/sessions/{session['id']}/ask", json={'question':'hello'}).status_code == 400


def test_office_extraction(tmp_path):
    word = WordDocument(); word.add_paragraph('Departure is Bengaluru.'); word.add_table(rows=1, cols=1).cell(0,0).text = '08:30 AM'
    path = tmp_path / 'test.docx'; word.save(path)
    assert validate_file(path.name, None, path.read_bytes()) == '.docx'
    assert '08:30 AM' in extract(path, '.docx')[0][1]
    deck = Presentation(); slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text = 'Slide evidence'
    path = tmp_path / 'test.pptx'; deck.save(path)
    assert validate_file(path.name, None, path.read_bytes()) == '.pptx'
    assert extract(path, '.pptx') == [(1, 'Slide evidence')]


def test_no_evidence_never_calls_gemini():
    assert rag.generate('Unknown?', []) == (rag.NOT_FOUND, [])


def test_settings_and_account_deletion(client):
    register(client)
    assert client.patch('/api/settings', json={'name':'Updated User'}).json()['name'] == 'Updated User'
    assert client.post('/api/settings/password', json={'current_password':PASSWORD, 'new_password':'Another-password-123!'}).status_code == 200
    assert client.request('DELETE', '/api/settings', json={'password':'wrong'}).status_code == 400
    assert client.request('DELETE', '/api/settings', json={'password':'Another-password-123!'}).status_code == 200
    assert client.get('/api/auth/me').status_code == 401


def test_image_and_scanned_pdf_ocr(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, 'ocr', lambda image: 'Departure at Bengaluru')
    path = tmp_path / 'scan.png'
    Image.new('RGB', (200, 100), 'white').save(path)
    assert validate_file(path.name, 'image/png', path.read_bytes()) == '.png'
    assert extract(path, '.png') == [(1, 'Departure at Bengaluru')]
    pdf = pymupdf.open(); pdf.new_page()
    path = tmp_path / 'scan.pdf'; pdf.save(path); pdf.close()
    assert extract(path, '.pdf') == [(1, 'Departure at Bengaluru')]


def test_reset_token_is_single_use_and_not_returned(client, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), 'reset_mailbox_dir', str(tmp_path))
    monkeypatch.setattr(get_settings(), 'smtp_host', '')
    assert register(client).status_code == 201
    response = client.post('/api/auth/forgot-password', json={'email':'first@example.com'})
    assert response.status_code == 200
    mail = BytesParser(policy=policy.default).parsebytes(next(tmp_path.glob('*.eml')).read_bytes())
    token = re.search(r'token=([A-Za-z0-9_-]+)', mail.get_content()).group(1)
    assert token not in response.text
    body = {'token':token, 'password':'A-new-password-123!'}
    assert client.post('/api/auth/reset-password', json=body).status_code == 200
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/reset-password', json=body).status_code == 400
    assert client.post('/api/auth/login', json={'email':'first@example.com','password':body['password']}).status_code == 200
