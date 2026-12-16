from io import BytesIO

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter

import rag
from app import parse


def test_chunking():
    parts = parse("a.txt", b"A" * 1900)
    assert len(parts) == 3 and all(len(body) <= 900 for _, body in parts)
    assert sum(len(body) for _, body in parts) > 1900


def test_blank_pdf():
    out = BytesIO()
    pdf = PdfWriter()
    pdf.add_blank_page(300, 300)
    pdf.write(out)
    with pytest.raises(HTTPException, match="OCR"):
        parse("scan.pdf", out.getvalue())


def test_unit():
    assert rag.unit([3, 4]) == [0.6, 0.8]
    assert rag.unit([0]) == [0]


@pytest.mark.parametrize(
    "source,quote", [(0, "receipt"), (2, "receipt"), (1, "invented"), (1, "")]
)
def test_invalid_citation(source, quote):
    state = {
        "claims": [rag.Claim(answer="a", source=source, quote=quote)],
        "hits": [{"passage": "receipt"}],
    }
    assert rag.verify(state)["result"]["sources"] == []


def test_threshold_skips_generation(monkeypatch):
    monkeypatch.setattr(rag, "ONLINE", True)
    monkeypatch.setattr(rag, "embed", lambda _: [[1.0]])
    monkeypatch.setattr(rag.storage, "search", lambda *args: [{"score": 0.001}])
    monkeypatch.setattr(rag, "generate", lambda *_: pytest.fail("Should not call LLM"))
    assert (
        rag.agent.invoke({"owner": "test", "question": "Q", "doc": None, "k": 1})[
            "result"
        ]["status"]
        == "insufficient_evidence"
    )


def test_openai_sdk_with_simulated_http(monkeypatch):
    import json

    import httpx
    import httpx2

    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setenv("no_proxy", "*")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:1/v1")

    def respond(self, request, **kwargs):
        payload = json.loads(request.content)
        if request.url.path.endswith("/embeddings"):
            assert payload["input"] == ["Deadline?"]
            body = {
                "object": "list",
                "model": rag.MODEL,
                "data": [{"index": 0, "object": "embedding", "embedding": [3.0, 4.0]}],
            }
        else:
            assert request.url.path.endswith("/chat/completions")
            assert "14 days" in payload["messages"][1]["content"]
            message = json.dumps(
                {"claims": [{"answer": "Two weeks", "quote": "14 days", "source": 1}]}
            )
            body = {
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 1,
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": message},
                        "finish_reason": "stop",
                    }
                ],
            }
        return (httpx2 if isinstance(self, httpx2.Client) else httpx).Response(
            200, json=body, request=request
        )

    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    monkeypatch.setattr(httpx.Client, "send", respond)
    monkeypatch.setattr(httpx2.Client, "send", respond)
    monkeypatch.setattr(rag, "ONLINE", True)
    monkeypatch.setattr(rag, "MODEL", "text-embedding-3-small")
    assert rag.embed(["Deadline?"]) == [[0.6, 0.8]]
    assert (
        rag.generate("Deadline?", [{"passage": "Submit within 14 days."}])[0].answer
        == "Two weeks"
    )
