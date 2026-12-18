import httpx
from sqlalchemy import delete, select

from . import github
from .analysis import LANGS, analyze, eligible, segments, tree
from .config import BASE, cfg, event
from .db import Chunk, File, Repo, Session, User, now
from .rag import vectors


def example(files=None):
    if files is None:
        files = {
            p.relative_to(BASE / "demo").as_posix(): p.read_text(encoding="utf-8")
            for p in (BASE / "demo").rglob("*")
            if p.is_file() and eligible(p.relative_to(BASE / "demo").as_posix())
        }
    result = {p: (github.digest(text), text) for p, text in files.items()}
    return (
        "main",
        github.digest("".join(p + result[p][0] for p in sorted(result))),
        False,
        result,
        0,
    )


def index(db, repo, local=None):
    current = {f.path: f for f in db.scalars(select(File).where(File.repo == repo.id))}
    known = {p: f.sha for p, f in current.items()} if repo.encoder == cfg.embeddings else {}
    branch, head, private, updates, skipped = (
        example(local)
        if repo.is_demo
        else github.snapshot(db.get(User, repo.owner), repo.name, known)
    )
    if not updates:
        raise ValueError("No supported text files found.")
    for p in current.keys() - updates.keys():
        db.delete(current[p])
    pending = []
    changed = 0

    def save():
        if not pending:
            return
        values = vectors([f"{path} {c.name} {c.body}" for path, c in pending])
        for (_, c), vec in zip(pending, values, strict=True):
            c.embedding = vec
            db.add(c)
        db.flush()
        pending.clear()

    for path, (sha, code) in updates.items():
        if known.get(path) == sha:
            continue
        changed += 1
        f = current.get(path)
        if f:
            db.execute(delete(Chunk).where(Chunk.file == f.id))
        else:
            f = File(repo=repo.id, path=path)
            db.add(f)
        f.sha = sha
        f.content = code
        f.language = LANGS.get(path.split(".")[-1].lower()) or LANGS[path.split("/")[-1]]
        f.symbols, f.dependencies = tree(code, f.language)
        f.findings = analyze(path, code)
        db.flush()
        for seg in segments(code, f.symbols):
            pending.append((path, Chunk(repo=repo.id, file=f.id, **seg)))
            if len(pending) == 64:
                save()
    save()
    repo.status = "ready"
    repo.head = head
    repo.branch = branch
    repo.private = private
    repo.skipped = skipped
    repo.updated = now()
    repo.encoder = cfg.embeddings
    repo.error = ""
    db.flush()
    event("indexed", repo=repo.id, changed=changed, files=len(updates))
    return changed


def refresh(rid):
    with Session() as db:
        repo = db.get(Repo, rid)
        if not repo or repo.status != "indexing":
            return
        try:
            index(db, repo)
            db.commit()
        except Exception as e:
            db.rollback()
            if not db.get(Repo, rid):
                return
            event("index_error", error=type(e).__name__, repo=rid)
            msg = "Index failed. Check access, model availability and service logs."
            if isinstance(e, httpx.HTTPStatusError):
                msg = f"GitHub HTTP {e.response.status_code}. Check access and API limits."
            if type(e) is ValueError:
                msg = str(e)[:200]
            repo.status = "error"
            repo.error = msg
            db.commit()
