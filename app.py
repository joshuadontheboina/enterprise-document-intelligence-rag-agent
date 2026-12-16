import os
import secrets
from contextlib import asynccontextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

import rag
import storage


@asynccontextmanager
async def lifespan(app):
    if os.getenv("RAG_MODE", "local") not in {"openai", "local", "demo"}:
        raise RuntimeError("Choose local, demo or openai")
    if rag.ONLINE and not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Set OPENAI_API_KEY for openai mode")
    if rag.ONLINE and not os.getenv("ATLAS_PASSCODE"):
        raise RuntimeError("Set ATLAS_PASSCODE to protect billable model calls")
    if rag.LOCAL:
        import encoder

        encoder.load()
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


@app.get("/health")
def health():
    return {"status": "ok"}


def collection(request: Request, response: Response):
    code = os.getenv("ATLAS_PASSCODE", "")
    if code and not secrets.compare_digest(
        code.encode(), request.headers.get("x-atlas-code", "").encode()
    ):
        raise HTTPException(401, "Enter the Atlas access code.")
    key = request.cookies.get("atlas_id")
    if not key:
        key = secrets.token_urlsafe(32)
        response.set_cookie(
            "atlas_id",
            key,
            max_age=86400,
            httponly=True,
            samesite="strict",
            secure=os.getenv("SECURE_COOKIE") == "1",
        )
    response.headers["Cache-Control"] = "no-store"
    return sha256(key.encode()).hexdigest()


@app.delete("/api/documents")
def clear(request: Request, response: Response):
    storage.clear(collection(request, response))
    return {"ok": True}


@app.get("/api/documents")
def documents(request: Request, response: Response):
    return {
        "mode": "OpenAI" if rag.ONLINE else ("MiniLM" if rag.LOCAL else "Word search"),
        "documents": storage.catalog(rag.MODEL, collection(request, response)),
    }


@app.post("/api/documents", status_code=201)
def ingest(file: UploadFile, request: Request, response: Response):
    owner = collection(request, response)
    data = file.file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Maximum 5 MB.")
    name = Path(file.filename or "").name
    digest = sha256(data).hexdigest()
    if storage.exists(digest, rag.MODEL, owner):
        raise HTTPException(409, "This document is already indexed.")
    chunks = parse(name, data)
    vectors = rag.embed([body for _, body in chunks])
    doc = storage.save(name, digest, rag.MODEL, chunks, vectors, owner)
    if doc is None:
        raise HTTPException(409, "This document is already indexed.")
    return {"id": doc, "chunks": len(chunks)}


class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=800)
    doc: int | None = Field(default=None, gt=0, le=2147483647)
    k: int = Field(default=4, ge=1, le=10)


@app.post("/api/query")
def query(body: Query, request: Request, response: Response):
    return rag.agent.invoke(
        {**body.model_dump(), "owner": collection(request, response)}
    )["result"]


if Path("web/dist").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
