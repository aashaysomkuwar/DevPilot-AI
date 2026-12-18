# Windows and VS Code setup

## First run

1. Install 64-bit Python 3.12 with the Windows Python launcher, Node.js 24, Git and VS Code. Add the Microsoft Python and Python Debugger extensions. Run `py -3.12 --version` and `node --version` in PowerShell.
2. Extract the ZIP to a short path such as `C:\src\DevPilot`. Open the folder containing the README. Keep the original `backend/demo` files unchanged so the reset action works.
3. Choose **Terminal → New Terminal** and run `.\scripts\start.ps1`. The script creates a private `.env` if missing. It preserves existing settings.
4. Open [localhost:5173](http://localhost:5173). Wait for indexing. The first sandbox test compiles the WASI interpreter and can take longer than subsequent tests. Stop the launcher with Ctrl+C.
5. For debugging, use **Python → Select Interpreter** and select `.venv\Scripts\python.exe`. Stop the launcher first. In **Run and Debug** select the **DevPilot** compound and press F5.

## Manual startup

Use these commands if local PowerShell policy prevents script execution. Start in the project root. After creating the environment you can invoke its Python directly without activating it.

```powershell
py -3.12 scripts\bootstrap.py
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python.exe backend\fetch_runtime.py
npm.cmd --prefix frontend ci
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal at the project root run `npm.cmd --prefix frontend run dev -- --host localhost --port 5173 --strictPort`. Use the hostname configured in `PUBLIC_URL`. The default SQLite database lives under `backend`. Do not share it.

## Full local stack

Start Docker Desktop with Linux containers. Run `py -3.12 scripts\bootstrap.py` followed by `docker compose up --build` from the project root. Compose binds only ports 5173 and 8000 to loopback. PostgreSQL and Redis have internal addresses. Migrations run before the worker starts. Inspect logs with `docker compose logs --tail 80 api worker` and stop with `docker compose down`. The named volumes persist. Local database credentials in the Compose file are for a private developer machine only.

## Configure models

Edit the root `.env` and restart the API and worker together. For Compose run `docker compose up -d --build`. Keep the same embedding model in both processes. Refresh imported indexes after changing encoders. Resetting a demo deletes its chat and run history.

| Goal | Settings | What happens |
| --- | --- | --- |
| Fully local after setup | `MODEL_PROVIDER=offline` and `EMBEDDINGS=hash` | Extractive answers and deterministic repair rules. No paid inference. |
| Neural semantic search | `EMBEDDINGS=minilm` | FastEmbed downloads a Hugging Face ONNX MiniLM model on first use. Allow that download in each process or prewarm its cache. |
| Local generation | `MODEL_PROVIDER=ollama` and `MODEL_NAME=qwen2.5-coder:7b` | Run `ollama pull qwen2.5-coder:7b` on a machine with sufficient memory. Start Ollama before asking a question. |
| OpenAI | `MODEL_PROVIDER=openai`, `OPENAI_API_KEY`, `MODEL_NAME` | Use a chat-completions model available to your account. |
| Gemini | `MODEL_PROVIDER=gemini`, `GEMINI_API_KEY`, `MODEL_NAME` | Use an available model on the Gemini OpenAI-compatible endpoint. |

For either hosted model explicitly set `ALLOW_REMOTE_CODE=true` only when you have permission to transmit the indexed code. Provider charges can apply. Credentials belong exclusively in server settings. No hosted model is required for the demo.

With Docker Desktop, an Ollama instance running on the host may require `OLLAMA_URL=http://host.docker.internal:11434` and a firewall rule limited to Docker. Keep the Ollama service private. For offline operation with MiniLM already cached, set `HF_HUB_OFFLINE=1` in the process environment.

## Import GitHub code

Open the repository selector and enter `owner/repository`. The local profile can read public repositories without login, subject to GitHub API limits. Use **Settings → Connect GitHub** for authorized access. A new sign-in has its own workspace. Import the repository while signed in to use publication.

Create an OAuth app under the intended GitHub account. For local setup use `http://localhost:5173` as its homepage and `http://localhost:5173/api/auth/callback` as the callback. Set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` privately, retain the generated `SECRET_KEY`, then restart. The default `public_repo` scope allows public repository writes when the user has permission. Select `GITHUB_SCOPE=repo` only when broad private repository access is acceptable. Reauthorize after changing scopes.

## Troubleshooting

- **403 on a write** — Use the exact origin in `PUBLIC_URL`. Avoid interchanging localhost and 127.0.0.1 in the browser.
- **GitHub 403 or 404** — Verify the repository spelling, quota, account permission and any organization authorization. Refresh retries the index.
- **No tests discovered** — This runner needs Python tests named `test*.py` and importable test folders with `__init__.py`. Third-party packages, services, compiled extensions and pytest fixtures require separate CI.
- **Queued indefinitely** — Check the worker and Redis address. A thread-mode service restart can interrupt work. Re-run after recovery. An indexing lock may be retried after 30 minutes.
- **Runtime checksum failure** — Re-run `python backend/fetch_runtime.py`. Never bypass checksum verification.
