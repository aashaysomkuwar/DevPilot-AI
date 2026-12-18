"""Read immutable trees. Only publish() writes, after atomic approval in the API."""

import base64
import hashlib
import re
import secrets
from urllib.parse import quote, urlencode

import httpx
from cryptography.fernet import Fernet

from .analysis import eligible
from .config import cfg


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def cipher():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(cfg.secret_key.encode()).digest()))


def headers(user):
    hdr = {"Accept": "application/vnd.github+json", "User-Agent": "DevPilot-Workspace"}
    if user.token:
        hdr["Authorization"] = "Bearer " + cipher().decrypt(user.token.encode()).decode()
    return hdr


def authorize():
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    params = dict(
        client_id=cfg.github_client_id,
        scope=cfg.github_scope,
        redirect_uri=cfg.public_url + "/api/auth/callback",
        state=state,
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    return state, verifier, "https://github.com/login/oauth/authorize?" + urlencode(params)


def exchange(code, verifier):
    data = {
        "client_id": cfg.github_client_id,
        "client_secret": cfg.github_client_secret,
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": cfg.public_url + "/api/auth/callback",
    }
    response = httpx.post(
        "https://github.com/login/oauth/access_token",
        data=data,
        headers={"Accept": "application/json"},
        timeout=20,
    )
    token = response.raise_for_status().json().get("access_token")
    if not token:
        raise ValueError("GitHub authorization failed")
    profile = (
        httpx.get(
            "https://api.github.com/user", headers={"Authorization": "Bearer " + token}, timeout=20
        )
        .raise_for_status()
        .json()
    )
    return str(profile["id"]), profile["login"], cipher().encrypt(token.encode()).decode()


def valid_name(name):
    return bool(
        re.fullmatch(r"[A-Za-z0-9][\w-]{0,38}/[A-Za-z0-9_.-]{1,100}", name, re.ASCII)
    ) and name.split("/")[1] not in (".", "..")


def client(user, name):
    if not valid_name(name):
        raise ValueError("Expected owner/repository")
    return httpx.Client(
        base_url=f"https://api.github.com/repos/{name}/",
        headers=headers(user),
        timeout=25,
        follow_redirects=False,
    )


def snapshot(user, name, known):
    with client(user, name) as api:
        meta = api.get("https://api.github.com/repos/" + name).raise_for_status().json()
        branch = meta["default_branch"]
        commit = api.get("commits/" + quote(branch, safe="")).raise_for_status().json()
        head = commit["sha"]
        tree = (
            api.get("git/trees/" + commit["commit"]["tree"]["sha"], params={"recursive": "1"})
            .raise_for_status()
            .json()
        )
        if tree["truncated"]:
            raise ValueError("GitHub truncated this tree. Select a smaller repository.")
        entries = [i for i in tree["tree"] if i["type"] == "blob"]
        selected = [
            i
            for i in entries
            if i["mode"] in ("100644", "100755")
            and eligible(i["path"])
            and i.get("size", 0) <= 150_000
        ]
        if len(selected) > 800 or sum(i.get("size", 0) for i in selected) > 12_000_000:
            raise ValueError("Index limit exceeded (800 files or 12 MB).")
        result = {}
        for item in selected:
            path = item["path"]
            sha = item["sha"]
            if known.get(path) == sha:
                result[path] = (sha, None)
                continue
            blob = api.get("git/blobs/" + sha).raise_for_status().json()
            if blob["encoding"] != "base64":
                continue
            try:
                code = base64.b64decode(blob["content"]).decode("utf-8")
            except UnicodeError:
                continue
            if "\0" in code or max(map(len, code.split("\n"))) > 5000:
                continue
            result[path] = (sha, code)
        return branch, head, meta["private"], result, len(entries) - len(result)


def publish(repo, user, job):
    with client(user, repo.name) as api:
        branch = api.get("commits/" + quote(repo.branch, safe="")).raise_for_status().json()
        if branch["sha"] != job.head:
            raise ValueError("Upstream changed. Refresh and run verification again.")
        if (
            not api.get("https://api.github.com/repos/" + repo.name)
            .raise_for_status()
            .json()
            .get("permissions", {})
            .get("push")
        ):
            raise ValueError("GitHub write access required")

        def post(url, **data):
            return api.post(url, json=data).raise_for_status().json()

        paths = list(job.patch)
        if (
            len(paths) != 2
            or set(paths) != {job.issue["path"], "test_devpilot_" + job.id[:12] + ".py"}
            or not all(eligible(p) and p.endswith(".py") for p in paths)
        ):
            raise ValueError("Patch outside approved paths")
        entries = [
            dict(path=p, mode="100644", type="blob", content=job.patch[p]["after"]) for p in paths
        ]
        tree = post("git/trees", base_tree=branch["commit"]["tree"]["sha"], tree=entries)
        title = "Fix " + job.issue["title"][:100]
        commit = post("git/commits", message=title, tree=tree["sha"], parents=[job.head])
        ref = "devpilot/" + job.id[:16]
        post("git/refs", ref="refs/heads/" + ref, sha=commit["sha"])
        pr = post(
            "pulls",
            title=title,
            head=ref,
            base=repo.branch,
            body=f"Reviewed in DevPilot against {job.head}. Includes a regression test. Run project CI before merging.",
        )
        return pr["html_url"]
