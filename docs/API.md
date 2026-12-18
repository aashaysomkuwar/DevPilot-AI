# API guide

Open [interactive documentation](http://localhost:8000/api/docs) after startup or import [openapi.json](openapi.json) into an API client. The browser uses the same-origin `/api` proxy. Send the returned `dp` cookie on subsequent calls. All POST and DELETE calls require `X-DevPilot: 1`. Browser origins must match `PUBLIC_URL`. JSON payloads are limited to 12,000 bytes.

| Method and path | Behavior |
| --- | --- |
| GET /api/health | Check the schema and Redis when configured |
| POST /api/session | Recover a login or initialize a separate demo |
| GET /api/auth/github | Start OAuth and store one-use state |
| GET /api/auth/callback | Exchange code and verifier for an encrypted token and rotate the session |
| POST /api/logout | Expire the current session |
| DELETE /api/account | Remove stored account, indexes, jobs, conversations and credentials |
| GET /api/repos | List owned repositories |
| POST /api/repos | Submit `{"name":"octocat/Spoon-Knife"}` and poll the returned repository ID |
| GET /api/repos/{rid} | Read status, index metadata, files, findings, jobs and recent turns |
| DELETE /api/repos/{rid} | Remove a non-demo index and its history |
| POST /api/repos/{rid}/refresh | Incrementally refresh GitHub or reset demo files, jobs and chats |
| GET /api/repos/{rid}/file?path=… | Read one indexed source file |
| GET /api/repos/{rid}/search?q=… | Return ranked hits with path, symbol, lines and snippet |
| POST /api/repos/{rid}/chat | Stream `{"question":"Explain checkout"}` responses as NDJSON |
| POST /api/repos/{rid}/inspect | Analyze `path` with an optional `question` |
| POST /api/repos/{rid}/jobs | Enqueue `{"action":"test"}` or `{"action":"fix","issue":"finding ID"}` |
| GET /api/repos/{rid}/jobs/{jid} | Poll for graph events, before and after tests, patch, decision digest and PR URL |
| POST /api/repos/{rid}/jobs/{jid}/decision | Send `digest` and exactly one action of `reject`, `apply` for the demo or `publish` for authenticated GitHub |

## Run a local request

```powershell
$base = "http://localhost:8000/api"
$headers = @{ "X-DevPilot" = "1" }
Invoke-RestMethod "$base/session" -Method Post -Headers $headers -Body '{}' -ContentType 'application/json' -SessionVariable dp
$repos = Invoke-RestMethod "$base/repos" -WebSession $dp
$id = $repos[0].id
Invoke-RestMethod "$base/repos/$id/search?q=checkout" -WebSession $dp
```

Chat starts with a `sources` array of path and inclusive line ranges. Parse each subsequent line as JSON. Append `delta` fragments to the view. Only a final `done` ID confirms persistence. An `error` record indicates an interrupted stream. Reopen the index if the saved source revision has changed.

Unauthenticated sessions return 401. Origin or destination checks return 403. Unknown and unowned resources return 404. A stale patch or duplicate decision returns 409. Invalid fields return 422. Rate limits return 429. A broker failure returns 503. GitHub and model failures must be inspected through the repository or job status as well as the HTTP status.
