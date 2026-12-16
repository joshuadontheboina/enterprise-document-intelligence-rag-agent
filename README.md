# Atlas | Document intelligence and retrieval-augmented generation

[Try the browser demo](https://joshuadontheboina.github.io/enterprise-document-intelligence-rag-agent/) · [Interview walkthrough](INTERVIEW.md) · [Deploy the backend](DEPLOY.md)

Open **Try an optics lab report** and ask **How long was the optical cable?** The sample says “The fibre length was 25 metres.” MiniLM compares the meanings of the two sentences. Expand the result to check the original passage. Try **Summarize this document** for highlights, then ask a question about Jupiter to test an unrelated query.

## Choose a runtime

| Runtime | Retrieval | Answer | Data location |
| --- | --- | --- | --- |
| GitHub Pages | MiniLM in WebAssembly, with keyword fallback | Quoted sentence or selected excerpts | Current browser tab |
| Full stack, local mode (default) | MiniLM on CPU and exact pgvector cosine search | Quoted sentence or selected excerpts | Server and PostgreSQL |
| Full stack, openai mode | OpenAI embeddings and pgvector | LLM-generated claims with source checks | Server, database and external provider |
| Full stack, demo mode | Hashed token overlap baseline | Extracted sentence | Server and PostgreSQL |

The browser demo downloads about 35 MB of model and runtime assets on first search. It works without an API key. The full-stack API runs separately. Only openai mode generates new prose.

## Start the backend

Install and start Docker Desktop. Run from the repository root.

```bash
docker compose up --build
```

Open [Atlas](http://localhost:8000) or the [API docs](http://localhost:8000/docs). Use public sample data. Stop with Ctrl+C and `docker compose down`. The database volume persists across restarts. New tables are atlas_files and atlas_parts. Old documents from the array-based version remain untouched and need re-uploading.

For OpenAI mode copy .env.example to .env and set RAG_MODE=openai, OPENAI_API_KEY and ATLAS_PASSCODE locally. Choose a private ASCII access code. Restart Compose. The UI asks for that code. Keep keys and connection strings out of Git and the Pages build. API usage can incur charges.

## Trace a request

1. React sends PDF, Markdown or plain text to FastAPI. Each file can contain up to 5 MB, 100 PDF pages, 200,000 extracted characters and 500 chunks. Scanned pages need OCR. LangChain splits each page separately with a 900-character cap and target overlap of 140 characters.
2. The local encoder uses quantized all-MiniLM-L6-v2 with attention-masked mean pooling and L2 normalization. It produces 384 numbers per passage and truncates model input at 256 tokens. Dense or long passages may lose context. ONNX Runtime handles inference.
3. PostgreSQL stores a document and all its chunks in one transaction. A per-browser cookie scopes the file digest, model and searches. Clear my library deletes the current collection. Shared browser profiles share access. Expired rows are cleaned on the next library listing after 24 hours. The cookie expires 24 hours from issue.
4. LangGraph routes a summary request to a sample of up to eight passages spread across the selection. Other questions use cosine similarity via pgvector, default k=4. Local mode filters passage scores below 0.18 and looks for a sentence scoring at least 0.32. These are heuristics. Exact search scans the scoped candidates. There is no approximate index.
5. The local summary presents up to four excerpts. OpenAI mode requests structured claims and exact quotes. The verification node drops invalid references and missing quotes. A genuine quote can still be misinterpreted. Check answers against evidence.

## API

Call GET /api/documents to list the library. POST /api/documents accepts multipart field file. POST /api/query accepts question, optional doc ID and k from 1 to 10. DELETE /api/documents clears the browser collection. GET /health reports readiness after startup. Retain the same cookie jar between calls. When a code is configured, supply X-Atlas-Code for document and query requests.

## Development

Use Python 3.12, Node 22 and a disposable PostgreSQL database with pgvector installed. Set DATABASE_URL in your shell first.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python encoder.py
python -m pytest -q
(cd web && npm ci && npm run build)
python -m uvicorn app:app --reload
```

The encoder setup verifies bundled files by SHA-256 and falls back to downloading the matching files from Hugging Face. Database integration tests skip without DATABASE_URL. With the server running, use a second terminal in the same virtual environment to run `python evaluate.py`. This uploads two synthetic documents into an isolated cookie jar and clears them afterwards. OpenAI mode makes billable requests.

The local MiniLM backend passed seven sample checks, including a paraphrased travel question and two unrelated questions. This tiny check is useful for debugging and cannot estimate general accuracy. The test suite uses simulated OpenAI calls. See [browser build instructions](demo/README.md) for Pages.

## Limits

Single-instance portfolio app for small files and trusted testers. Before a public multi-user backend rollout add authenticated identities, request and spending limits, isolated parsing workers, retention jobs and monitoring. For larger collections benchmark indexed HNSW retrieval against the exact search baseline.

Model and runtime notices are in docs/NOTICE.txt and docs/APACHE-LICENSE.txt.
