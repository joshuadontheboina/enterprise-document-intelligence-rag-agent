import os
from contextlib import asynccontextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

import rag
import storage


@asynccontextmanager
async def lifespan(app):
    if os.getenv("RAG_MODE", "demo") not in {"openai", "demo"}:
        raise RuntimeError("Choose demo or openai")
    if rag.ONLINE and not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Set OPENAI_API_KEY for openai mode")
    storage.initialize()
    yield


app = FastAPI(title="Atlas · Document Intelligence", lifespan=lifespan)


@app.exception_handler(OpenAIError)
async def provider_error(request, exc):
    return JSONResponse(
        status_code=502,
        content={"detail": "Model request failed. Check API configuration and quota."},
    )


def parse(name, data):
    try:
        if name.lower().endswith(".pdf"):
            pdf = PdfReader(BytesIO(data))
            if len(pdf.pages) > 100:
                raise HTTPException(413, "Maximum 100 pages.")
            pages = [page.extract_text() or "" for page in pdf.pages]
        elif name.lower().endswith((".txt", ".md")):
            pages = [data.decode("utf-8-sig")]
        else:
            raise HTTPException(415, "Choose PDF, TXT or Markdown.")
        if any("\x00" in page for page in pages):
            raise ValueError()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            422, "Cannot read file. Use an unlocked text PDF or UTF-8 text."
        ) from exc
    if sum(map(len, pages)) > 200_000:
        raise HTTPException(413, "Maximum 200,000 characters.")
    chunks = [
        (i, s) for i, page in enumerate(pages, 1) for s in rag.SPLITTER.split_text(page)
    ]
    if not chunks:
        raise HTTPException(422, "No readable text. Scans need OCR first.")
    if len(chunks) > 500:
        raise HTTPException(413, "Maximum 500 chunks.")
    return chunks


@app.get("/api/documents")
def documents():
    return {
        "mode": "Semantic" if rag.ONLINE else "Local demo",
        "documents": storage.catalog(rag.MODEL),
    }


@app.post("/api/documents", status_code=201)
def ingest(file: UploadFile):
    data = file.file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Maximum 5 MB.")
    name = Path(file.filename or "").name
    digest = sha256(data).hexdigest()
    if storage.exists(digest, rag.MODEL):
        raise HTTPException(409, "This document is already indexed.")
    chunks = parse(name, data)
    vectors = rag.embed([body for _, body in chunks])
    doc = storage.save(name, digest, rag.MODEL, chunks, vectors)
    if doc is None:
        raise HTTPException(409, "This document is already indexed.")
    return {"id": doc, "chunks": len(chunks)}


class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=800)
    doc: int | None = Field(default=None, gt=0, le=2147483647)
    k: int = Field(default=4, ge=1, le=10)


@app.post("/api/query")
def query(body: Query):
    return rag.agent.invoke(body.model_dump())["result"]


if Path("web/dist").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
