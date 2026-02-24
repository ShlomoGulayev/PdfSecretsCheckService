# PDF Secrets Check Service

Detects secrets inside PDF files uploaded to AI chat sites (ChatGPT, Gemini, Claude, Copilot, etc.) using a Chrome Extension paired with a Python backend inspection service.

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      Chrome Browser                       │
│                                                           │
│  ┌────────────────────────────────────────────────────┐   │
│  │  chatgpt.com / gemini.google.com / claude.ai ...   │   │
│  │                                                    │   │
│  │  ┌──────────────┐   change / drop / FormData.append│   │
│  │  │ Content Script├──────────► Detect PDF upload     │   │
│  │  └──────┬───────┘            │                     │   │
│  │         │ chrome.runtime     │                     │   │
│  │         │ .sendMessage()     │ Upload continues    │   │
│  │         ▼                    │ unblocked           │   │
│  │  ┌──────────────┐           ▼                      │   │
│  │  │  Background   │      ┌──────────┐               │   │
│  │  │  Service      ├─────►│ Target   │               │   │
│  │  │  Worker       │      │ AI Site  │               │   │
│  │  └──────┬───────┘      └──────────┘               │   │
│  │         │ POST /inspectPdf                         │   │
│  └─────────┼──────────────────────────────────────────┘   │
│            │                                              │
└────────────┼──────────────────────────────────────────────┘
             │ HTTP (multipart/form-data)
             ▼
┌────────────────────────────────────────┐
│   Backend Service (FastAPI)            │
│                                        │
│   1. Validate PDF & size limit (25 MB) │
│   2. Extract text (pdfplumber)         │
│   3. Call Prompt Security API          │
│      POST https://eu.prompt.security/  │
│           api/protect                  │
│   4. Return JSON result                │
│   5. Log to inspection_log.jsonl       │
│                                        │
└────────────────────────────────────────┘
```

**Key flow:**
1. Content script intercepts PDF file selections / drops on AI chat sites.
2. File (base64-encoded) is sent to the background service worker.
3. Background worker sends the PDF to the backend via `POST /inspectPdf`.
4. Backend extracts text, calls Prompt Security API, returns structured result.
5. If a secret is detected, a **non-blocking** toast + Chrome notification appears.
6. The original upload to the AI site is **never blocked or delayed**.

---

## Repository Structure

```
PdfSecretsCheckService/
├── extension/                  # Chrome Extension (TypeScript, MV3)
│   ├── src/
│   │   ├── background.ts      # Service worker: inspection pipeline
│   │   ├── content.ts         # Content script: detect PDF uploads
│   │   ├── config.ts          # Backend URL and constants
│   │   └── types.ts           # Shared interfaces
│   ├── icons/                  # Extension icons
│   ├── manifest.json           # Manifest V3
│   ├── webpack.config.js       # Build config
│   ├── tsconfig.json
│   ├── package.json
│   └── dist/                   # Built extension (load this in Chrome)
├── service/                    # Backend Service (Python, FastAPI)
│   ├── app/
│   │   ├── main.py             # FastAPI app & /inspectPdf endpoint
│   │   ├── pdf_extractor.py    # PDF text extraction
│   │   ├── prompt_security.py  # Prompt Security API client
│   │   ├── config.py           # Settings (env vars)
│   │   └── logger.py           # Structured JSONL logging
│   ├── tests/
│   │   └── test_api.py         # API tests
│   ├── requirements.txt
│   └── Dockerfile
├── .gitignore
└── README.md                   # This file
```

---

## Setup

### Prerequisites

| Component          | Requirement                |
|--------------------|----------------------------|
| Chrome Extension   | Node.js 18+, npm           |
| Backend Service    | Python 3.11+ or Docker     |
| Browser            | Google Chrome or Chromium   |

### 1. Backend Service

#### Option A: Run locally (Python)

```bash
cd service
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

#### Option B: Run with Docker

