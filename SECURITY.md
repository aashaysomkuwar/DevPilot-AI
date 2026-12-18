# Security and operating boundaries

## Trust model

Treat all imported text, model output and test logs as hostile. The GitHub adapter only accepts an owner and repository name. It fetches a default-branch commit and regular blobs using fixed GitHub API hosts. It skips symlinks, submodules, hidden paths, common secret filenames, generated dependency directories and disallowed paths. It never executes Git hooks, installs repository dependencies or accepts shell commands. The filters cannot detect every credential. Do not import a repository containing secrets.

The importer rejects truncated Git trees, more than 800 selected files or over 12 MB of selected text. The per-file ceiling is 150,000 bytes and very long lines are skipped. Paths are restricted to a conservative ASCII subset. Tree-sitter supports Python, JavaScript, TypeScript, TSX, Java, Go and C++ here. Other admitted files use text chunks. Index refresh is manual. Large monorepos and full cross-language type resolution are outside this version's scope.

## Sandbox

The test runner verifies the interpreter SHA-256 and launches a trusted runner process with isolated Python startup. Repository Python executes inside Wasmtime with the WASI Python interpreter. Its only preopened directory is a temporary read-only copy of selected Python files. The guest receives no inherited environment, stdin, host sockets or writable directories. It uses a 128 MiB guest memory limit, 5 billion fuel units, an eight-second epoch interruption, a 30-second process timeout and up to 16 KiB of captured output. The process timeout includes compilation. There is no native execution fallback.

These are guest limits. The host compiler, parser and worker use additional resources. Linting and parsing still take place in trusted processes. For hostile public workloads, isolate workers at the infrastructure level, limit outbound access, apply container quotas and update pinned dependencies. Test output can be forged by malicious Python code even in isolation. Require independent protected CI and review before merging any proposal.

## Authentication and data

The session cookie is HttpOnly and SameSite Lax, with Secure enabled in production. Only session digests are persisted. OAuth uses a ten-minute state record and PKCE S256. Encrypt tokens under a unique random application key, shared by API and workers. Rotating this key requires GitHub reauthorization. Sign-out invalidates one session. Deleting the workspace removes local SQL records. Revoke the OAuth app separately in GitHub to invalidate upstream access.

Repository text, patches, findings and conversations reside in SQL. Cached snippets in Redis expire after 180 seconds. Use private networks, TLS and encrypted backups with documented retention. Configure an orphaned-guest cleanup policy before public use. Permission revocation at GitHub does not erase already indexed private snapshots. Remove them explicitly. The application scopes all reads by owner, but this build has no organization-level synchronization of revocations.

The cloud providers require explicit server opt-in. They may receive source, prompts, past turns, diffs and diagnostic output. Disable model tracing unless its destination is trusted. Suppress request query strings in infrastructure logs, especially on OAuth callbacks. Never publish credentials or share local databases. A secret exposed through a commit must be revoked and replaced.

## Human approval

A job can propose only a Python source module and one root-level regression file. Static checks and tests do not replace a review. A verified job has a digest of its repository, ID, base revision and stored patch. The API consumes that decision once and verifies repository ownership and branch head. It never auto-merges or pushes directly to the base branch. The GitHub code path can create a branch before PR submission fails. Inspect the reported branch before taking recovery action.
