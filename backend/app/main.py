"""DevPilot HTTP boundary. Clients supply IDs, never files or patch text for publishing."""

import json
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError

from . import ai, github
from .agents import fingerprint
from .config import cfg, event
from .db import Base, Chat, File, Job, Login, OAuth, Repo, Session, User, dep, engine, now, pg
from .indexer import index
from .rag import cache, search
from .security import limit, lookup, provider, sign_in, user
from .worker import submit


@asynccontextmanager
async def lifespan(app):
    if not pg:
        Base.metadata.create_all(engine)
    yield


def document_header(
    x_devpilot: str = Header("1", description="Required on POST and DELETE requests."),
):
    return x_devpilot


app = FastAPI(
    dependencies=[Depends(document_header)],
    title="DevPilot",
    description="Start a session with POST /api/session. Send cookies and X-DevPilot: 1 on writes. Chat uses newline-delimited JSON. Approval is bound to one verified patch.",
    version="1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)


@app.middleware("http")
async def guard(request: Request, call_next):
    start = time.monotonic()
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if (
            request.headers.get("x-devpilot") != "1"
            or request.headers.get("origin", cfg.public_url) != cfg.public_url
        ):
            return JSONResponse({"detail": "Invalid origin or missing X-DevPilot header"}, 403)
        length = request.headers.get("content-length", "0" if request.method == "DELETE" else "")
        if not length.isdigit() or int(length) > 12000:
            return JSONResponse({"detail": "Invalid request size"}, 413)
    try:
        resp = await call_next(request)
    except Exception as e:
        event("request_error", error=type(e).__name__)
        resp = JSONResponse({"detail": "Request failed. See service logs."}, 500)
    resp.headers.update(
        {
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
        }
    )
    event(
        "request",
        method=request.method,
        path=getattr(request.scope.get("route"), "path", "unknown"),
        status=resp.status_code,
        ms=round((time.monotonic() - start) * 1000),
    )
    return resp


@app.exception_handler(ValueError)
async def invalid(_, e):
    return JSONResponse(
        {"detail": str(e)[:200] if type(e) is ValueError else "Invalid response from a dependency"},
        422,
    )


@app.exception_handler(IntegrityError)
async def conflict(*args):
    return JSONResponse({"detail": "This resource already exists. Refresh and try again."}, 409)


@app.exception_handler(httpx.HTTPError)
async def upstream(*args):
    return JSONResponse(
        {"detail": "External service unavailable. Check access and try again."}, 502
    )


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Import(Body):
    name: str = Field(min_length=3, max_length=150)


class Ask(Body):
    question: str = Field(min_length=2, max_length=2000)


class Run(Body):
    action: Literal["test", "fix"]
    issue: str = Field(default="", max_length=600)


class Decision(Body):
    action: Literal["reject", "apply", "publish"]
    digest: str = Field(pattern="^[0-9a-f]{64}$")


def fields(obj, names):
    return {k: getattr(obj, k) for k in names.split()}


def profile(who):
    return dict(
        name=who.name,
        github=bool(who.github_id),
        oauth=cfg.oauth,
        model=provider(who),
        encoder=cfg.embeddings,
        local=not cfg.production,
    )


def brief(r):
    return fields(r, "id name branch is_demo head private status error skipped updated encoder")


def get_repo(rid: str, who=Depends(user), db=Depends(dep)):
    limit("api" + who.id, 300)
    repo = db.scalar(select(Repo).where(Repo.id == rid, Repo.owner == who.id))
    if not repo:
        raise HTTPException(404, "Repository not found")
    return repo


def ready(repo):
    if repo.status != "ready":
        raise HTTPException(409, "Wait for indexing or retry the import.")


def files_for(db, r):
    return list(db.scalars(select(File).where(File.repo == r.id).order_by(File.path)))


def findings(files):
    return sorted(
        [i for f in files for i in f.findings],
        key=lambda x: ["high", "medium", "low"].index(x["severity"]),
    )


def job_data(j, full=False):
    return fields(
        j,
        "id head status issue action created updated review url"
        + (" tests events patch digest" if full else ""),
    )


def seed(db, who):
    repo = Repo(name="demo/orbit-pay", is_demo=True, owner=who.id)
    db.add(repo)
    db.flush()
    index(db, repo)


@app.get("/api/health")
def health(db=Depends(dep)):
    db.execute(text("SELECT 1 FROM repos LIMIT 1"))
    if cache:
        cache.ping()
    return dict(status="ok", database=engine.dialect.name, redis=bool(cache))


@app.post("/api/session")
def bootstrap(request: Request, response: Response, db=Depends(dep)):
    """Start an isolated guest demo or recover the current login."""
    who = lookup(request, db)
    if not who:
        limit("guest" + (request.client.host if request.client else ""), 12)
        who = User(name="Local developer" if not cfg.production else "Guest developer")
        db.add(who)
        db.flush()
        seed(db, who)
        sign_in(response, who, db)
    return profile(who)


@app.get("/api/auth/github")
def login(request: Request, db=Depends(dep)):
    if not cfg.oauth:
        raise HTTPException(503, "GitHub OAuth is not configured")
    limit("login" + request.client.host, 25)
    state, verifier, url = github.authorize()
    db.execute(delete(OAuth).where(OAuth.expires < now()))
    db.add(OAuth(id=github.digest(state), verifier=verifier, expires=now() + 600))
    db.commit()
    result = RedirectResponse(url)
    result.set_cookie(
        "dp_state", state, httponly=True, secure=cfg.production, samesite="lax", max_age=600
    )
    return result


@app.get("/api/auth/callback")
def callback(request: Request, code: str, state: str, db=Depends(dep)):
    if (
        not cfg.oauth
        or not state
        or not secrets.compare_digest(request.cookies.get("dp_state", ""), state)
    ):
        raise HTTPException(400, "Invalid sign-in state.")
    verifier = db.scalar(
        delete(OAuth)
        .where(OAuth.id == github.digest(state), OAuth.expires > now())
        .returning(OAuth.verifier)
    )
    db.commit()
    if not verifier:
        raise HTTPException(400, "Expired or reused state.")
    ghid, name, token = github.exchange(code, verifier)
    who = db.scalar(select(User).where(User.github_id == ghid))
    if not who:
        who = User(name=name, github_id=ghid, token=token)
        db.add(who)
        db.flush()
        seed(db, who)
    who.name = name
    who.token = token
    db.execute(delete(Login).where(Login.id == github.digest(request.cookies.get("dp", ""))))
    result = RedirectResponse(cfg.public_url + "/")
    result.delete_cookie("dp_state")
    sign_in(result, who, db)
    return result


@app.post("/api/logout")
def logout(request: Request, response: Response, db=Depends(dep)):
    db.execute(delete(Login).where(Login.id == github.digest(request.cookies.get("dp", ""))))
    db.commit()
    response.delete_cookie("dp")
    return {"ok": True}


@app.delete("/api/account")
def remove_account(who=Depends(user), db=Depends(dep)):
    db.delete(who)
    db.commit()
    return {"removed": True}


@app.get("/api/repos")
def repositories(who=Depends(user), db=Depends(dep)):
    return [
        brief(r)
        for r in db.scalars(select(Repo).where(Repo.owner == who.id).order_by(Repo.updated.desc()))
    ]


def enqueue(db, record, action):
    db.commit()
    try:
        submit(action, record.id)
    except Exception:
        if action == "index":
            record.status = "error"
            record.error = "Queue unavailable."
        else:
            record.status = "failed"
            record.review = "Queue unavailable."
        db.commit()
        raise HTTPException(503, "Task queue unavailable.") from None


@app.post("/api/repos", status_code=202)
def connect(payload: Import, who=Depends(user), db=Depends(dep)):
    if not who.github_id and cfg.production:
        raise HTTPException(403, "Connect GitHub first.")
    limit("import" + who.id, 6)
    name = payload.name.removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
    if not github.valid_name(name):
        raise HTTPException(422, "Enter owner/repository or a GitHub URL.")
    repo = Repo(owner=who.id, name=name)
    db.add(repo)
    enqueue(db, repo, "index")
    return brief(repo)


@app.delete("/api/repos/{rid}")
def disconnect(repo=Depends(get_repo), db=Depends(dep)):
    if repo.is_demo:
        raise HTTPException(409, "Reset the demo instead.")
    db.delete(repo)
    db.commit()
    return dict(removed=True)


@app.post("/api/repos/{rid}/refresh", status_code=202)
def refresh(repo=Depends(get_repo), db=Depends(dep)):
    """Reset the example or re-index new and changed GitHub blobs."""
    limit("refresh" + repo.owner, 8)
    if not db.execute(
        update(Repo)
        .where(Repo.id == repo.id, (Repo.status != "indexing") | (Repo.updated < now() - 1800))
        .values(status="indexing", updated=now(), error="")
    ).rowcount:
        raise HTTPException(409, "Indexing in progress")
    if repo.is_demo:
        for cls in (Chat, Job):
            db.execute(delete(cls).where(cls.repo == repo.id))
    enqueue(db, repo, "index")
    return brief(repo)


@app.get("/api/repos/{rid}")
def detail(repo=Depends(get_repo), db=Depends(dep)):
    files = files_for(db, repo)
    jobs = list(
        db.scalars(select(Job).where(Job.repo == repo.id).order_by(Job.created.desc()).limit(40))
    )
    chats = list(
        db.scalars(select(Chat).where(Chat.repo == repo.id).order_by(Chat.created.desc()).limit(30))
    )
    return dict(
        **brief(repo),
        files=[
            dict(
                **fields(f, "path language symbols dependencies"), lines=len(f.content.splitlines())
            )
            for f in files
        ],
        issues=findings(files),
        jobs=[job_data(j) for j in jobs],
        history=[fields(c, "id question answer sources head created") for c in reversed(chats)],
    )


@app.get("/api/repos/{rid}/file")
def read_file(path: str, repo=Depends(get_repo), db=Depends(dep)):
    f = db.scalar(select(File).where(File.path == path, File.repo == repo.id))
    if not f:
        raise HTTPException(404, "File not found")
    return fields(f, "path language content")


@app.get("/api/repos/{rid}/search")
def results(q: str = Query(min_length=2, max_length=400), repo=Depends(get_repo), db=Depends(dep)):
    ready(repo)
    limit("search" + repo.owner, 45)
    return search(db, repo, q, 12)


@app.post("/api/repos/{rid}/chat")
def chat(payload: Ask, repo=Depends(get_repo), db=Depends(dep), who=Depends(user)):
    """Stream NDJSON records containing sources, text deltas and a completion ID."""
    ready(repo)
    limit("chat" + who.id, 15)
    q = payload.question
    history = [
        (c.question, c.answer[:900])
        for c in db.scalars(
            select(Chat)
            .where(Chat.repo == repo.id, Chat.head == repo.head)
            .order_by(Chat.created.desc())
            .limit(4)
        )
    ]
    hits = search(db, repo, q + (" " + history[0][0] if history and len(q.split()) < 4 else ""), 5)
    files = files_for(db, repo)
    if "architect" in q.lower() or "dependenc" in q.lower() or "overview" in q.lower():
        ordered = sorted(
            files,
            key=lambda f: (not f.path.lower().startswith("readme"), -len(f.dependencies), f.path),
        )
        hits = [
            dict(
                path=f.path,
                name="",
                start=1,
                end=min(len(f.content.split("\n")), 20),
                body="\n".join(f.content.split("\n")[:20]),
            )
            for f in ordered[:5]
        ]
    elif any(x in q.lower() for x in ("bug", "issue", "error", "risk")):
        marked = [
            dict(
                path=f.path,
                name="",
                start=max(1, i["line"] - 2),
                end=min(i["line"] + 3, len(f.content.split("\n"))),
                body="\n".join(f.content.split("\n")[max(0, i["line"] - 3) : i["line"] + 3]),
            )
            for f in files
            for i in f.findings
        ]
        if marked:
            hits = marked[:5]
    if (
        hits
        and hits[0].get("name")
        and hits[0]["name"].lower() in q.lower()
        and hits[0]["path"].endswith(".py")
    ):
        import ast

        from .analysis import segments

        try:
            tree = ast.parse(hits[0]["body"])
            called = {
                n.func.id
                for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            }
            support = [
                dict(path=f.path, **seg)
                for f in files
                if any(s["name"] in called for s in f.symbols)
                for seg in segments(f.content, f.symbols)
                if seg["name"] in called and seg["name"] != hits[0]["name"]
            ]
            if support:
                hits = [hits[0], *support[:4]]
        except (SyntaxError, RecursionError):
            pass
    sources = [{k: h[k] for k in ("path", "start", "end")} for h in hits]
    mode = provider(who)
    db.expunge_all()
    db.close()

    def stream():
        yield json.dumps({"sources": sources}) + "\n"
        fragments = []
        try:
            for part in ai.answer(q, hits, files, list(reversed(history)), mode):
                fragments.append(part)
                yield json.dumps({"delta": part}) + "\n"
            with Session() as tx:
                result = Chat(
                    repo=repo.id,
                    head=repo.head,
                    question=q,
                    answer="".join(fragments),
                    sources=sources,
                )
                tx.add(result)
                tx.commit()
                yield json.dumps({"done": result.id}) + "\n"
        except Exception as e:
            event("generation_failed", error=type(e).__name__)
            yield (
                json.dumps({"error": "Answer interrupted. Check model connectivity and retry."})
                + "\n"
            )

    return StreamingResponse(
        stream(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"}
    )


@app.post("/api/repos/{rid}/jobs", status_code=202)
def start(payload: Run, repo=Depends(get_repo), db=Depends(dep), who=Depends(user)):
    ready(repo)
    limit("jobs" + who.id, 8)
    issue = None
    if payload.action == "fix":
        issue = next((x for x in findings(files_for(db, repo)) if x["id"] == payload.issue), None)
        if not issue:
            raise HTTPException(404, "Unknown finding")
        if (
            not issue["path"].endswith(".py")
            or issue["path"].startswith("tests/")
            or issue["path"].split("/")[-1].startswith("test")
        ):
            raise HTTPException(422, "Automatic repairs are limited to Python source modules.")
        if provider(who) == "offline" and not issue.get("auto"):
            raise HTTPException(422, "This repair needs a configured language model.")
    job = Job(repo=repo.id, head=repo.head, issue=issue, action=payload.action)
    db.add(job)
    enqueue(db, job, "job")
    return job_data(job, True)


def get_job(jid: str, repo=Depends(get_repo), db=Depends(dep)):
    job = db.scalar(select(Job).where(Job.id == jid, Job.repo == repo.id))
    if not job:
        raise HTTPException(404, "Unknown run")
    return job


@app.get("/api/repos/{rid}/jobs/{jid}")
def status(job=Depends(get_job)):
    return job_data(job, True)


@app.post("/api/repos/{rid}/jobs/{jid}/decision")
def decide(
    payload: Decision,
    job=Depends(get_job),
    repo=Depends(get_repo),
    who=Depends(user),
    db=Depends(dep),
):
    """Approve the exact tested artifact once, or reject it. GitHub writes require publish."""
    if (
        job.status != "awaiting_review"
        or payload.digest != job.digest
        or fingerprint(job) != job.digest
    ):
        raise HTTPException(409, "This patch is no longer awaiting approval.")
    reject = payload.action == "reject"
    if not reject:
        if repo.head != job.head or repo.status != "ready":
            raise HTTPException(409, "Index changed. Run verification again.")
        if (repo.is_demo and payload.action != "apply") or (
            not repo.is_demo and (payload.action != "publish" or not who.token)
        ):
            raise HTTPException(403, "Invalid destination or GitHub access missing.")
    if not db.execute(
        update(Job)
        .where(Job.id == job.id, Job.status == "awaiting_review")
        .values(status="rejected" if reject else "publishing")
    ).rowcount:
        raise HTTPException(409, "Decision already made")
    if not reject:
        if repo.is_demo:
            if not db.execute(
                update(Repo)
                .where(Repo.id == repo.id, Repo.head == job.head, Repo.status == "ready")
                .values(status="indexing")
            ).rowcount:
                raise HTTPException(409, "Snapshot changed.")
            files = {f.path: f.content for f in files_for(db, repo)}
            files.update({p: v["after"] for p, v in job.patch.items()})
            index(db, repo, files)
            job.status = "applied"
        else:
            db.commit()
            try:
                job.url = github.publish(repo, who, job)
                job.status = "published"
            except Exception as exc:
                event("publish_error", error=type(exc).__name__)
                job.status = "publish_failed"
                job.review = (
                    "Publication stopped. Check GitHub for branch devpilot/"
                    + job.id[:16]
                    + " and verify permissions and upstream revision before retrying."
                )
                db.commit()
                raise HTTPException(409, job.review) from None
    db.commit()
    return job_data(job, True)


class Inspection(Body):
    path: str = Field(min_length=1, max_length=360)
    question: str = Field(
        min_length=2, max_length=500, default="Check for incorrect behavior and edge cases."
    )


@app.post("/api/repos/{rid}/inspect")
def inspect_source(payload: Inspection, repo=Depends(get_repo), db=Depends(dep), who=Depends(user)):
    """Run static checks and, when enabled, grounded review for one Python module."""
    from .analysis import inspect_module

    ready(repo)
    limit("inspect" + who.id, 6)
    f = db.scalar(select(File).where(File.repo == repo.id, File.path == payload.path))
    if not f or not f.path.endswith(".py"):
        raise HTTPException(422, "Select an indexed Python file.")
    use_model = provider(who) != "offline"
    related = search(db, repo, payload.question + " " + f.path, 4) if use_model else []
    source_id, sha = f.id, f.sha
    db.expunge_all()
    db.close()
    rows = inspect_module(f.path, f.content, payload.question, related, use_model)
    if not db.execute(
        update(File).where(File.id == source_id, File.sha == sha).values(findings=rows)
    ).rowcount:
        raise HTTPException(409, "Source changed during analysis")
    db.commit()
    return {"findings": rows, "mode": provider(who)}
