# AI and ML engineering guide

## A concrete example

Ask **What happens to average_order_value before the first sale?** The demo defines a function in `ledger/analytics.py` whose documentation promises zero for an empty list. Its implementation divides by the number of orders. With no orders, the expression evaluates `0 / 0` and raises `ZeroDivisionError`. This difference between the contract and the implementation is why a regression test matters.

Search retrieves the definition. Analysis identifies the denominator and missing guard. The generator inserts an early return for an empty list and writes a test for both `[]` and `[2, 4]`. The regression fails on the original and the seven-test patched suite passes. This demonstrates one reproducible repair. It says nothing about accuracy on a general bug benchmark.

## From source code to an answer

### 1. Syntax trees and chunking

A parser builds a tree of language constructs. Tree-sitter locates functions, methods, classes and imports for supported grammars. Python's built-in AST is also used for semantic patterns. A regex can find the word `return` in a string or comment. An AST lets the analyzer distinguish a return statement from those cases.

A whole repository can exceed a model's context window. DevPilot splits text near symbol starts, then subdivides long blocks into windows of up to 50 lines with a soft character limit. Each segment retains a path and one-based inclusive lines. This gives a stable jump target in Monaco. Cross-file relationships still need retrieval.

### 2. Embeddings and the low-cost fallback

An embedding is a vector representation of text. The optional Hugging Face MiniLM sentence transformer runs via ONNX through FastEmbed. Attention contextualizes input tokens, and the sentence-embedding pipeline produces one vector with 384 components. The encoder uses pretrained weights. DevPilot performs inference and does not train or fine-tune the model. Truncation can discard a long function's tail.

The default offline encoder hashes tokens into 384 buckets, uses a sign bit to reduce systematic collision bias, weights repeats by `1 + ln(count)` and normalizes the vector. It preserves lexical overlap and is cheap. Unrelated words can collide, and synonyms can be missed. Use MiniLM for learned semantic similarity.

### 3. Cosine similarity

Cosine similarity is `dot(q, d) / (length(q) × length(d))`. It measures direction, reducing the advantage of long snippets. For example, `[1, 0]` and `[2, 0]` have similarity 1, while `[1, 0]` and `[0, 1]` have similarity 0. PostgreSQL orders by pgvector cosine distance. SQLite uses a dot product over normalized vectors.

### 4. BM25 and reciprocal rank fusion

BM25 ranks lexical evidence. It rewards rare query terms, applies diminishing returns to repeated matches and adjusts for document length. DevPilot splits camelCase and snake_case and indexes file paths and symbol names alongside source. A literal identifier is often a strong signal.

The two rankings have different score scales. DevPilot takes the top 50 candidates from each and adds `1 / (25 + rank)` for each appearance, with ranks starting at zero. A result ranked first and fourth receives `1/25 + 1/28 ≈ 0.0757`. One ranked first in only one list gets `0.04`. An explicit matching symbol adds `0.05`. These are ranking weights, never confidence probabilities.

### 5. Retrieval-augmented generation

RAG retrieves evidence at question time and includes it in a prompt. The app can add nearby callees for a named Python function or replace generic retrieval with actual findings and dependencies. The prompt contains a bounded recent history for the current revision. The client receives source locations from the database independently of generated prose. The links are grounded in indexed ranges, while the model's interpretation and inline reference choices can still be wrong.

### 6. Language models, providers and streams

A generative model predicts successive tokens conditioned on the prompt. LangChain templates separate system instructions from JSON evidence. OpenAI, Gemini's compatible API and Ollama share a streaming transport. The server translates model deltas into newline-delimited JSON. If a model provides only citation markers, the app labels and returns extracted evidence. Offline mode reads docstrings, calls, returns, imports and diagnostics directly. It does not simulate a model.

### 7. Static inspection and bounded repair

Ruff evaluates Python source with project configuration disabled. Custom AST rules flag some unguarded length divisions, mutable default lists and self-comparisons. Findings are hypotheses. A function may intentionally raise on empty input. The reviewer must verify the intended behavior. Optional model inspection accepts only supported severities and line numbers within the reviewed file.

LangGraph carries a typed state through eight roles. Understanding records the snapshot, planning sets a reproduction goal, retrieval gathers context, detection checks the finding, code and test generation produce candidate files, verification runs the tests, and review checks new diagnostics and optional model feedback. These are workflow roles. They do not require eight model instances. An unsuccessful verified model attempt can feed the failure back for at most three attempts total. Invalid model syntax or credentials fail closed. Deterministic fixes make one attempt because identical retries add no information.

### 8. Evaluation and human review

A regression has to fail before a patch and pass afterward. The rest of the discovered tests must pass too. This reduces false fixes but cannot prove correctness. Repository code can manipulate its own test output. Read the test, check the diff and run independent CI. The browser can submit only a decision and digest. The server retrieves the exact stored patch and verifies ownership, revision and state.

## Interview questions and sample answers

**Why use hybrid retrieval for code?** Identifiers such as `tax_amount` need exact matching. A natural-language question about adding a sales levy benefits from semantic retrieval. I combine their ranked lists and then boost literal symbol matches.

**Why not embed a whole file?** A file can cover several unrelated responsibilities. Smaller chunks make evidence more specific, reduce model input and let the editor highlight exact lines. Large functions may still require multiple windows.

**How do incremental indexes work?** I read a commit's tree, compare each blob SHA against the stored path and SHA, remove deleted paths and embed only changed files. A different encoder forces a full re-index. The commit ID scopes search cache keys.

**How would you measure retrieval quality?** Label questions with relevant files and symbol ranges. Measure Recall@5, mean reciprocal rank, cold and warm latency, and citation precision. Compare keyword-only, vector-only and fused search over the same examples. The shipped tests check behavior without claiming a benchmark score.

**What happens if an LLM suggests a broken patch?** The candidate must parse. The original regression must fail and the patched suite must pass. Review rejects new findings. Bounded retries use prior results. A failure cannot reach publication.

**Why isolate code if the repository is mine?** Dependencies, pull requests and generated tests can change what runs. The WASI guest has an explicit read-only file set, no inherited credentials, no network grant and limited fuel, memory, output and time.

**How do you prevent two approval clicks publishing twice?** A conditional SQL update consumes the awaiting-review state once. The digest ties the two files to the job and head. GitHub is an external system, so failures after creating a branch still need reconciliation.

**How do you handle prompt injection?** I treat source and comments as untrusted data and keep model-generated text away from shell commands, credentials and Git operations. Structured output validation, isolated execution and explicit review are stronger controls than prompt wording alone.

**Why use Redis if PostgreSQL stores jobs?** PostgreSQL holds durable job evidence and relationships. Redis serves short-lived search results, rate counters and Celery messages. The queue contains IDs. The worker reloads the authoritative snapshot from SQL.

**Where would the system bottleneck first?** Per-blob GitHub requests, repeated in-memory BM25 construction and model startup are likely bottlenecks. I would measure them independently, persist lexical postings, batch ingestion, and benchmark approximate vector search before adding complexity.

## Three résumé bullets

- Built a React and FastAPI repository assistant with Tree-sitter symbol extraction, incremental GitHub indexing and streaming answers linked to source lines in Monaco.
- Implemented hybrid code retrieval using BM25, 384-dimensional MiniLM embeddings, pgvector cosine search, reciprocal rank fusion and revision-scoped Redis caching.
- Developed an eight-stage LangGraph repair workflow with isolated WebAssembly tests and digest-bound approval, validating a demo fix that reproduced a division-by-zero error and passed seven tests after patching.
