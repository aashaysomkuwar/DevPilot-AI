import httpx
import pytest

from app import ai, github
from app.analysis import analyze, eligible, inspect_module, segments, tree
from app.config import cfg
from app.db import User
from app.rag import hash_vector


@pytest.mark.parametrize(
    "path",
    [
        "../../x.py",
        "x/../script.py",
        "/root/config.py",
        "C:\\evil.py",
        ".env",
        ".git/config",
        "lib/.env.py",
        "a//b.py",
        "secrets.json",
        "node_modules/lib.js",
        "con.py",
        "a.exe",
        "links/x.pem",
    ],
)
def test_ignored(path):
    assert not eligible(path)


@pytest.mark.parametrize(
    "lang,code,name",
    [
        ("Python", "class Cart:\n    def total(self): return 1", "total"),
        ("TypeScript", "export function sum(v: number){return v}", "sum"),
        ("Go", "package app\nfunc sum() int {return 1}", "sum"),
        ("Java", "class Cart { int sum(){return 1;} }", "sum"),
        ("JavaScript", "const double = x => x * 2", "double"),
        ("C++", "int sum(){return 0;}", "sum"),
    ],
)
def test_grammar(lang, code, name):
    symbols, _ = tree(code, lang)
    assert name in {i["name"] for i in symbols}
    for s in segments(code, symbols):
        assert s["body"] == "\n".join(code.split("\n")[s["start"] - 1 : s["end"]])


def test_ruff_and_ast():
    assert analyze("x.py", "def f(x):\n return value_not_defined")[0]["rule"] == "F821"
    assert analyze("x.py", "if = 2")[0]["rule"] == "syntax"
    assert any(i["rule"] == "self-compare" for i in analyze("x.py", "def f(a):return a==a"))
    assert not analyze("x.py", "def mean(xs):\n if not xs:return 0\n return sum(xs)/len(xs)")
    assert len(hash_vector("sum")) == 384


@pytest.mark.parametrize(
    "name", ["../repo", "abc/../xyz", "github.com/hi/you", "owner/x?y", "user/..", "a/b#x"]
)
def test_invalid_github_name(name):
    assert not github.valid_name(name)


def test_private_incremental_tree(monkeypatch):
    calls = []

    def handle(req):
        calls.append(req.url.path)
        assert req.headers["authorization"] == "Bearer mock"
        data = {
            "/repos/a/b": {"private": True, "default_branch": "main"},
            "/repos/a/b/commits/main": {"sha": "rev", "commit": {"tree": {"sha": "z"}}},
            "/repos/a/b/git/trees/z": {
                "truncated": False,
                "tree": [
                    {"path": p, "type": "blob", "mode": mode, "sha": sha}
                    for p, mode, sha in [
                        ("a.py", "100644", "x"),
                        ("b.py", "100644", "y"),
                        ("c.py", "120000", "s"),
                        ("../d.py", "100644", "w"),
                    ]
                ],
            },
            "/repos/a/b/git/blobs/y": {"encoding": "base64", "content": "eD0x"},
        }
        return httpx.Response(200, json=data[req.url.path])

    raw = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: raw(transport=httpx.MockTransport(handle), **kw)
    )
    result = github.snapshot(
        User(name="me", token=github.cipher().encrypt(b"mock").decode()), "a/b", {"a.py": "x"}
    )
    assert result == ("main", "rev", True, {"a.py": ("x", None), "b.py": ("y", "x=1")}, 2)
    assert len(calls) == 4


@pytest.mark.parametrize(
    "provider,host",
    [
        ("gemini", "generativelanguage.googleapis.com"),
        ("openai", "api.openai.com"),
        ("ollama", "localhost"),
    ],
)
def test_stream_protocol(monkeypatch, provider, host):
    from contextlib import contextmanager

    monkeypatch.setattr(cfg, "model_provider", provider)
    monkeypatch.setattr(cfg, "openai_api_key", "mock")
    monkeypatch.setattr(cfg, "gemini_api_key", "mock")

    @contextmanager
    def transport(method, url, **kw):
        request = httpx.Request(method, url)
        assert request.url.host == host and kw["json"]["stream"]
        assert "untrusted" in kw["json"]["messages"][0]["content"]
        yield httpx.Response(
            200,
            request=request,
            text='data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: [DONE]\n',
        )

    monkeypatch.setattr(httpx, "stream", transport)
    assert list(ai.generate("help", {})) == ["Hi"]


def test_model_line_validation(monkeypatch):
    valid = dict(line=1, severity="high", reason="a", title="b", solution="c")
    monkeypatch.setattr(ai, "structured", lambda *a: {"issues": [valid, {**valid, "line": 500}]})
    result = inspect_module("f.py", "x=1", "check", [], True)
    assert len(result) == 1 and result[0]["rule"] == "model"


def test_citation_only_response(monkeypatch):
    monkeypatch.setattr(ai, "generate", lambda *args: iter(["[1]", ", [2]"]))
    result = "".join(
        ai.answer("explain", [dict(body="x = 3", path="file.py", name="")], [], [], "ollama")
    )
    assert "indexed evidence" in result and "x = 3" in result
