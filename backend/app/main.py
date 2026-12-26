from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .config import get_settings
from .database import Base, engine
from . import models, auth, documents, chat, account

settings = get_settings()


@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(bind=engine)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title='DOCUMIND AI', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url.rstrip('/')], allow_credentials=True,
                   allow_methods=['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS'], allow_headers=['Content-Type'])


@app.middleware('http')
async def protect_browser_requests(request: Request, call_next):
    if request.url.path in {'/api/documents', '/api/documents/upload'} and request.method == 'POST':
        length = request.headers.get('content-length')
        if length:
            try:
                if int(length) > settings.max_file_size_mb * 1024 * 1024 + 1024 * 1024:
                    return JSONResponse(status_code=413, content={'detail': 'Upload exceeds the file size limit.'})
            except ValueError:
                return JSONResponse(status_code=400, content={'detail': 'Invalid request size.'})
    origin = request.headers.get('origin')
    allowed = {settings.frontend_url.rstrip('/'), settings.backend_url.rstrip('/')}
    if request.method not in {'GET', 'HEAD', 'OPTIONS'} and origin and origin.rstrip('/') not in allowed:
        return JSONResponse(status_code=403, content={'detail': 'Request origin is not allowed.'})
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.get('/api/health')
def health():
    return {'status': 'ok', 'model': 'Gemini 2.5 Flash', 'gemini_configured': bool(settings.gemini_api_key)}


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(chat.citations)
app.include_router(account.router)
