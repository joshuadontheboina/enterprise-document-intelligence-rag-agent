import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Upload,
  ArrowUp,
  ArrowUpRight,
  FileText,
  Library,
  Check,
  Plus,
  BookOpen,
  LoaderCircle,
} from "lucide-react";
import "./style.css";

async function api(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Check the server and try again.",
    );
  }
  return res.json();
}

function App() {
  const [docs, setDocs] = useState([]),
    [mode, setMode] = useState("");
  const [doc, select] = useState(null),
    [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [result, show] = useState(null);
  const input = useRef(),
    box = useRef();
  async function refresh() {
    const data = await api("/api/documents");
    setDocs(data.documents);
    setMode(data.mode);
  }
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, []);
  function scope(id) {
    select(id);
    show(null);
    setError("");
  }
  async function upload(file) {
    if (!file || busy) return;
    setBusy("Indexing document");
    setError("");
    try {
      if (!file.name)
        file = new File(
          [await (await fetch("/Travel-policy.txt")).blob()],
          "Travel-policy.txt",
        );
      const body = new FormData();
      body.append("file", file);
      const data = await api("/api/documents", { method: "POST", body });
      await refresh();
      scope(data.id);
      setQuestion("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  async function ask(e) {
    e.preventDefault();
    if (busy || !question.trim()) return;
    setError("");
    setBusy("Searching passages");
    show(null);
    try {
      show({
        question,
        ...(await api("/api/query", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, doc }),
        })),
      });
      setQuestion("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  const selected = docs.find((d) => d.id === doc);
  const sample = docs.some(
    (d) => d.name === "Travel-policy.txt" && (!doc || d.id === doc),
  );
  return (
    <>
      <header>
        <strong>
          <Layers size={27} />
          Atlas
        </strong>
        <span>Document intelligence</span>
        <small>{mode || "Connecting…"}</small>
      </header>
      <main>
        <aside>
          <h3>
            Library <b>{docs.length}</b>
          </h3>
          <input
            hidden
            ref={input}
            type="file"
            accept=".pdf,.txt,.md"
            onChange={(e) => {
              upload(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <button
            className="upload"
            disabled={!!busy}
            onClick={() => input.current.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              upload(e.dataTransfer.files[0]);
            }}
          >
            <Upload size={19} /> Upload document
            <small>PDF, TXT or MD · Up to 5 MB</small>
          </button>
          {!docs.length ? (
            <button
              className="sample"
              disabled={!!busy}
              onClick={() => upload({})}
            >
              <Plus size={16} />
              Try a sample policy
            </button>
          ) : (
            [{ id: null, name: "All documents" }, ...docs].map((d) => (
              <button
                key={d.id || 0}
                disabled={!!busy}
                className={doc === d.id ? "active" : ""}
                onClick={() => scope(d.id)}
              >
                {d.id ? <FileText size={17} /> : <Library size={17} />}
                <span>
                  {d.name}
                  {d.id && (
                    <small>
                      {d.chunks} {d.chunks === 1 ? "passage" : "passages"}
                    </small>
                  )}
                </span>
                {doc === d.id && <Check size={16} />}
              </button>
            ))
          )}
        </aside>
        <article>
          {!result && (
            <div className="intro">
              <div className="art">
                {Array.from({ length: 16 }, (_, i) => (
                  <i
                    key={i}
                    style={{
                      transform: "rotate(" + (i * 6 - 45) + "deg) skew(-12deg)",
                    }}
                  />
                ))}
              </div>
              <h1>Ask your documents</h1>
              <p>
                {docs.length
                  ? "Choose a source, ask a question and check the original passage."
                  : "Upload a document or try the sample travel policy to get started."}
              </p>
            </div>
          )}
          {result && (
            <section>
              <h2>{result.question}</h2>
              <h3>
                <Layers size={19} />{" "}
                {mode === "Local demo" ? "Extracted answer" : "Answer"}
              </h3>
              <p className="answer">{result.answer}</p>
              {!!result.sources.length && (
                <h4>
                  <BookOpen size={16} /> Evidence
                </h4>
              )}
              {result.sources.map((s, i) => {
                const at = s.passage.indexOf(s.quote);
                return (
                  <details key={i} open={i === 0}>
                    <summary>
                      [{i + 1}] {s.name} · Page {s.page} · Passage {s.ordinal}
                    </summary>
                    <p>
                      {s.passage.slice(0, at)}
                      <mark>{s.quote}</mark>
                      {s.passage.slice(at + s.quote.length)}
                    </p>
                  </details>
                );
              })}
            </section>
          )}
          <form onSubmit={ask}>
            <textarea
              maxLength={800}
              ref={box}
              rows="2"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) ask(e);
              }}
              placeholder="Ask a question about your documents…"
              aria-label="Question"
            />
            <footer>
              <FileText size={16} />
              <span>{selected?.name || "All documents"}</span>
              <button
                aria-label="Ask"
                disabled={!docs.length || !!busy || !question.trim()}
              >
                <ArrowUp size={21} />
              </button>
            </footer>
          </form>
          <div role="status">
            {busy && (
              <p>
                <LoaderCircle className="spin" size={16} /> {busy}…
              </p>
            )}
            {error && <p className="error">{error}</p>}
          </div>
          {sample && !result && (
            <div className="ideas">
              {[
                "When should I submit travel receipts?",
                "What is the daily meal allowance?",
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => {
                    setQuestion(q);
                    box.current.focus();
                  }}
                >
                  {q}
                  <ArrowUpRight size={15} />
                </button>
              ))}
            </div>
          )}
          <small>
            {mode === "Semantic"
              ? "OpenAI processes uploaded text and questions. Verify answers against the sources."
              : "Local demo uses matching words and quotes sentences. Verify the highlighted text."}
          </small>
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
