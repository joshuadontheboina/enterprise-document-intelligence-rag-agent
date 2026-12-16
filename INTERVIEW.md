# Atlas | College placement interview practice

## Your first 90 seconds

Use this as a rehearsal after running the project. Describe your own work accurately, including any AI assistance. Replace the example with a change you made and tested yourself.

> Imagine a student returning from fieldwork who wants to know when to submit travel receipts. The answer is buried in a policy PDF. Atlas lets them ask that question and see both the deadline and the exact passage that supports it.
>
> The application has two paths. During ingestion, FastAPI extracts the text page by page, LangChain splits it into overlapping passages, and the backend stores each passage with its vector and page number in PostgreSQL. During a query, the backend represents the question in the same vector space and ranks passages by cosine similarity.
>
> I use LangGraph to make the decision points explicit. If the retrieved context looks too weak, the workflow stops. Otherwise, in semantic mode a chat model returns claims with source numbers and quotes. The backend checks that the source exists and the quote occurs in that passage. React displays the passage with the quote highlighted.
>
> I can demonstrate this offline with a simpler word-matching mode. It found the receipt deadline but missed the phrase “expense vouchers.” That example shows why I included semantic embeddings and why I would evaluate paraphrases separately. For larger document collections, the first bottleneck I would investigate is the exact vector scan.

## Three-minute live demo

| Time | Action | What to explain |
| --- | --- | --- |
| 0–30 seconds | Start with the app already running. Point out Local demo. Load the sample policy. | Indexing happens once per file and embedding model. |
| 30–70 seconds | Ask “When should I submit travel receipts?” Open the evidence. | Trace 14 calendar days to page 1. Show the original passage. |
| 70–105 seconds | Upload the lab handbook. Repeat the question with only that file selected. | A document filter changes the candidate set. Insufficient evidence is an expected answer. |
| 105–135 seconds | Choose All documents. Ask “How long do I have to file expense vouchers?” | Explain why word matching misses the paraphrase. Do not promise the LLM will fix every miss. |
| 135–180 seconds | Open /docs, then rag.py and storage.py. | Show the query schema, conditional graph edges and SQL dot product. |

If Wi-Fi fails, use a previously built demo image. Rehearse before the interview. If the sample is already indexed, select it in the library. Keep the terminal open with test output.

## Technical questions and model answers

### Foundations

**1. What is RAG?** Retrieval-augmented generation searches external information at question time and uses the retrieved text to condition generation. In Atlas the OpenAI mode implements this. The local demonstration extracts a sentence.

**2. Why use RAG instead of fine-tuning?** A change to the travel policy can be reflected by indexing revised text without training a model. Fine-tuning can shape style or behavior. It does not by itself provide a source passage. Atlas currently keeps both revisions if the bytes change, so version control is future work.

**3. What exactly is an embedding?** A vector of numbers representing an input. Learned embeddings aim to place related meanings near one another. The offline version hashes unique words into 512 buckets, so it loses order and can have collisions. It has no learned understanding of synonyms.

**4. Explain cosine similarity on a whiteboard.** Divide the dot product by the product of the two vector lengths. For a question (3,4) and passage (0,5), the dot product is 20 and both lengths are 5. Similarity is 0.8. Normalizing once gives (0.6,0.8) and (0,1), whose dot product is also 0.8. The score is not an 80% probability of correctness.

**5. Why use the same embedding model?** Vector coordinates depend on the model. Equal dimensions alone do not guarantee compatible meanings. Atlas filters documents by model. A model change requires re-embedding the corpus.

**6. Why split a document?** Smaller passages help focus the prompt and preserve traceability. Oversized chunks include unrelated text. Tiny chunks can separate a rule from its exception. The 900 characters and 140 overlap target are starting values. Splitter boundaries can reduce the actual overlap. Splitting per page makes page references reliable but can lose cross-page context.

**7. Why choose four results?** It is a default budget for recall, prompt length and noise. Compare k of 1, 4 and 8 using labeled questions. Greater k can bring in distracting passages. The API caps k at 10.

### Architecture and implementation

**8. What did LangChain do and what did LangGraph do?** LangChain provides splitting and provider adapters. LangGraph carries typed state and decides which node runs next. Show workflow() and follow retrieve → context → generate → verify, or context → abstain.

**9. Is this an autonomous agent?** It is a bounded retrieval workflow with explicit decision rules. It does not choose arbitrary tools, plan actions or retain chat history. A straightforward function could handle this size. Graph nodes make it easier to test branches and add reranking later.

**10. Why FastAPI?** Typed request models validate inputs and generate interactive API docs. Uploads use multipart form data. Queries use JSON. Synchronous handlers suit the current blocking database and model calls. For heavy ingestion I would return a job ID and process it in a worker.

**11. Explain your tables.** documents stores id, filename, digest and model. chunks stores document ID, ordinal, page, passage and embedding. The composite key orders passages within a file. A foreign key links each passage to its document. Inserting both in one transaction prevents partially stored documents.

