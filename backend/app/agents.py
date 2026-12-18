"""A typed, bounded repair graph. No node has permission to publish a patch."""

import ast
import hashlib
import json
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select, update

from . import ai
from .analysis import analyze
from .config import cfg, event
from .db import File, Job, Repo, Session, User, now
from .rag import search
from .sandbox import run_tests


class State(TypedDict, total=False):
    attempt: int
    plan: str
    context: list
    cause: str
    code: str
    test: str
    results: list
    good: bool
    review: str
    feedback: str


def fingerprint(job):
    return hashlib.sha256(
        json.dumps([job.repo, job.id, job.head, job.patch], sort_keys=True).encode()
    ).hexdigest()


def local_patch(code, issue):
    if not issue.get("auto"):
        raise ValueError("This finding requires an enabled code model or manual review.")
    tree = ast.parse(code)
    fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == issue["function"]
    )
    name = issue["variable"]
    lines = code.splitlines(keepends=True)
    if issue["rule"] == "empty-average":
        pos = issue["line"] - 1
        indent = re.match(r"\s*", lines[pos])[0]
        lines.insert(pos, f"{indent}if not {name}:\n{indent}    return 0\n")
    elif issue["rule"] == "mutable-list":
        d = fn.args.defaults[0]
        if d.lineno != d.end_lineno:
            raise ValueError("Multiline default requires model review.")
        line = lines[d.lineno - 1].encode()
        lines[d.lineno - 1] = (line[: d.col_offset] + b"None" + line[d.end_col_offset :]).decode()
        pos = fn.body[1 if ast.get_docstring(fn) else 0].lineno - 1
        indent = re.match(r"\s*", lines[pos])[0]
        lines.insert(pos, f"{indent}if {name} is None:\n{indent}    {name} = []\n")
    else:
        raise ValueError("No local rule")
    return "".join(lines)


def local_test(issue):
    module = issue["path"][:-3].replace("/", ".").removesuffix(".__init__")
    name = issue["function"]
    if not all(x.isidentifier() for x in module.split(".")):
        raise ValueError("Unsupported Python module name")
    if issue["rule"] == "empty-average":
        body = f"self.assertEqual({name}([]), 0)\n        self.assertEqual({name}([2, 4]), 3)"
    else:
        body = f'{name}("first")\n        self.assertNotIn("first", {name}("second"))'
    return f"""import unittest
from {module} import {name}


class Regression(unittest.TestCase):
    def test_devpilot(self):
        {body}
"""


def check_python(code):
    if not isinstance(code, str) or not 1 < len(code) < 50000:
        raise ValueError("Invalid generated file size.")
    ast.parse(code)


