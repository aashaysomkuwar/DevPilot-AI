import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import agents, github
from app.config import cfg
from app.db import File, Job, Repo, Session, User
from app.indexer import index
from app.main import app


def wait(c, url):
    for _ in range(300):
        job = c.get(url).json()
        if job["status"] not in ("running", "queued"):
            return job
        time.sleep(0.2)
    raise AssertionError("Job timed out")


def test_guardrails(client, repo):
    assert (
        client.post("/api/session", headers={"Origin": "https://unknown.example"}).status_code
        == 403
    )
    with TestClient(app) as other:
        assert other.post("/api/session").status_code == 403
        assert other.get(repo).status_code == 401
        other.headers.update({"X-DevPilot": "1"})
        assert other.post("/api/session").is_success
        assert other.get(repo).status_code == 404
        other.delete("/api/account")
    assert client.post("/api/repos", json={"name": "https://notgithub.org/a/b"}).status_code == 422
    assert client.post(repo + "/chat", json={"question": ""}).status_code == 422
    assert client.get(repo + "/file", params={"path": "../../outside"}).status_code == 404
    assert client.post("/api/logout").is_success
    assert client.get(repo).status_code == 401


def test_sources_and_history(client, repo):
    assert client.get("/api/health").is_success
    d = client.get(repo).json()
    assert len(d["files"]) == 14 and len(d["issues"]) == 3
    assert (
        client.post(repo + "/inspect", json={"path": "ledger/pricing.py"}).json()["findings"][0][
            "rule"
        ]
        == "mutable-list"
    )
    path = repo + "/search"
    results = client.get(path, params={"q": "average_order_value"}).json()
    assert results[0]["name"] == "average_order_value"
    for h in results:
        code = client.get(repo + "/file", params={"path": h["path"]}).json()["content"]
        assert h["body"] == "\n".join(code.split("\n")[h["start"] - 1 : h["end"]])
    question = "Explain average_order_value"
    stream = client.post(repo + "/chat", json={"question": question})
    events = [json.loads(x) for x in stream.text.splitlines()]
    assert len(events) > 4 and events[0]["sources"][0]["path"] == "ledger/analytics.py"
    history = client.get(repo).json()["history"]
    assert history[0]["id"] == events[-1]["done"]
    assert "average_order_value" in history[0]["answer"]


def test_patch_reject_apply_stale(client, repo, monkeypatch):
    def forbidden(*_):
        pytest.fail("Guest action attempted to write to GitHub")

    monkeypatch.setattr(github, "publish", forbidden)
    issues = client.get(repo).json()["issues"]
    for action in ("reject", "apply"):
        req = client.post(repo + "/jobs", json={"action": "fix", "issue": issues[0]["id"]})
        url = repo + "/jobs/" + req.json()["id"]
        j = wait(client, url)
        assert j["status"] == "awaiting_review", j
        assert len(j["events"]) == 8
        assert "ZeroDivisionError" in j["tests"][0]["output"]
        assert j["tests"][1]["passed"] and j["tests"][1]["count"] == 7
        assert (
            client.post(url + "/decision", json={"action": action, "digest": "0" * 64}).status_code
            == 409
        )
        assert (
            client.post(
                url + "/decision", json={"action": "publish", "digest": j["digest"]}
            ).status_code
            == 403
        )
        payload = {"action": action, "digest": j["digest"]}
        assert client.post(url + "/decision", json=payload).status_code == 200
        assert client.post(url + "/decision", json=payload).status_code == 409
        assert len(client.get(repo).json()["issues"]) == (3 if action == "reject" else 2)
    assert (
        client.post(repo + "/jobs", json={"action": "fix", "issue": issues[0]["id"]}).status_code
        == 404
    )