**12. What if two uploads arrive together?** A digest check saves embedding costs on ordinary duplicates. Two concurrent requests can both pass that check. The unique digest-model constraint lets only one commit the insert. The other returns 409. Both can still incur embedding cost. A job reservation would help.

**13. Where is vector search implemented?** In storage.search PostgreSQL pairs array elements with unnest, sums their products and orders results descending. With N candidate passages of dimension d, scoring takes O(Nd). This implementation uses PostgreSQL arrays. It does not have a pgvector index.

**14. Why PostgreSQL?** One transaction can keep metadata and vectors consistent. For millions of passages, benchmark indexed approximate search with pgvector against exact search. HNSW can reduce query latency at a memory and indexing cost and may miss exact neighbors.

**15. Explain the HTTP response.** A successful query returns an answer, status and ordered sources. Each source contains the original passage, quote, page, ordinal, filename, document ID and score. The UI uses the order for reference labels. Insufficient evidence is a successful request. An empty question fails validation.

**16. What does React actually do?** It maintains the selected file, question, loading, error and result state. It sends a FormData upload, refreshes the library and submits JSON queries. It finds the quote inside the passage and renders it in a mark element. The API key stays on the server.

### Reliability and judgment

**17. Can a citation still be wrong?** Yes. A model could quote “within 14 days” and claim the deadline is 30 days. The string check would pass. Test this by constructing a Claim in tests/test_rag.py. A stronger system could validate numbers, add entailment checks and require human review for consequential decisions.

**18. What if the document tells the LLM to ignore instructions?** Retrieved documents are untrusted input. The system prompt separates instructions from evidence and the model has no external action tools. This reduces exposure. It is insufficient for a shared enterprise deployment. Enforce permissions before retrieval, isolate tenants and test adversarial content.

**19. What happens if the provider fails?** The clients have timeouts and one retry configured. Provider errors handled by the API return 502. Embedding happens before insertion, so a failed embedding request leaves no partially indexed document. A model outage is different from insufficient evidence.

**20. Why can a PDF appear empty?** A scan may contain images without a text layer. The parser rejects all-empty input. Mixed PDFs can skip image-only pages. OCR with page mapping and confidence checks would be a separate processing step.

**21. How would you measure quality?** Label relevant passages and questions with no answer. Measure hit@k as the fraction of answerable questions with a relevant top-k passage. Measure recall@k as the fraction of all relevant passages retrieved per question. Separately score unsupported claims, false answers on unanswerable questions, p95 latency and cost per query.

**22. What results can you defend?** The offline sample check found four expected quotes, correctly declined two unrelated questions and missed one paraphrase. Seven hand-written examples are a smoke check. Never present 6/7 as a production accuracy score. The automated suite checks behavior, including simulated provider responses. Live model quality remains unmeasured.

**23. What would make it enterprise-ready?** Start with identity and document-level access filters, then retention and audit requirements, safe parsing, worker queues, monitoring, backups and load tests. A user-selected document ID is a search preference. It provides no authorization.

**24. How did your physics background help?** Use a genuine example. Normalization and projections are familiar from vectors in physics. Explain why magnitude should not dominate the comparison. Then explain how you would vary one parameter at a time, like chunk size, and measure performance on fixed questions.

## Practical interview drills

1. **Trace a bug.** Suppose the answer is wrong. First inspect retrieved passages. If the right passage is absent, debug extraction, scope, chunk boundaries and ranking. If present, inspect the prompt, claim and quote checks. This separates retrieval failures from generation failures.
2. **Write a test.** Add a second file with exactly the same bytes and a different filename. Expect 409. Then change one character and expect 201. Explain byte identity versus semantic identity.
3. **Make a change you own.** Add a React control for k from 1 to 10, pass it in the query body, inspect /docs and compare the selected sources. Explain why changing k can be invisible when only one passage is relevant.
4. **Run an experiment.** Write ten paraphrases before testing. Record expected source, returned source, answer and elapsed time. Compare both modes if you have API access and use only synthetic text. Keep the same corpus and questions.
5. **Handle ownership questions.** Explain what AI helped scaffold, what you personally changed, what you tested, one observed failure and what remains unverified. Avoid taking credit for external deployment or live model results you have not completed.

## Seven-day rehearsal

| Day | 60–90 minute session | Finish when you can |
| --- | --- | --- |
| 1 | Run the app and both sample documents | Give the demo without notes |
| 2 | Read app.py and use /docs | Explain multipart versus JSON and 409 versus 422 |
| 3 | Read storage.py and draw the schema | Calculate cosine by hand and explain the SQL |
| 4 | Trace rag.py on a hit and a miss | Sketch both branches from memory |
| 5 | Read React and implement the k control | Show a change you can defend |
| 6 | Run tests and evaluate.py | Explain a failure and design a better evaluation |
| 7 | Record your pitch and ask a friend to interrupt | Answer follow-ups in under 45 seconds each |

**Final mock question** — A manager changes the travel deadline from 14 to 21 days. Both files are indexed. Why might the app return 14, and how would you fix it?

Look for document identity, effective dates, superseded versions, filtering before ranking, conflicting evidence, and a regression test. A higher similarity score alone cannot tell you which policy is current.
