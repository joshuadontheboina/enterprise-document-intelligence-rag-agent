import { mkdirSync, copyFileSync } from "node:fs";
const out = "../docs/engine/";
mkdirSync(out, { recursive: true });
for (const [src, name] of [
  ["../models/model_quantized.onnx", "minilm.onnx"],
  ["../models/tokenizer.json", "tokenizer.json"],
  [
    "node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm",
    "ort-wasm-simd-threaded.wasm",
  ],
]) {
  copyFileSync(src, out + name);
}
copyFileSync("node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.mjs",out+"ort-wasm-simd-threaded.mjs");
