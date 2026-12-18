# DevPilot

A repository workspace for tracing code, finding defects and reviewing tested Python fixes. Search an indexed GitHub snapshot, follow file and line references into Monaco, and review a patch and its regression test before approving any write.

![DevPilot dashboard from the browser test](docs/workspace.png)

## Try it on Windows

Use Python 3.12, Node.js 24 with npm, Git and VS Code. Open the extracted project folder in VS Code and run this in the integrated PowerShell terminal.

```powershell
.\scripts\start.ps1
```

The launcher creates a local environment, installs dependencies, verifies the WASI interpreter and starts both servers. First setup requires internet. The default demo then runs without network access or paid API keys. No real GitHub repository is needed for the example.

- Open [DevPilot](http://localhost:5173) and [local API docs](http://localhost:8000/api/docs).
- Ask **Explain the checkout flow**, then select a source to jump to the cited code.
- Open **Division by zero on empty input** and select **Generate fix**. Inspect the failing regression on the original source and seven passing tests after the change.
- Review the diff and test tab. Select **Apply to demo** and **Confirm approval** to re-index just the changes. The reset button restores the sample. No GitHub branch is created for this exercise.

For the PostgreSQL, pgvector, Redis and Celery stack, start Docker Desktop with Linux containers and run `.\scripts\start.ps1 -Compose`. On macOS or Linux use `bash scripts/start.sh` or `bash scripts/start.sh --compose`. Use one stack at a time.

## Explore the project

| Location | Responsibility |
| --- | --- |
| [React workspace](frontend/src) | TypeScript, Tailwind, shadcn-style Radix components, Zustand, TanStack Query, Framer Motion, local Monaco workers |
| [FastAPI application](backend/app/main.py) | Session checks, repository authorization, history, streaming, job endpoints and explicit approval |
| [Source analysis](backend/app/analysis.py) | Tree-sitter, Python AST, Ruff, optional model inspection |
| [Retrieval](backend/app/rag.py) | BM25, 384-dimensional embeddings, rank fusion and Redis |
| [Agent graph](backend/app/agents.py) | Eight LangGraph nodes with verification feedback |
| [Test runner](backend/app/runner.py) | Wasmtime, WASI Python, read-only source and execution limits |
| [GitHub adapter](backend/app/github.py) | OAuth with PKCE, Git tree snapshots and reviewed publication |
| [Migration](backend/migrations/versions/0001_initial_schema.py) | Relational schema and pgvector |
| [Automated checks](.github/workflows/ci.yml) | API, UI, database, browser and Compose configuration |
| [Manual deployment](.github/workflows/deploy.yml) | Release a checked commit to existing Render and Vercel services |

## Guides

- [Windows, VS Code and model configuration](docs/SETUP.md)
- [System and database architecture](docs/ARCHITECTURE.md)
- [AI and ML concepts, interview practice and résumé bullets](docs/ENGINEERING.md)
- [API guide](docs/API.md) and [OpenAPI schema](docs/openapi.json)
- [Deployment and operations](docs/DEPLOYMENT.md)
- [Security and supported scope](SECURITY.md)
- [Verification record](docs/VERIFICATION.md)

## Supported scope

The app indexes a bounded selection of source and documentation on the default branch. Refresh compares immutable blob IDs. Semantic retrieval uses MiniLM when enabled. The lightweight default uses feature hashing, direct code extraction and two deterministic Python repairs. OpenAI, Gemini and Ollama can provide generation and additional inspection. Automatic verification supports Python standard-library `unittest` suites in WASI. A passing sandbox run is evidence for human review. Run the repository’s own CI before merging.

![Reviewing the patch and regression test](docs/review.png)
