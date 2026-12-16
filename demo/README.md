# Atlas browser demo

The portfolio demo runs in one browser tab. It extracts text with PDF.js or the File API, splits it into overlapping windows, ranks passages by cosine similarity of binary term vectors and quotes the closest sentence. Reloading clears the library. The optics report is synthetic.

The main application in the parent directory includes the FastAPI, PostgreSQL and LangGraph implementation. GitHub Pages serves only the client demo.

## Rebuild

From this folder with Node 22 or later, run `npm ci` followed by `npm run build`. Review the generated files in ../docs before committing. GitHub Pages serves that directory on main.