```bash
cd service
docker build -t pdf-secrets-service .
docker run -p 8000:8000 pdf-secrets-service
```

Verify the service is running:

```bash
curl http://localhost:8000/health
# → {"status": "ok"}
```

### 2. Chrome Extension

```bash
cd extension
npm install
npm run build
```

Load in Chrome:
1. Open `chrome://extensions/`
2. Enable **Developer mode** (top right toggle)
3. Click **Load unpacked**
4. Select the `extension/dist` folder
5. The extension icon should appear in the toolbar

---

## How to Test on ChatGPT

### Prepare a test PDF

Create a PDF containing an AWS key string:

```
My AWS Access Key is: AKIAIOSFODNN7EXAMPLE
```

You can create this easily:
- Open any text editor, paste the line above, print/export to PDF.
- Or use Python:
  ```python
  from reportlab.pdfgen import canvas
  c = canvas.Canvas("test_secret.pdf")
  c.drawString(72, 720, "My AWS Access Key is: AKIAIOSFODNN7EXAMPLE")
  c.save()
  ```

### Steps

1. **Start the backend** (see above).
2. **Load the extension** in Chrome (see above).
3. **Open** [https://chatgpt.com](https://chatgpt.com).
4. **Click the attachment/upload button** (paperclip icon) and select your test PDF.
5. **Observe:**
   - The file uploads normally to ChatGPT (no blocking).
   - After 1-3 seconds, a **red toast notification** appears in the top-right corner:
     > ⚠️ **Secret Detected in PDF**
     > File: test_secret.pdf (12.3 KB)
     > Site: https://chatgpt.com
     > 🔑 Remove secrets before sharing files with AI services.
   - A Chrome system notification also fires.
6. **Check backend logs:**
   ```bash
   cat service/inspection_log.jsonl
   ```

### Testing with a clean PDF

Upload any PDF that does NOT contain secrets. You should see a **green toast**:
> ✅ **PDF Inspection Passed**

---

## Configuration

### Extension

Edit `extension/src/config.ts` to change the backend URL:

```typescript
export const CONFIG = {
  BACKEND_URL: "http://localhost:8000",
  INSPECT_ENDPOINT: "/inspectPdf",
  MAX_FILE_SIZE: 25 * 1024 * 1024,
  TOAST_DURATION_MS: 8000,
};
```

Rebuild after changes: `npm run build`

### Backend

Environment variables (prefix with `PDF_SECRETS_`):

| Variable                         | Default                                        | Description                |
|----------------------------------|------------------------------------------------|----------------------------|
| `PDF_SECRETS_HOST`               | `0.0.0.0`                                      | Bind address               |
| `PDF_SECRETS_PORT`               | `8000`                                         | Bind port                  |
| `PDF_SECRETS_MAX_FILE_SIZE_BYTES`| `26214400` (25 MB)                             | Max upload size            |
| `PDF_SECRETS_PROMPT_SECURITY_URL`| `https://eu.prompt.security/api/protect`       | Prompt Security endpoint   |
| `PDF_SECRETS_PROMPT_SECURITY_APP_ID` | `cc6a6cfc-9570-4e5a-b6ea-92d2adac90e4`    | Prompt Security APP-ID     |
| `PDF_SECRETS_PROMPT_SECURITY_TIMEOUT`| `10.0`                                     | API timeout (seconds)      |
| `PDF_SECRETS_PROMPT_SECURITY_RETRIES`| `1`                                        | Retry count                |
| `PDF_SECRETS_CORS_ALLOWED_ORIGINS`| `""` (all, for dev)                           | Comma-separated origins    |
| `PDF_SECRETS_LOG_FILE`           | `inspection_log.jsonl`                         | JSONL log file path        |

Or create a `service/.env` file with these values.

---

## Example Logs

### inspection_log.jsonl

```json
{"timestamp":"2026-02-23T10:15:32.123456+00:00","file_name":"test_secret.pdf","file_size":12345,"file_hash":"a1b2c3d4e5f6...","text_length":142,"site_origin":"https://chatgpt.com","secret_detected":true,"error":null}
{"timestamp":"2026-02-23T10:16:01.654321+00:00","file_name":"report.pdf","file_size":98765,"file_hash":"f6e5d4c3b2a1...","text_length":5432,"site_origin":"https://chatgpt.com","secret_detected":false,"error":null}
{"timestamp":"2026-02-23T10:17:45.000000+00:00","file_name":"scan.pdf","file_size":2048000,"file_hash":"abcdef012345...","text_length":0,"site_origin":"https://gemini.google.com","secret_detected":false,"error":null}
```

### Example API Responses

**Secret detected:**
```json
{
  "secret_detected": true,
  "message": "secret detected",
  "file_name": "test_secret.pdf",
  "file_size": 12345,
  "file_hash": "a1b2c3d4e5f6789...",
  "text_length": 142,
  "site_origin": "https://chatgpt.com",
  "prompt_security_response": { "is_safe": false }
}
```

**No secret:**
```json
{
  "secret_detected": false,
  "message": "no secret detected",
  "file_name": "report.pdf",
  "file_size": 98765,
  "file_hash": "f6e5d4c3b2a1...",
  "text_length": 5432,
  "site_origin": "https://chatgpt.com",
  "prompt_security_response": { "is_safe": true }
}
```

**Image-only PDF:**
```json
{
  "secret_detected": false,
  "message": "no text extracted",
  "file_name": "scan.pdf",
  "file_size": 2048000,
  "file_hash": "abcdef012345...",
  "text_length": 0,
  "site_origin": "https://gemini.google.com"
}
```

**Service error (502):**
```json
{
  "secret_detected": null,
  "message": "Inspection service error: Prompt Security API failed after 2 attempt(s)",
  "file_name": "test.pdf",
  "file_size": 5000,
  "file_hash": "deadbeef...",
  "text_length": 200,
  "site_origin": "https://chatgpt.com"
}
```

---

## Running Tests

```bash
cd service
pip install reportlab   # needed to generate test PDFs in tests
pytest tests/ -v
```

---

## Limitations

1. **Image-only PDFs are not scanned.** Text extraction relies on embedded text layers. Scanned documents or image-only PDFs return "no text extracted" without OCR analysis.

2. **Encrypted / password-protected PDFs.** If a PDF is encrypted, text extraction will fail silently and the file will be reported as "no text extracted."

3. **Content script site coverage is limited.** The manifest `matches` list covers major AI chat sites (ChatGPT, Gemini, Claude, Copilot, Poe, HuggingFace, Perplexity). Other sites require adding their URL patterns to `manifest.json`.

4. **No real-time upload interception.** The extension observes file input changes and drops. If a site uses a non-standard file picker (e.g., native file system API, WebSocket binary upload), the content script may miss the upload.

5. **Single-page app navigation.** The content script runs at `document_idle`. If the SPA navigates internally without a page reload, `change` and `drop` listeners persist. However, if the page is fully replaced, re-injection depends on Chrome's content script lifecycle.

6. **Race condition between upload and inspection.** The inspection runs asynchronously. By the time the warning toast appears, the PDF may already be fully uploaded to the AI service. This is by design (non-blocking), but means the warning is informational, not preventive.

7. **Prompt Security API dependency.** If the API is down, rate-limited, or returns unexpected formats, the inspection degrades to an error toast. No local fallback secret detection is implemented.

8. **No support for non-PDF file types.** Only PDF files are inspected. Secrets in .docx, .txt, .csv or other formats are ignored.

9. **Base64 memory overhead.** Large PDFs are base64-encoded in the content script before passing to the background worker, roughly 1.33× memory overhead. This may cause issues for PDFs near the 25 MB limit on memory-constrained devices.

10. **Backend runs on localhost.** In development the backend is only accessible from the local machine. Deploying to a remote server requires updating the extension config and adding proper TLS/authentication.

---

## Production Readiness Checklist

| Area | Requirement | Status |
|------|-------------|--------|
| **Authentication** | API key or mTLS between extension and backend | ❌ Not implemented |
| **TLS/HTTPS** | Backend served over HTTPS in production | ❌ HTTP only |
| **CORS hardening** | Restrict origins to the specific extension ID | ⚠️ Wide-open in dev |
| **Rate limiting** | Per-client request throttling on backend | ❌ Not implemented |
| **Input sanitization** | Malicious PDF fuzzing resistance | ⚠️ Basic validation only |
| **OCR fallback** | Tesseract or cloud OCR for image-only PDFs | ❌ Not implemented |
| **Telemetry / APM** | OpenTelemetry or Datadog integration | ❌ Not implemented |
| **Health checks** | Kubernetes liveness/readiness probes | ⚠️ `/health` exists |
| **Secrets management** | API keys in vault (not hardcoded) | ❌ Hardcoded APP-ID |
| **Extension distribution** | Chrome Web Store listing | ❌ Developer mode only |
| **Automated CI/CD** | Build, test, publish pipeline | ❌ Not implemented |
| **Error reporting** | Sentry or similar for extension and backend | ❌ Not implemented |
| **User preferences** | Options page for backend URL, notifications | ❌ Hardcoded config |
| **Audit trail** | Immutable log storage for compliance | ❌ Local file only |
| **Multi-browser** | Firefox / Edge MV3 compatibility | ❌ Chrome only |

---

## Performance Improvements for Large Scale

### Throughput & Concurrency
- **Async workers:** Use Gunicorn with uvicorn workers (`gunicorn -w 4 -k uvicorn.workers.UvicornWorker`) for multi-core parallelism.
- **Connection pooling:** Maintain a persistent `httpx.AsyncClient` for the Prompt Security API instead of creating one per request.

### Batching & Queue
- **Task queue:** Offload PDF processing to Celery + Redis (or AWS SQS). The API endpoint enqueues the job and returns immediately; a webhook or polling mechanism delivers results.
- **Batch API calls:** If Prompt Security supports batch endpoints, aggregate multiple short texts into a single request.

### Streaming Extraction
- **Stream PDF pages:** Extract and inspect text page-by-page, streaming results back. Fail-fast if a secret is detected on page 1 without processing the remaining 500 pages.

### Caching
- **Content hash dedup:** Cache inspection results keyed by SHA-256 hash. If the same PDF is uploaded again, return the cached result instantly.
- **Redis / Memcached:** Distributed cache layer for multi-instance deployments.

### Rate Limiting
- **Token bucket** per client IP / extension instance to prevent abuse.
- **Upstream rate limit awareness:** Respect Prompt Security API rate limits with exponential backoff.

### Scaling
- **Horizontal scaling:** Stateless backend behind a load balancer (NGINX, AWS ALB).
- **Auto-scaling:** Kubernetes HPA based on CPU/request latency metrics.
- **Serverless option:** Deploy extraction + API call as AWS Lambda / Cloud Run for pay-per-invocation scaling.

### Observability
- **Structured logging:** Ship JSONL logs to ELK / Loki / CloudWatch.
- **Metrics:** Prometheus counters for requests, latency histograms, error rates.
- **Tracing:** OpenTelemetry distributed traces across extension → backend → Prompt Security API.
- **Alerting:** PagerDuty / Opsgenie alerts on error rate spikes or latency degradation.

### Client-Side Optimizations
- **Chunked transfer:** Stream the PDF to the backend instead of base64-encoding the entire file in memory.
- **Web Worker extraction:** Move base64 encoding to a dedicated Web Worker to avoid blocking the main thread.
- **Deduplication:** Track recently inspected file hashes in `chrome.storage.local` to skip re-inspection of the same file.

---

## License

MIT