def test_oauth_pkce_single_use(client, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setattr(cfg, "github_client_id", "mock")
    monkeypatch.setattr(cfg, "github_client_secret", "mock")
    login = client.get("/api/auth/github", follow_redirects=False)
    query = parse_qs(urlparse(login.headers["location"]).query)
    assert query["code_challenge_method"] == ["S256"]
    state = query["state"][0]
    assert client.get("/api/auth/callback?state=invalid&code=foo").status_code == 400
    monkeypatch.setattr(github, "exchange", lambda *_: ("123", "tester", "encrypted"))
    callback = "/api/auth/callback?state=" + state + "&code=mock"
    assert client.get(callback, follow_redirects=False).is_redirect
    client.cookies.set("dp_state", state)
    assert client.get(callback).status_code == 400
    assert client.post("/api/session").json()["github"]


def test_incremental_index(client, repo):
    rid = repo.split("/")[-1]
    with Session() as db:
        r = db.get(Repo, rid)
        files = {f.path: f.content for f in db.query(File).filter_by(repo=rid)}
        assert index(db, r, files) == 0
        del files["schema.sql"]
        files["client.ts"] += "export function newFn() {}\n"
        assert index(db, r, files) == 1
        db.commit()
    updated = client.get(repo).json()
    assert len(updated["files"]) == 13
    assert "newFn" in [s["name"] for f in updated["files"] for s in f["symbols"]]


def test_bounded_failed_model_retries(client, repo, monkeypatch):
    mock_calls = []

    def answer(task, data):
        mock_calls.append(task)
        return {
            "cause": "empty input",
            "code": "def mean(x):\n    return 0\n",
            "test": "def test_devpilot(): pass\n",
        }

    monkeypatch.setattr(agents.ai, "structured", answer)
    monkeypatch.setattr(cfg, "model_provider", "ollama")
    monkeypatch.setattr(
        agents, "run_tests", lambda *a: dict(passed=False, count=0, code=1, output="No tests")
    )
    issue = client.get(repo).json()["issues"][0]
    jid = client.post(repo + "/jobs", json={"action": "fix", "issue": issue["id"]}).json()["id"]
    result = wait(client, repo + "/jobs/" + jid)
    assert result["status"] == "failed"
    assert len(result["tests"]) == 6 and sum("corrected" in s for s in mock_calls) == 3


def test_explicit_publication(client, repo, monkeypatch):
    rid = repo.split("/")[-1]
    requests = []

    def transport(req):
        requests.append((req.method, req.url.path))
        if req.url.path.endswith("/commits/main"):
            data = {"sha": "base", "commit": {"tree": {"sha": "tree"}}}
        elif req.url.path.endswith("/a/b"):
            data = {"permissions": {"push": True}}
        elif req.url.path.endswith("/pulls"):
            data = {"html_url": "https://github.com/a/b/pull/1"}
        else:
            data = {"sha": "abc"}
        return httpx.Response(200, json=data)

    old = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: old(transport=httpx.MockTransport(transport), **kw)
    )
    with Session() as db:
        r = db.get(Repo, rid)
        who = db.get(User, r.owner)
        who.token = github.cipher().encrypt(b"mock").decode()
        r.is_demo = False
        r.name = "a/b"
        r.head = "base"
        j = Job(
            repo=rid,
            head="base",
            issue={"title": "Example", "path": "file.py"},
            action="fix",
            status="awaiting_review",
        )
        db.add(j)
        db.flush()
        j.patch = {
            path: {"before": "", "after": "# test"}
            for path in ("file.py", "test_devpilot_" + j.id[:12] + ".py")
        }
        j.digest = agents.fingerprint(j)
        db.commit()
    url = repo + "/jobs/" + j.id + "/decision"
    assert client.post(url, json=dict(digest=j.digest, action="apply")).status_code == 403
    assert not requests
    payload = {"digest": j.digest, "action": "publish"}
    assert client.post(url, json=payload).json()["status"] == "published"
    assert client.post(url, json=payload).status_code == 409
    assert [p for m, p in requests if m == "POST"] == [
        "/repos/a/b/git/trees",
        "/repos/a/b/git/commits",
        "/repos/a/b/git/refs",
        "/repos/a/b/pulls",
    ]
