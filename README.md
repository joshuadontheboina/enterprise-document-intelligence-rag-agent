# Atlas | Enterprise Document Intelligence & RAG Agent

Ask a question across a small collection of files or restrict it to one document. Expand a citation to see its page, passage and highlighted quote. This is a single-user placement prototype. Use public or synthetic files.

## Run locally

Install Docker Desktop with Compose and start it. In the project directory run

```bash
docker compose up --build
```

Open [Atlas](http://localhost:8000) or the [interactive API](http://localhost:8000/docs). Click **Try a sample policy**, choose the receipt question and press Enter. Expect 14 calendar days. Upload examples/Lab-handbook.md, select it and repeat the question to see the insufficient-evidence response. Use **All documents** to search both. Stop with Ctrl+C and run `docker compose down`. The named volume preserves indexed content.

### Choose a mode

| Mode | Index and retrieval | Answer |
| --- | --- | --- |
| demo (default) | 512 buckets of hashed words, cosine ranking and token overlap | Best matching sentence, no API key |
| openai | text-embedding-3-small, cosine ranking with configurable minimum | Structured claims from a chat model, with checked source numbers and quotes |

For semantic search copy .env.example to .env, set RAG_MODE=openai and fill OPENAI_API_KEY locally. Run `docker compose up --build` again and upload files for the new model. The catalog is filtered by embedding model. API usage can incur charges. Uploaded text, questions and retrieved passages go to the provider. Keep keys out of Git. The default chat model is gpt-4o-mini. Use a model that supports structured output.

## Trace a request

1. web/src.jsx sends a multipart upload. app.py validates file type, reads text by page and calls a LangChain recursive splitter with a 900-character limit and 140-character overlap target. TXT and MD use one logical page. Maximum 5 MB, 100 PDF pages, 200,000 characters and 500 chunks. OCR is outside this implementation.
2. rag.py embeds passages and L2-normalizes vectors. storage.py commits document metadata and chunks together. A SHA-256 check avoids repeat work and a unique constraint protects concurrent inserts. Original files are discarded.
3. A LangGraph state carries question, optional document ID, k, hits, claims and result. Empty demo terms route to abstention. PostgreSQL computes dot products of normalized arrays, filters by model and optional document ID, and returns the top k.
4. The context node rejects low scores. Empty evidence skips generation. Demo mode also checks exact word overlap. The generation node produces a quote or asks the LLM for claims. Verification drops invalid source numbers and nonmatching quotes. If none remain, the graph abstains.
5. React renders server-assigned references and opens the first passage. A matching quote can still be misinterpreted. Always read the evidence.

## REST quick start

From the project root on a fresh database

```bash
curl -F 'file=@examples/Travel-policy.txt' http://localhost:8000/api/documents
curl http://localhost:8000/api/documents
curl -H 'Content-Type: application/json' -d '{"question":"What is the daily meal allowance?","k":4}' http://localhost:8000/api/query
```

Add an integer `doc` to scope a question. The response has status, answer and sources. Each source includes name, doc, page, ordinal, passage, quote and cosine score. k ranges from 1 to 10. Duplicate uploads return 409, oversize files 413, unsupported formats 415 and invalid content 422. A valid question with insufficient evidence returns 200 and an empty source list.

## Development and tests

Use Python 3.12, Node 22 and a disposable PostgreSQL database. Set DATABASE_URL to its connection URI. The app initializes tables at startup.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
(cd web && npm ci && npm run build)
python -m uvicorn app:app --reload
```

Without DATABASE_URL the API integration tests skip. Tests simulate model responses. CI provisions PostgreSQL 17, runs pytest and builds the Compose image. Local verification used PostgreSQL 19, a clean Python environment, Vite and headless Chromium. Docker and live paid requests were not run in the build workspace.

For a repeatable smoke evaluation, load only the two example files in demo mode and run `python3 evaluate.py` while the app is running. The observed result was 6/7, with four correct evidence matches, two correct abstentions and one missed paraphrase. The script checks expected quote substrings or abstentions. It does not measure general answer accuracy. In OpenAI mode the same script makes billable calls.

## Limits and next steps

- Exact SQL search scans eligible vectors in O(Nd) arithmetic plus ranking. For larger collections benchmark pgvector with HNSW against this baseline. Add hybrid keyword search for exact codes.
- Synchronous parsing and embedding keep the request open. Move ingestion to workers with job status, retries and resource limits for larger inputs.
- Localhost only. A shared deployment needs identity, document permissions enforced before retrieval, retention controls, upload isolation, resource quotas, secret management and auditing. The Compose password is for disposable local use.
- A score threshold of 0.32 is a starting heuristic. Calibrate with representative labeled questions before deployment. Each question is independent. No conversation memory or autonomous external actions.

See [placement practice](INTERVIEW.md) for the walkthrough and exercises.
