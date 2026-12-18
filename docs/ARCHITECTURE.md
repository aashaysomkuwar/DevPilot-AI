# System architecture

The workspace has three boundaries. The browser presents code, the API authorizes access, and the runner executes untrusted tests with limited capabilities. Only the API's approval handler can invoke GitHub publication.

```mermaid
flowchart TD
    Web["React + Monaco"] --> Proxy["Same-origin /api proxy"]
    Proxy --> API["FastAPI · sessions and ownership"]
    API --> GH["GitHub OAuth and Git data"]
    API --> DB[("PostgreSQL + pgvector")]
    API --> Redis[("Redis cache and limits")]
    API --> Queue["Celery via Redis or local threads"]
    Queue --> Index["Parse, lint and embed"]
    Index --> DB
    Queue --> Graph["LangGraph repair workflow"]
    Graph --> Models["LangChain prompts and model adapters"]
    Graph --> WASI["Read-only WASI sandbox"]
    Graph --> DB
    API --> Chat["Retrieve and stream NDJSON"]
    Chat --> Models
    Chat --> DB
```

## Follow one request

1. The browser posts a question to the same origin with its session cookie. The API verifies the user owns the selected repository and checks rate limits.
2. Search reads the current snapshot. A Redis cache key combines repository, revision, encoder, result count and query digest. On a miss, BM25 and vector search produce ranked lists. Matching function names receive a boost.
3. The chat handler builds numbered evidence. For explicit Python symbols it can add local callees. For architecture or risk questions it can use dependency and finding metadata. The UI receives source locations, then streamed answer fragments, then an ID after persistence.
4. An issue launches a separate job. The worker claims it once. The graph writes progress and test results to SQL, which the UI polls. No model can call the publication endpoint directly.
5. Approval compares the saved SHA-256 digest and base revision, atomically consumes the pending state, and checks current GitHub head and push permission. A branch and PR are created only for an approved GitHub job. The demo has a different apply action.

## Repair workflow

```mermaid
flowchart TD
    A["Understand snapshot"] --> B["Plan reproduction"]
    B --> C["Retrieve evidence"]
    C --> D["Check root cause"]
    D --> E["Generate change"]
    E --> F["Generate regression"]
    F --> G["Verify original and patched suites"]
    G --> H["Review code and findings"]
    H -->|Failed model attempt below limit| E
    H -->|Failed or exhausted| Stop["Stop with diagnostics"]
    H -->|Verified| Review{"User decision"}
    Review -->|Reject| Closed["Keep source unchanged"]
    Review -->|Apply demo| Local["Re-index edited demo"]
    Review -->|Approve publication| Validate{"Head and scope valid?"}
    Validate -->|Yes| Pull["Create branch and pull request"]
    Validate -->|No| Stop
```

## Database architecture

```mermaid
erDiagram
    ACCOUNTS ||--o{ SESSIONS : owns
    ACCOUNTS ||--o{ REPOS : imports
    REPOS ||--o{ FILES : indexes
    REPOS ||--o{ CHUNKS : scopes
    FILES ||--o{ CHUNKS : contains
    REPOS ||--o{ CHATS : grounds
    REPOS ||--o{ JOBS : tracks
    ACCOUNTS {
        string id PK
        string github_id UK
        text token
    }
    REPOS {
        string id PK
        string owner FK
        string name
        string head
        string encoder
    }
    FILES {
        string id PK
        string repo FK
        string path
        string sha
        json findings
    }
    CHUNKS {
        string id PK
        string file FK
        string repo FK
        int start
        int end
        vector embedding
    }
    JOBS {
        string id PK
        string repo FK
        string status
        json patch
        string digest
    }
```

| Table | Stored data and constraints |
| --- | --- |
| accounts | Unique optional GitHub ID, display name and Fernet-encrypted OAuth token. Guest users have no token. |
| sessions | SHA-256 digest of a random cookie, account and seven-day expiry. |
| oauth_states | Independent one-use state digest and PKCE verifier with a ten-minute lifetime. |
| repos | Unique per owner and name, default branch, commit, access flag, index status and embedding mode. |
| files | Unique repository and path, immutable blob SHA, text, language, AST symbols, imports and findings. |
| chunks | Parent file, repository filter, inclusive line range, symbol, body and 384-dimensional vector. SQLite uses JSON and local similarity. |
| chats | One question and completed answer per row, numbered sources and base revision. The UI displays the most recent 30 turns. |
| jobs | Snapshot, issue, status, progress, tests, before and after source, digest and PR URL. |

Foreign keys cascade on deletion. Source text, prompts and patches are sensitive. Use encrypted storage and a narrowly scoped DB role. The schema indexes ownership and foreign keys. Embedding similarity uses exact search. For larger corpora, benchmark approximate search and measure recall before selecting an HNSW configuration.

## Cost and failure behavior

Refresh fetches one tree plus changed blobs. It deletes removed files and regenerates a file's chunks as one transaction. Changing the encoder invalidates all previous embeddings. A failed refresh rolls back and records an error. BM25 currently rebuilds a token index per uncached query. This is linear in indexed text. On a larger deployment, persist postings by revision and limit full-text reads. Redis caches results for three minutes.

SQL holds durable evidence. The local thread executor and free web process can lose running work when stopped. Use a separate worker and a durable broker for sustained use. If publishing fails after a branch is created, inspect the job's branch and GitHub before retrying. The app avoids automatic repeated writes.
