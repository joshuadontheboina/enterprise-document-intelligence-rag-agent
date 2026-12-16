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
  const headers = new Headers(options?.headers);
  const code = sessionStorage.getItem("atlas-code");
  if (code) headers.set("x-atlas-code", code);
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    sessionStorage.removeItem("atlas-code");
    throw Error("Access code required");
  }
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
          [await (await fetch("./Optics-lab.txt")).blob()],
          "Optics-lab.txt",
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
  async function clearLibrary() {
    setBusy("Clearing library");
    try {
      await api("/api/documents", { method: "DELETE" });
      scope(null);
      setQuestion("");
      await refresh();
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
  if (error === "Access code required")
    return (
      <article>
        <h1>Open Atlas</h1>
        <p>This workspace requires a demo access code.</p>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            sessionStorage.setItem(
              "atlas-code",
              e.currentTarget.elements.code.value,
            );
            try {
              await refresh();
              setError("");
            } catch (err) {
              setError(err.message);
              e.target.reset();
            }
          }}
        >
          <input
            type="password"
            required
            name="code"
            aria-label="Access code"
            placeholder="Access code"
          />
          <button className="sample">Open library</button>
        </form>
      </article>
    );
  const selected = docs.find((d) => d.id === doc);
  const sample = docs.some(
    (d) => d.name === "Optics-lab.txt" && (!doc || d.id === doc),
  );
  return (
    <>
      <header>
        <strong>
          <Layers size={27} />
          Atlas
        </strong>
        <span>Document intelligence · Joshua Dontheboina</span>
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
            <Upload size={19} /> Open document
            <small>PDF, TXT or MD · Up to 5 MB</small>
          </button>
          {!docs.length ? (
            <button
              className="sample"
              disabled={!!busy}
              onClick={() => upload({})}
            >
              <Plus size={16} />
              Try an optics lab report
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
          {docs.length > 0 && (
            <button disabled={!!busy} className="sample" onClick={clearLibrary}>
              Clear my library
            </button>
          )}
          <a
            className="repo"
            target="_blank"
            rel="noreferrer"
            href="https://github.com/joshuadontheboina/enterprise-document-intelligence-rag-agent"
          >
            View source on GitHub ↗
          </a>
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
                  : "Open a document or try the sample optics report to get started."}
              </p>
            </div>
          )}
          {result && (
            <section>
              <h2>{result.question}</h2>
              <h3>
                <Layers size={19} />{" "}
                {/summari|summary|overview|key points/i.test(result.question)
                  ? "Report highlights"
                  : mode === "OpenAI"
                    ? "Answer"
                    : "Closest passage"}
              </h3>
              <p className="answer">{result.answer}</p>
              {result.note && <small>{result.note}</small>}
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
          {docs.length > 0 && !result && (
            <div className="ideas">
              {[
                "Summarize this document",
                ...(sample
                  ? [
                      "What was the laser wavelength?",
                      "What was the transmission efficiency?",
                      "How long was the optical cable?",
                    ]
                  : []),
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
            {mode === "OpenAI"
              ? "OpenAI processes uploaded text and questions. Verify answers against the sources."
              : "Private browser library · Server stores text for up to 24 hours before cleanup on the next library visit. Use sample files."}
          </small>
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
