# Verification record

Local checks performed on 18 December 2026. These results describe the available Linux test environment. They do not establish live deployment, production hardening, model accuracy or recruiter outcomes.

| Check | Observed outcome |
| --- | --- |
| Backend on SQLite | 42 passed |
| Same backend tests on PostgreSQL 16 with pgvector and Redis | 42 passed, with no pending Alembic changes |
| Lint and dependencies | Ruff checks passed and pip reported no broken requirements |
| Frontend | Three Vitest tests passed. TypeScript and Vite built successfully. The lazy-loaded Monaco bundle triggers a size warning. |
| Chromium against SQLite and local threads | Desktop and mobile workflow passed |
| Chromium against PostgreSQL, Redis, Celery and MiniLM | The same workflow passed with a real worker and local ONNX embeddings |
| Real public GitHub reads | Imported octocat/Spoon-Knife at d0dd1f61b33d64e29d8bc1372a94ef6a2fee76a9, retrieved three files, refreshed with zero changes and found index.html through search |
| Sandbox | Separate tests checked blocked host file access, guest write denial, absent credential and socket capability, infinite loop exhaustion and rejection of zero discovered tests |
| Demo repair | Empty input triggered ZeroDivisionError before the patch. Seven tests passed after the change. The mutable-list repair was also exercised. |
| Local model | Qwen2.5-Coder 0.5B streamed through Ollama. The small model returned weak output including a citation-only answer. A subsequent unit test checks a labeled extractive fallback for that case. |
| Provider simulations | Mock HTTP tests exercised OpenAI and Gemini stream formats, private GitHub reads, OAuth state replay protection, and approval-gated Git data writes. Mock model responses exercised the retry limit. |
| Compose | Docker Compose configuration validated. No daemon was available to launch the images. |

The local run did not establish successful live private-repository access, real OAuth callbacks, real PR creation, paid model quality, Windows execution, hosted service behavior or the GitHub Actions release job. Verify these separately with authorized accounts before offering a public multi-user service.

## Repeat the checks

Run the backend commands from `backend` using the project environment. Use a dedicated disposable PostgreSQL and Redis for integration tests.

```bash
python fetch_runtime.py
python -m pytest tests -q
ruff check app tests
alembic upgrade head
alembic check
```

Use the last two commands on an empty PostgreSQL database with `DATABASE_URL` set. Set `TEST_DATABASE_URL` and `TEST_REDIS_URL` before repeating pytest against that disposable stack. The fixture uses a temporary SQLite database when those variables are absent.

From `frontend` run `npm ci`, `npm test` and `npm run build`. With the workspace running, install Playwright Chromium via `python -m playwright install chromium`. Set `DEV_URL` to the same browser URL as `PUBLIC_URL` and run `python scripts/e2e.py` from the root. The browser creates its own isolated guest session. Set `CAPTURE_DIR` if screenshots are wanted.

The screenshot files in this directory were captured from the running local app. The test cases above are counted once per configuration. They are not 84 distinct backend checks.
