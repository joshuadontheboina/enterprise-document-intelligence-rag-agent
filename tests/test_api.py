import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import rag
import storage
from app import app


@pytest.fixture
def client(monkeypatch):
    if not os.getenv("DATABASE_URL"):
        pytest.skip("Supply an isolated PostgreSQL test database")
    monkeypatch.setenv("RAG_MODE", "demo")
    monkeypatch.setattr(rag, "ONLINE", False)
    monkeypatch.setattr(rag, "LOCAL", False)
    monkeypatch.setattr(rag, "MODEL", str(uuid4()))
    with TestClient(app) as c:
        yield c
    with storage.connect() as db:
        db.execute("DELETE FROM atlas_files WHERE model=%s", (rag.MODEL,))


def test_round_trip(client):
    def upload(name):
        return client.post(
            "/api/documents",
            files={"file": (name, Path("examples", name).read_bytes())},
        )

    travel = upload("Travel-policy.txt")
    assert travel.status_code == 201
    assert upload("Travel-policy.txt").status_code == 409
    lab = upload("Lab-handbook.md").json()["id"]
    assert len(client.get("/api/documents").json()["documents"]) == 2
    query = {"question": "When should I submit travel receipts?", "k": 1}
    result = client.post("/api/query", json=query).json()
    assert "14 calendar days" in result["answer"]
    (source,) = result["sources"]
    assert source["doc"] == travel.json()["id"] and source["quote"] in source["passage"]
    assert client.post("/api/query", json={**query, "doc": lab}).json()["sources"] == []
    assert (
        client.post("/api/query", json={"question": "Jupiter moons?"}).json()["sources"]
        == []
    )


@pytest.mark.parametrize(
    "name,content,code",
    [
        ("a.txt", b" ", 422),
        ("a.csv", b"x", 415),
        ("a.txt", b"a" * 5000001, 413),
        ("a.txt", b"\xff", 422),
        ("a.pdf", b"broken", 422),
    ],
)
def test_files(client, name, content, code):
    assert (
        client.post("/api/documents", files={"file": (name, content)}).status_code
        == code
    )


def test_invalid_question(client):
    for q in [{"question": " "}, {"question": "test", "k": 11}]:
        assert client.post("/api/query", json=q).status_code == 422


def test_semantic_path_with_provider_doubles(client, monkeypatch):
    import langchain_openai as llm

    monkeypatch.setattr(rag, "ONLINE", True)

    class Fake:
        def __init__(self, **kwargs):
            pass

        def embed_documents(self, texts):
            return [[1.0, 0.0] if "lab" not in t else [0.0, 1.0] for t in texts]

        def with_structured_output(self, schema):
            return self

        def invoke(self, messages):
            assert "14 days" in messages[1][1]
            return rag.Output(
                claims=[rag.Claim(answer="Two weeks", source=1, quote="14 days")]
            )

    monkeypatch.setattr(llm, "OpenAIEmbeddings", Fake)
    monkeypatch.setattr(llm, "ChatOpenAI", Fake)
    for text in ["lab rules", "Submit receipts within 14 days"]:
        assert (
            client.post("/api/documents", files={"file": ("a.txt", text)}).status_code
            == 201
        )
    result = client.post(
        "/api/query", json={"question": "Deadline for reimbursement?", "k": 1}
    ).json()
    assert result["answer"] == "Two weeks [1]"


def test_access_code(client, monkeypatch):
    monkeypatch.setenv("ATLAS_PASSCODE", "test-code")
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/query", json={"question": "hello"}).status_code == 401
    assert client.delete("/api/documents").status_code == 401
    assert (
        client.get("/api/documents", headers={"x-atlas-code": "test-code"}).status_code
        == 200
    )
