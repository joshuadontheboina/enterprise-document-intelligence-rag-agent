# Atlas browser demo

Files are parsed and queried in one browser tab. The first search loads the model from the same site. ONNX Runtime Web embeds the question and passages with MiniLM. The browser ranks passages and candidate sentences by cosine similarity. A keyword fallback is labeled separately. Summary requests return selected excerpts. Refresh to discard the library.

## Rebuild

From the repository root run `python3 encoder.py` before building. This prepares the model from the checked-in copy before Vite empties docs. With Node 22 or later run `cd demo`, `npm ci`, then `npm run build`. Review and commit demo and docs together. The full-stack React frontend lives in web and is built separately.
