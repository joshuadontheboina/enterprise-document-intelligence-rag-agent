# Publishing Atlas

## Public browser demo

GitHub Pages should use main and /docs. The demo files are already built. Push the commit and check the Pages deployment under Actions. After it finishes, reload the page. Expect “Browser · MiniLM” and a sample optics report. A slow first search is normal. The result note should say MiniLM similarity search. A fallback message means the model could not load.

## Full stack on Render and Neon

1. Create a Neon Postgres project for demo data and copy its SSL-enabled connection URL privately. In the Neon SQL editor enable pgvector with `CREATE EXTENSION IF NOT EXISTS vector;`. The backend creates its own tables on startup.
2. Connect Render to the updated GitHub repository. Create a Blueprint from the main branch using render.yaml. Review the plan and any pricing before applying. The Docker service serves both React and FastAPI on the same host. No separate frontend URL is required.
3. In the Render form set DATABASE_URL to the Neon URL. Set ATLAS_PASSCODE to a private ASCII demo code. Keep SECURE_COOKIE=1 for HTTPS. Use RAG_MODE=local for CPU embeddings without an API key.
4. After deployment, visit the service URL with /health appended and expect status ok. Open the service root and enter the demo code. Test the cable length question. Open another browser profile and verify it has an empty library. Never submit confidential files to this demo.
5. For chat generation, set OPENAI_API_KEY privately in Render and switch RAG_MODE to openai. Keep the code private. Restart, upload the sample again and inspect the citations. This sends content to OpenAI and may cost money. Keep this mode restricted to trusted testers.
6. Retain GitHub Pages for a no-login browser demonstration. The Render URL is a separate deployment. Do not put database secrets, provider keys or an access code in demo, web or docs.

If startup fails, inspect the service logs for database connectivity, vector extension availability and memory limits. Leave the service on local mode until the sample works. Free hosting capacity varies. Use local Docker if the selected tier cannot run the model. A passcode alone is insufficient to operate an unrestricted public API.
