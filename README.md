# DOCUMIND AI

**Grounded Document Intelligence** · Ask your documents. Get evidence-based answers.

A full-stack document question-answering workspace for the B.Tech project *Question and Answering System using Natural Language Processing*. Users register, upload private documents, ask questions, and inspect the passages supporting each answer.

## Features

- Next.js App Router, TypeScript, Tailwind CSS and Lucide interface with responsive workspace, dashboard, account settings and authentication screens.
- FastAPI, SQLAlchemy and SQLite with Argon2 password hashes, signed HttpOnly session cookies, ownership checks, request throttling and origin checks.
- PDF page extraction, DOCX paragraphs and tables, PPTX slides and tables, and RapidOCR for images and scanned PDF pages, with Tesseract as a fallback.
- FastEmbed embeddings, normalized FAISS cosine search, configurable retrieval and Gemini 2.5 Flash generation with validated source references.
- Persistent conversations, clickable citations with actual passages and similarity scores, document and account deletion, password change and reset.

Document extraction and embeddings run locally. When a question is answered, the question and retrieved passages are sent to Google's Gemini API. Review your documents' sensitivity before uploading them.

## Requirements

Install Python 3.12 or 3.13 and Node.js 22 or newer with npm. RapidOCR includes its OCR models. Tesseract is an optional fallback and can be added to PATH. The first document upload downloads the configured FastEmbed model and needs internet access. Gemini generation requires a Google Gemini API key and internet access.

## Run locally on Windows PowerShell

From the project root, start the backend in one terminal.

```powershell
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Edit `backend/.env` and set `GEMINI_API_KEY` to your Gemini API key. If `SECRET_KEY` is blank, generate a persistent signing key with the following command and place its output in `SECRET_KEY`.

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Start the frontend in a second terminal from the project root.

```powershell
if (!(Test-Path frontend/.env.local)) { Copy-Item frontend/.env.example frontend/.env.local }
Set-Location frontend
npm install
npm run dev
```

If npm is unavailable on Windows, install the bundled Node.js tools into the backend virtual environment and add that directory to the current terminal's PATH before running the frontend commands.

```powershell
& .\backend\.venv\Scripts\python.exe -m pip install nodejs-wheel
$env:Path = "$(Resolve-Path backend/.venv/Scripts);$env:Path"
```

Open [http://localhost:3000](http://localhost:3000). API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs). Use `localhost` consistently for both services so the browser can send the session cookie. Registration signs you in automatically. Create a chat, upload a document, ask a question, then select a gold citation to inspect its evidence.

## Configuration

`backend/.env.example` lists the defaults. The backend reads `.env` from its working directory.

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Server-side Gemini key. Without it, requests with evidence return a configuration error. |
| `SECRET_KEY` | Persistent signing secret. Development generates an ephemeral key if omitted, so restart signs users out. |
| `DATABASE_URL` | SQLite connection string, default `sqlite:///./data/documind.db`. Tables are created on startup. |
| `UPLOAD_DIR` | Private file storage directory, default `./data/uploads`. |
| `FRONTEND_URL`, `BACKEND_URL` | Allowed browser origins. Defaults are localhost ports 3000 and 8000. |
| `NEXT_PUBLIC_API_URL` | Frontend API URL in `frontend/.env.local`. |
| `MAX_FILE_SIZE_MB`, `TOP_K`, `RELEVANCE_THRESHOLD` | Upload and retrieval limits. Defaults are 20, 5 and 0.35. |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | Approximate token-window sizes, default 500 and 100. Overlap must be smaller than size. |
| `EMBEDDING_CACHE_DIR` | Local model cache directory, default `./data/model-cache`. |
| `EMBEDDING_MODEL` | FastEmbed model name, default `BAAI/bge-small-en-v1.5`. Changing it requires re-uploading documents to generate compatible vectors. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Session lifetime, default 30 minutes. |
| `ENVIRONMENT`, `COOKIE_SECURE` | Set `production` and `true` for HTTPS deployment with a strong signing key. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | STARTTLS SMTP settings for reset links. |
| `RESET_MAILBOX_DIR` | Optional development-only directory for `.eml` reset messages when SMTP is absent. Keep it private and outside version control. |

Password reset responses never contain tokens. Configure SMTP for real delivery. Without SMTP or a development mailbox, reset requests return the same generic response and no mail is sent. Delete local `.eml` files after use.

