import { Tokenizer } from "@huggingface/tokenizers";
import * as ort from "onnxruntime-web/wasm";

let loading;
async function load() {
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.wasmPaths = new URL("./engine/", document.baseURI).href;
  const root = ort.env.wasm.wasmPaths;
  const tokenizer = new Tokenizer(
    await (await fetch(root + "tokenizer.json")).json(),
    { do_lower_case: true },
  );
  const session = await ort.InferenceSession.create(root + "minilm.onnx", {
    executionProviders: ["wasm"],
  });
  return async (text) => {
    const ids = tokenizer.encode(text).ids.slice(0, 256);
    ids[ids.length - 1] = 102;
    const n = ids.length;
    const tensor = (values) =>
      new ort.Tensor("int64", BigInt64Array.from(values, BigInt), [1, n]);
    const results = await session.run({
      input_ids: tensor(ids),
      attention_mask: tensor(ids.map(() => 1)),
      token_type_ids: tensor(ids.map(() => 0)),
    });
    const data = results[session.outputNames[0]].data;
    const v = new Float32Array(data.length / n);
    for (let i = 0; i < data.length; i++) v[i % v.length] += data[i];
    const norm = Math.hypot(...v) || 1;
    return v.map((x) => x / norm);
  };
}
const dot = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0);
export async function find(question, parts) {
  const encode = await (loading ??= load());
  const q = await encode(question);
  const ranked = [];
  for (const part of parts) {
    part.embedding ??= await encode(part.passage);
    ranked.push({ part, score: dot(q, part.embedding) });
    if (ranked.length % 4 === 0)
      await new Promise((resolve) => setTimeout(resolve, 0));
  }
  const top = ranked.sort((a, b) => b.score - a.score).slice(0, 4);
  let best = null;
  for (const { part, score } of top) {
    if (score < 0.18) continue;
    const sentences = part.passage
      .split(/(?<=[.!?])\s+|\n+/)
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 24);
    for (const quote of sentences) {
      const similarity = dot(q, await encode(quote));
      if (similarity >= 0.32 && (!best || similarity > best.score))
        best = { ...part, quote, score: similarity };
    }
  }
  return best;
}