def workflow(db, job, repo, files, model):
    issue = job.issue
    path = issue["path"]
    raw = files[path]
    testpath = "test_devpilot_" + job.id[:12] + ".py"
    if len(raw) > 45000:
        raise ValueError("Automatic repair supports files under 45,000 characters.")
    if testpath in files:
        raise ValueError("Regression filename collision.")

    def log(label, detail):
        job.events = [*job.events, dict(label=label, detail=detail, at=now())]
        db.commit()

    def understand(s):
        log("Repository understanding", f"{len(files)} files at {repo.head[:8]}")
        return {"attempt": 0, "feedback": ""}

    def plan(s):
        objective = f"Reproduce {issue['title']} in {path}, isolate the change and verify the existing suite."
        log("Planning", objective)
        return {"plan": objective}

    def retrieve(s):
        hits = search(db, repo, issue["title"] + " " + issue.get("function", "") + " " + path, 4)
        log("Code retrieval", f"{len(hits)} supporting snippets plus the flagged file")
        return {"context": hits}

    def detect(s):
        if issue["rule"] != "model" and issue["id"] not in {i["id"] for i in analyze(path, raw)}:
            raise ValueError("Finding is stale. Refresh the index.")
        cause = issue["reason"] + " " + issue["solution"]
        if model:
            cause = str(
                ai.structured(
                    'Check the finding against the source. Return {"cause": "root cause and a minimal correction"}.',
                    dict(source=raw, issue=issue, context=s["context"]),
                )["cause"]
            )[:1000]
        log("Bug detection", cause)
        return {"cause": cause}

    def generate(s):
        attempt = s["attempt"] + 1
        log(
            "Code generation",
            f"Attempt {attempt} of 3" if model else "Applying a local AST repair rule",
        )
        if model:
            code = ai.structured(
                'Return {"code":"complete corrected Python file"}. Make the smallest change. No new dependencies, I/O or test edits.',
                dict(
                    plan=s["plan"],
                    cause=s["cause"],
                    source=raw,
                    related=s["context"],
                    feedback=s["feedback"],
                ),
            )["code"]
        else:
            code = local_patch(raw, issue)
        check_python(code)
        if code == raw:
            raise ValueError("No code changes produced.")
        return {"code": code, "attempt": attempt}

    def tests(s):
        log("Test generation", "Building an isolated unittest regression case")
        if model:
            test = ai.structured(
                'Return {"test":"complete Python unittest module"} at repository root. Write one test_devpilot method that fails on original and passes on fixed code. Use only standard library and local imports. No mocks or skips.',
                dict(
                    path=path,
                    original=raw,
                    fixed=s["code"],
                    cause=s["cause"],
                    feedback=s["feedback"],
                ),
            )["test"]
        else:
            test = local_test(issue)
        check_python(test)
        if "test_devpilot" not in test:
            raise ValueError("Missing regression case")
        return {"test": test}

    def verify(s):
        log("Verification", "Running original and patched code in separate WASI sandboxes")
        baseline = run_tests({**files, testpath: s["test"]}, testpath[:-3])
        after = run_tests({**files, path: s["code"], testpath: s["test"]})
        pair = [
            dict(label="Before patch", attempt=s["attempt"], **baseline),
            dict(label="After patch", attempt=s["attempt"], **after),
        ]
        job.tests = [*job.tests, *pair]
        db.commit()
        reproduced = (
            baseline["code"] == 1
            and baseline["count"] > 0
            and re.search(r"^(ERROR|FAIL): test_devpilot ", baseline["output"], re.M)
        )
        good = bool(
            reproduced
            and after["passed"]
            and re.search(r"^test_devpilot .* \.\.\. ok$", after["output"], re.M)
        )
        return {"results": pair, "good": good, "feedback": json.dumps(pair)[:6500]}

    def review(s):
        remaining = analyze(path, s["code"])
        old = {(i["rule"], i["reason"]) for i in analyze(path, raw)}
        new = [i for i in remaining if (i["rule"], i["reason"]) not in old]
        clean = not new and not any(
            i["rule"] == issue["rule"] and i.get("function") == issue.get("function")
            for i in remaining
        )
        good = s["good"] and clean
        review = (
            "Regression reproduced. The updated suite passed with no new static findings."
            if good
            else "Review failed. Check the regression, suite and static findings."
        )
        if good and model:
            result = ai.structured(
                'Review this change for correctness, scope, and missing tests. Return {"accept":true or false,"review":"brief explanation"}.',
                dict(source=raw, code=s["code"], test=s["test"], issue=issue),
            )
            good = result["accept"] is True
            review = str(result["review"])[:1200]
        log("Code review", review)
        return {
            "good": good,
            "review": review,
            "feedback": review + "\n" + str(new)[:500] + s["feedback"],
        }

    g = StateGraph(State)
    for f in (understand, plan, retrieve, detect, generate, tests, verify, review):
        g.add_node(f.__name__, f)
    names = [
        START,
        "understand",
        "plan",
        "retrieve",
        "detect",
        "generate",
        "tests",
        "verify",
        "review",
    ]
    for a, b in zip(names, names[1:]):
        g.add_edge(a, b)
    g.add_conditional_edges(
        "review", lambda s: "generate" if model and not s["good"] and s["attempt"] < 3 else END
    )
    final = g.compile().invoke({"attempt": 0}, config={"recursion_limit": 23})
    job.review = final["review"]
    job.patch = {
        path: dict(before=raw, after=final["code"]),
        testpath: dict(before="", after=final["test"]),
    }
    job.digest = fingerprint(job)
    job.status = "awaiting_review" if final["good"] else "failed"


def perform(jid):
    with Session() as db:
        if not db.execute(
            update(Job).where(Job.id == jid, Job.status == "queued").values(status="running")
        ).rowcount:
            return
        db.commit()
        job = db.get(Job, jid)
        repo = db.get(Repo, job.repo)
        try:
            if repo.head != job.head:
                raise ValueError("Repository has changed.")
            files = {
                f.path: f.content for f in db.scalars(select(File).where(File.repo == repo.id))
            }
            if job.action == "test":
                job.events = [
                    dict(label="Verification", detail="Discovering Python tests in WASI", at=now())
                ]
                db.commit()
                result = run_tests(files)
                job.tests = [dict(label="Repository suite", attempt=1, **result)]
                job.status = "passed" if result["passed"] else "failed"
                job.review = (
                    f"{result['count']} tests discovered."
                    if result["count"]
                    else "No runnable unittest tests discovered. Check the output."
                )
            else:
                user = db.get(User, repo.owner)
                workflow(
                    db,
                    job,
                    repo,
                    files,
                    cfg.model_provider != "offline" and (user.github_id or not cfg.production),
                )
            db.commit()
        except Exception as exc:
            db.rollback()
            event("agent_error", job=jid, error=type(exc).__name__)
            if db.get(Job, jid):
                job.review = (
                    str(exc)[:300]
                    if type(exc) in (ValueError, RuntimeError)
                    else "Agent failed. Check provider, generated syntax and sandbox configuration."
                )
                job.status = "failed"
                db.commit()
