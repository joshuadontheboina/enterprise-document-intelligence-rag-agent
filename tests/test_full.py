import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import encoder
import rag
from app import app


@pytest.mark.skipif(
    not (
        rag.LOCAL
        and os.getenv("DATABASE_URL")
        and (encoder.ROOT / "tokenizer.json").exists()
    ),
    reason="requires pgvector and MiniLM",
)
def test_real_model():
    with TestClient(app) as first, TestClient(app) as second:
        file = {"file": ("optics.txt", Path("demo/public/Optics-lab.txt").read_bytes())}
        uploaded = first.post("/api/documents", files=file)
        assert uploaded.status_code == 201
        doc = uploaded.json()["id"]
        for q, expected in [
            ("How long was the optical cable?", "25 metres"),
            ("What was the laser wavelength?", "650 nm"),
            ("What was the transmission efficiency?", "80 percent"),
            ("Summarize the document", "650 nm"),
        ]:
            data = first.post("/api/query", json={"question": q}).json()
            print(q, data["answer"])
            assert expected in data["answer"]
            assert all(s["quote"] in s["passage"] for s in data["sources"])
        assert (
            first.post(
                "/api/query", json={"question": "What is the population of Tokyo?"}
            ).json()["sources"]
            == []
        )
        assert second.get("/api/documents").json()["documents"] == []
        for q in ("How long was the optical cable?", "Summarize this"):
            assert (
                second.post("/api/query", json={"question": q, "doc": doc}).json()[
                    "sources"
                ]
                == []
            )
        assert second.post("/api/documents", files=file).status_code == 201
        first.delete("/api/documents")
        assert first.get("/api/documents").json()["documents"] == []
        assert len(second.get("/api/documents").json()["documents"]) == 1
        second.delete("/api/documents")
