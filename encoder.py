"""CPU inference for quantized MiniLM. Model files are fetched at build time."""

import hashlib
import os
import urllib.request
from functools import lru_cache
from pathlib import Path
from threading import Lock

ROOT = Path(os.getenv("MODEL_DIR", "models"))
BASE = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/"
FILES = {
    "onnx/model_quantized.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}
lock = Lock()


def download():
    ROOT.mkdir(exist_ok=True, parents=True)
    for name, digest in FILES.items():
        bundled = Path("docs/engine") / (
            "minilm.onnx" if name.endswith(".onnx") else "tokenizer.json"
        )
        path = ROOT / Path(name).name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        if (
            bundled.exists()
            and hashlib.sha256(bundled.read_bytes()).hexdigest() == digest
        ):
            path.write_bytes(bundled.read_bytes())
            continue
        with urllib.request.urlopen(BASE + name, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected model checksum for {name}")
        path.write_bytes(data)


@lru_cache(maxsize=1)
def load():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    session = ort.InferenceSession(
        str(ROOT / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    return tokenizer, session


def encode(texts):
    import numpy as np

    vectors = []
    with lock:
        tokenizer, session = load()
        for start in range(0, len(texts), 8):
            batch = tokenizer.encode_batch(texts[start : start + 8])
            mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
            inputs = {
                "input_ids": np.array([b.ids for b in batch], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(mask),
            }
            hidden = session.run(None, inputs)[0]
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(
                axis=1, keepdims=True
            )
            pooled /= np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            vectors.extend(pooled.tolist())
    return vectors


if __name__ == "__main__":
    download()