## Tests

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Set-Location ../frontend
npm run typecheck
npm run build
```

Backend integration tests exercise registration, login, uploads, FAISS retrieval, chat persistence, citation inspection, ownership, deletion and settings. The default suite substitutes deterministic embeddings and generation for external model services and exercises real PDF and Office extraction. Run the optional real embedding and OCR tests with the following PowerShell commands.

```powershell
$env:RUN_MODEL_TEST = '1'
$env:RUN_OCR_TEST = '1'
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:RUN_MODEL_TEST, Env:RUN_OCR_TEST
```

The Gemini provider is simulated in automated tests. A live Gemini request requires your API key. After building the frontend, `python tests/runtime_smoke.py` starts both services temporarily and verifies HTTP startup, registration, real PDF upload and missing-key handling.

## Docker

Copy `backend/.env.example` to `backend/.env`, configure the key and secret, then run `docker compose up --build`. The backend image includes Tesseract. SQLite data and the embedding cache use named volumes. The browser accesses the published localhost ports.

## Deploy to Render

The root `Dockerfile` and `render.yaml` deploy one web service. Next.js proxies `/api` to FastAPI on loopback, so login cookies and the UI share the public HTTPS origin. The service uses a persistent disk at `/var/data` for SQLite, uploads and the embedding cache.

1. Push this repository to GitHub. Check that `backend/.env` and `frontend/.env.local` are ignored before committing. Never commit API keys or local data.
2. In the [Render Dashboard](https://dashboard.render.com/), select **New → Blueprint**, connect the repository and choose the branch containing `render.yaml`.
3. Review the proposed paid web service and 5 GB disk. Enter `GEMINI_API_KEY` when prompted. Render generates `SECRET_KEY` from the Blueprint.
4. Select **Deploy Blueprint**. Once the service is live, open its `https://…onrender.com` URL, register, upload a document and ask a question.

