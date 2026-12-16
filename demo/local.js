const library = [];
const stop = new Set(
  "a an the how what which where who is are of for from to do does did can i we in on and be by it many much our my when should about me tell please have has this that at after within".split(
    " ",
  ),
);
function words(text) {
  return new Set(
    (text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [])
      .filter((t) => !stop.has(t))
      .map((t) => (t.length > 4 ? t.replace(/s$/, "") : t)),
  );
}
function similarity(q, t) {
  const overlap = [...q].filter((w) => t.has(w)).length;
  return { overlap, score: overlap / Math.sqrt(q.size * t.size || 1) };
}

async function pages(file) {
  if (file.size > 5000000) throw Error("Choose a document smaller than 5 MB.");
  if (/\.(txt|md)$/i.test(file.name)) return [await file.text()];
  if (!/\.pdf$/i.test(file.name))
    throw Error("Choose a PDF, TXT or Markdown file.");
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = (
    await import("pdfjs-dist/build/pdf.worker.min.mjs?url")
  ).default;
  const task = pdfjs.getDocument({
    data: await file.arrayBuffer(),
    isEvalSupported: false,
    useSystemFonts: true,
  });
  task.onPassword = () => task.destroy();
  try {
    const pdf = await task.promise;
    if (pdf.numPages > 100) throw Error("Maximum 100 pages.");
    const texts = [];
    for (let i = 1; i <= pdf.numPages; i++) {
      const page = await pdf.getPage(i);
      const content = await page.getTextContent();
      texts.push(
        content.items
          .map((t) => t.str || "")
          .join(" ")
          .replace(/ +/g, " "),
      );
    }
    return texts;
  } finally {
    await task.destroy();
  }
}
export async function api(url, options) {
  if (options?.method === "DELETE") {
    library.length = 0;
    return { ok: true };
  }
  if (!options)
    return {
      mode: "Browser · MiniLM",
      documents: library.map(({ id, name, parts }) => ({
        id,
        name,
        chunks: parts.length,
      })),
    };
  if (url === "/api/documents") {
    const file = options.body.get("file");
    const texts = await pages(file);
    const body = texts.join("\n");
    if (!body.trim())
      throw Error("No readable text. Scanned pages need OCR first.");
    if (body.length > 200000) throw Error("Maximum 200,000 characters.");
    if (library.some((d) => d.body === body))
      throw Error("Already indexed. Select the document in your library.");
    const id = library.length + 1,
      parts = [];
    texts.forEach((page, i) => {
      for (let start = 0; start < page.length; start += 760) {
        const passage = page.slice(start, start + 900).trim();
        if (passage)
          parts.push({
            name: file.name,
            doc: id,
            ordinal: parts.length + 1,
            page: i + 1,
            passage,
            tokens: words(passage),
          });
        if (start + 900 >= page.length) break;
      }
    });
    library.unshift({ id, name: file.name, parts, body });
    return { id };
  }
  const { doc, question } = JSON.parse(options.body),
    q = words(question);
  const parts = library
    .filter((d) => !doc || doc === d.id)
    .flatMap((d) => d.parts);
  const response = (sources, note) => ({
    sources,
    note,
    answer: sources.map((s, i) => s.quote + " [" + (i + 1) + "]").join("\n"),
  });
  if (
    /\b(summary|summari[sz]\w*|overview|key points|main points|tldr)\b/i.test(
      question,
    )
  ) {
    const chosen = [],
      seen = new Set();
    for (let i = 0; i < Math.min(8, parts.length); i++) {
      const part =
        parts[
          Math.round(
            (i * (parts.length - 1)) /
              Math.max(1, Math.min(8, parts.length) - 1),
          )
        ];
      const candidates = part.passage
        .split(/(?<=[.!?])\s+|\n+/)
        .map((t) => t.trim())
        .filter((t) => t && !seen.has(t));
      const sentences = candidates.filter(
        (s) => s.split(/\s+/).length >= 4 && /[.!?]$/.test(s),
      );
      for (const quote of (sentences.length ? sentences : candidates).slice(
        0,
        parts.length === 1 ? 4 : 1,
      )) {
        chosen.push({ ...part, quote });
        seen.add(quote);
      }
    }
    if (chosen.length)
      return response(
        chosen.slice(0, 4),
        "Selected excerpts from up to eight passages.",
      );
  }
  let note = "MiniLM similarity search · Check the original passage.";
  try {
    const { find } = await import("./semantic.js");
    const match = await find(question, parts);
    if (match) return response([match], note);
    note = "Low semantic similarity. Showing a keyword match.";
  } catch (error) {
    console.warn("MiniLM unavailable", error);
    note = "The model could not load. Using word matches only.";
  }
  const candidates = library
    .filter((d) => !doc || doc === d.id)
    .flatMap((d) => d.parts)
    .map(({ tokens, ...p }) => ({ ...p, ...similarity(q, tokens) }))
    .filter((p) => p.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 4);
  const hits = candidates
    .flatMap((p) =>
      p.passage
        .split(/(?<=[.!?])\s+|\n+/)
        .map((s) => ({ ...p, quote: s.trim(), ...similarity(q, words(s)) })),
    )
    .filter(
      (h) =>
        h.overlap >= Math.min(q.size, Math.max(1, Math.ceil(q.size * 0.5))),
    )
    .sort((a, b) => b.overlap - a.overlap || b.score - a.score);
  if (!hits.length || !q.size)
    return {
      answer:
        "I couldn't find enough evidence. Try words from the document or select a different file.",
      sources: [],
      note: note.includes("could not load") ? note : "",
    };
  return response([hits[0]], note);
}