The Blueprint starts with the `1c-2g` plan. Render persistent disks require a paid service and are billed separately. A disk limits the service to one instance. Increase compute if OCR or embeddings exhaust memory. See [Render disks](https://render.com/docs/disks) and [compute plans](https://render.com/docs/compute-plans).

For a custom domain, set `FRONTEND_URL` to its full HTTPS origin in the service's Environment settings and redeploy. If password reset email is needed, also set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` and `SMTP_FROM`. Without SMTP, reset requests do not send email. Keep all secrets in Render's Environment settings.

The first upload downloads the FastEmbed model to the disk and can take longer. Check **Logs** if startup or processing fails. The disk is available at runtime, so model downloads happen on first use. Render's Blueprint does not deploy your local database or documents.

For a local proxy check, build the frontend with `NEXT_PUBLIC_API_URL=same-origin` and `API_PROXY_URL=http://127.0.0.1:8000`, then run `deploy/smoke_proxy.py` with the backend Python environment while port 8000 is free. The Docker image sets these variables during its build automatically.

### Separate Render services

For two services, create two **Web Services** from the same repository. The Next.js app uses dynamic routes and its API proxy, so deploy it as a web service. The existing Blueprint above remains available for a single-service deployment.

1. Create the backend with Docker, root directory `backend`, and Dockerfile `./Dockerfile`. Attach a persistent disk at `/var/data` on a paid instance. Set the following environment variables in Render.

   | Variable | Value |
   | --- | --- |
   | `ENVIRONMENT` | `production` |
   | `COOKIE_SECURE` | `true` |
   | `SECRET_KEY` | A random secret of at least 32 characters |
   | `GEMINI_API_KEY` | Your Gemini API key |
   | `DATABASE_URL` | `sqlite:////var/data/documind.db` |
   | `UPLOAD_DIR` | `/var/data/uploads` |
   | `EMBEDDING_CACHE_DIR` | `/var/data/model-cache` |
   | `FRONTEND_URL` | The exact frontend HTTPS origin, once known |
   | `BACKEND_URL` | The backend HTTPS origin |

2. Create the frontend with Docker, root directory `frontend`, and Dockerfile `./Dockerfile`. Set `NEXT_PUBLIC_API_URL=same-origin` and `API_PROXY_URL` to the backend HTTPS origin, for example `https://documind-ai-backend.onrender.com`. Render passes these values to the Docker build. Deploy the frontend, then update the backend's `FRONTEND_URL` to the actual frontend origin and redeploy it. Use origins without trailing slashes.
3. Open the frontend URL, register, upload a document, ask a question and click its citation. Check `/api/health` on the frontend if the proxy fails. Rebuild the frontend whenever `API_PROXY_URL` changes.

The browser calls the frontend's `/api` proxy, keeping the session cookie on the frontend origin. FastAPI permits the configured frontend origin through CORS and the request-origin check. Keep secrets in Render's environment settings. Configure SMTP there if password reset email is needed.

## Deploy on Oracle Cloud Always Free

This option runs the existing Docker application on an Oracle Cloud Infrastructure (OCI) Linux VM. Docker volumes preserve the database, uploads, model cache and HTTPS certificates across container restarts. The VM and its public network must be configured in your OCI account.

1. In [OCI Free Tier](https://www.oracle.com/cloud/free/), create an **Always Free-eligible** Ubuntu VM in your home region. An Ampere A1 Flex instance with up to 2 OCPUs and 12 GB RAM fits the documented monthly free compute allowance when allocated to one VM. Capacity may be unavailable. Check the [current limits](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) before creating resources. Avoid paid shapes and extras. Idle free instances may be reclaimed.
2. Assign a public IPv4 address. Allow inbound TCP 80 and 443 in the OCI network security rules and the VM firewall. Restrict SSH port 22 to your IP. Point a DNS A record for your hostname to the VM's public IP. A public hostname is needed for the HTTPS setup.
3. Install Git and [Docker Engine with the Compose plugin](https://docs.docker.com/engine/install/ubuntu/) on the VM. Confirm `docker compose version` works. If your user cannot access Docker, use `sudo` for the Docker commands below.
4. Clone the repository and create the private configuration on the VM.

   ```bash
   git clone https://github.com/likithreddy10/documind-ai.git
   cd documind-ai
   cp .env.oracle.example .env.oracle
   chmod 600 .env.oracle
   openssl rand -hex 48
   nano .env.oracle
   ```

   Set `APP_DOMAIN` to your public hostname without `https://`, `SECRET_KEY` to the generated value, and `GEMINI_API_KEY` to your Gemini key. SMTP settings are optional for password reset emails. Keep `.env.oracle` private and never commit it.
5. Build and start the services.

   ```bash
   docker compose --env-file .env.oracle -f compose.oracle.yml up -d --build
   docker compose --env-file .env.oracle -f compose.oracle.yml ps
   docker compose --env-file .env.oracle -f compose.oracle.yml logs -f
   ```

   Open `https://YOUR_HOSTNAME` after Caddy obtains a certificate. DNS must resolve to the VM and ports 80 and 443 must be reachable. Register, upload a document and ask a question. The first upload downloads the embedding model.

To deploy later changes, run `git pull` and repeat the `up -d --build` command. The named `app-data` volume holds user data. Back it up regularly and avoid `docker compose down -v`, which deletes volumes. The initial build on ARM may take time; check the build logs if Python dependencies fail to install. Hosting within free limits does not guarantee free Gemini API usage or domain registration.

## Structure

```text
frontend/app/          Routes and global styles
frontend/components/   Workspace, authentication, dashboard and settings
frontend/lib/          Typed API client and data types
backend/app/           API routes, models, security, extraction, retrieval and RAG
backend/tests/         Integration and extraction tests
```

## Troubleshooting and deployment notes

- If an upload stalls on first use, check network access for the FastEmbed model download. Allow sufficient disk space for model files.
- If OCR fails, try a clearer image or install Tesseract and verify `tesseract --version` in the terminal running the backend.
- If Gemini is unavailable, verify the backend key, quota and network connection. No canned answer is substituted.
- If login fails across services, check the configured origins and use the same hostname. Secure cookies require HTTPS.
- Documents and chat history persist locally. Deleting a document removes its stored file, vectors and citation records. Existing answer text remains in chat history until the conversation is deleted.
- DOCX files are indexed as a single logical section because Word pagination depends on the rendering environment. PDF citations use physical pages and PPTX citations use slides.
- For deployment, use HTTPS, a strong secret, restricted database and upload permissions, backups, and a shared rate limiter for multiple workers. The current limiter is process-local. FAISS indexes are rebuilt from the authenticated user’s stored vectors for each query, which suits small local deployments.
