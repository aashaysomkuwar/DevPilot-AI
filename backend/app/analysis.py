"""Parse data without importing repository modules or honoring project config."""

import ast
import json
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import tree_sitter_cpp as cpp
import tree_sitter_go as go
import tree_sitter_java as java
import tree_sitter_javascript as js
import tree_sitter_python as py
import tree_sitter_typescript as ts
from tree_sitter import Language, Parser

from .sandbox import safe_path

LANGS = {
    "README": "Markdown",
    "LICENSE": "Text",
    "Dockerfile": "Dockerfile",
    "Makefile": "Makefile",
    "Procfile": "Text",
    "py": "Python",
    "js": "JavaScript",
    "jsx": "JavaScript",
    "ts": "TypeScript",
    "tsx": "TSX",
    "java": "Java",
    "go": "Go",
    "cpp": "C++",
    "cc": "C++",
    "hpp": "C++",
    "h": "C++",
    "c": "C++",
    "md": "Markdown",
    "sql": "SQL",
    "css": "CSS",
    "html": "HTML",
    "rs": "Rust",
    "rb": "Ruby",
    "json": "JSON",
    "toml": "TOML",
    "yaml": "YAML",
    "yml": "YAML",
    "txt": "Text",
    "sh": "Shell",
    "kt": "Kotlin",
    "swift": "Swift",
    "php": "PHP",
    "cs": "C#",
}
GRAMMARS = {
    "Python": py.language,
    "JavaScript": js.language,
    "TypeScript": ts.language_typescript,
    "TSX": ts.language_tsx,
    "Java": java.language,
    "Go": go.language,
    "C++": cpp.language,
}
KINDS = {
    "class_definition",
    "function_definition",
    "function_declaration",
    "method_definition",
    "class_declaration",
    "method_declaration",
    "interface_declaration",
    "arrow_function",
    "function_expression",
    "struct_specifier",
    "class_specifier",
    "type_spec",
}


def eligible(path):
    return (
        safe_path(path)
        and (path.split(".")[-1].lower() in LANGS or path.split("/")[-1] in LANGS)
        and not re.search(
            r"(?i)(?:\.min\.|package-lock|\.lock\.|credentials|id_rsa|secret|\.pem|_key\.|token\.json|password)",
            path,
        )
    )


@lru_cache
def grammar(lang):
    return Language(GRAMMARS[lang]())


def tree(code, lang):
    if lang not in GRAMMARS:
        return [], []
    root = Parser(grammar(lang)).parse(code.encode()).root_node
    symbols = []
    deps = []
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in KINDS:
            obj = node.child_by_field_name("name")
            if node.type in ("arrow_function", "function_expression") and node.parent:
                obj = (
                    node.parent.child_by_field_name("name")
                    or node.parent.child_by_field_name("key")
                    or obj
                )
            if not obj and lang == "C++":
                obj = node.child_by_field_name("declarator")
            if obj:
                name = obj.text.decode(errors="replace").split("(")[0][:140]
                symbols.append(
                    dict(
                        name=name,
                        start=node.start_point.row + 1,
                        end=node.end_point.row + 1,
                        kind="class"
                        if re.search("class|struct|interface|type_spec", node.type)
                        else "function",
                    )
                )
        if node.type in (
            "import_statement",
            "import_from_statement",
            "import_declaration",
            "preproc_include",
        ):
            deps.append(node.text[:180].decode(errors="replace"))
        stack.extend(reversed(node.named_children))
    return symbols, deps[:100]


def segments(code, symbols):
    lines = code.split("\n")
    starts = {s["start"]: s["name"] for s in symbols}
    boundaries = sorted({1, len(lines) + 1, *starts})
    for i, first in enumerate(boundaries[:-1]):
        last = boundaries[i + 1] - 1
        at = first
        while at <= last:
            end = min(at + 49, last)
            while end > at and sum(len(x) for x in lines[at - 1 : end]) > 3500:
                end -= 1
            body = "\n".join(lines[at - 1 : end])
            if body.strip():
                yield dict(start=at, end=end, name=starts.get(first, ""), body=body)
            at = end + 1


def finding(path, line, rule, title, severity, reason, solution, **meta):
    return dict(
        id=f"{path}:{line}:{rule}",
        path=path,
        line=line,
        rule=rule,
        title=title,
        severity=severity,
        reason=reason,
        solution=solution,
        **meta,
    )


def lint(code):
    exe = Path(sys.executable).with_name("ruff.exe" if sys.platform == "win32" else "ruff")
    proc = subprocess.run(
        [
            str(exe) if exe.exists() else shutil.which("ruff"),
            "check",
            "--isolated",
            "--no-cache",
            "--output-format",
            "json",
            "--select",
            "F401,F821,F811,F841,E722,B006,B904,B023",
            "--stdin-filename",
            "module.py",
            "-",
        ],
        input=code.encode(),
        capture_output=True,
        timeout=6,
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError("Ruff could not analyze file")
    return json.loads(proc.stdout)


def analyze(path, code):
    if not path.endswith(".py"):
        return []
    issues = []
    try:
        root = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return [
            finding(
                path,
                getattr(exc, "lineno", 1) or 1,
                "syntax",
                "Invalid Python syntax",
                "high",
                str(exc)[:200],
                "Correct the syntax and run the tests again.",
            )
        ]
    for node in ast.walk(root):
        if (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and isinstance(node.ops[0], (ast.Eq, ast.NotEq))
            and isinstance(node.left, ast.Name)
            and ast.dump(node.left) == ast.dump(node.comparators[0])
        ):
            issues.append(
                finding(
                    path,
                    node.lineno,
                    "self-compare",
                    "Variable compared to itself",
                    "medium",
                    f"{node.left.id} appears on both sides. For ordinary values the result is constant.",
                    "Compare against the intended second value. Use an explicit NaN check when appropriate.",
                )
            )
    for node in root.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        args = [a.arg for a in node.args.args]
        for stmt in node.body:
            if not isinstance(stmt, ast.Return):
                continue
            expr = stmt.value
            if (
                isinstance(expr, ast.BinOp)
                and isinstance(expr.op, ast.Div)
                and isinstance(expr.right, ast.Call)
                and isinstance(expr.right.func, ast.Name)
                and expr.right.func.id == "len"
                and len(expr.right.args) == 1
                and isinstance(expr.right.args[0], ast.Name)
            ):
                var = expr.right.args[0].id
                if any(
                    isinstance(s, ast.If)
                    and any(isinstance(t, ast.Name) and t.id == var for t in ast.walk(s.test))
                    for s in node.body[: node.body.index(stmt)]
                ):
                    continue
                repairable = (
                    len(args) == 1
                    and args[0] == var
                    and isinstance(expr.left, ast.Call)
                    and ast.unparse(expr.left) == f"sum({var})"
                )
                issues.append(
                    finding(
                        path,
                        stmt.lineno,
                        "empty-average",
                        "Division by zero on empty input",
                        "high",
                        f"{node.name} divides by len({var}), which is zero when the collection is empty.",
                        "Check the collection before dividing. Return zero if that matches the API contract.",
                        function=node.name,
                        variable=var,
                        auto=repairable,
                    )
                )
        if (
            len(node.args.defaults) == 1
            and isinstance(node.args.defaults[0], ast.List)
            and not node.args.defaults[0].elts
            and args
        ):
            var = args[-1]
            issues.append(
                finding(
                    path,
                    node.lineno,
                    "mutable-list",
                    "Mutable default leaks state",
                    "medium",
                    f"{var} is shared across calls to {node.name}. One call can change a later result.",
                    "Default to None and allocate a fresh list inside the function.",
                    function=node.name,
                    variable=var,
                    auto=len(args) == 2
                    and node.returns is None
                    and any(
                        isinstance(s, ast.Return)
                        and isinstance(s.value, ast.Name)
                        and s.value.id == var
                        for s in node.body
                    ),
                )
            )
    for d in lint(code)[:40]:
        r = d.get("code") or "syntax"
        if r == "B006" and any(
            i["rule"] == "mutable-list" and i["line"] == d["location"]["row"] for i in issues
        ):
            continue
        issues.append(
            finding(
                path,
                d["location"]["row"],
                r,
                "Unused import" if r == "F401" else d["message"],
                "high" if r == "F821" else "low" if r in ("F401", "F841") else "medium",
                d["message"],
                (d.get("fix") or {}).get("message")
                or {
                    "F821": "Define or import the name before using it.",
                    "E722": "Catch a specific exception type.",
                }.get(r, "Review the flagged expression and add a test for the intended behavior."),
            )
        )
    return issues


def inspect_module(path, code, question, related, model):
    """Merge deterministic findings and optional line-checked model suggestions."""
    from .ai import structured

    result = analyze(path, code)
    if not model:
        return result
    if len(code) > 45000:
        raise ValueError("Select a module under 45,000 characters for model review.")
    report = structured(
        'Analyze the requested Python behavior, boundary cases and possible runtime or logic bugs. Do not speculate without evidence. Return {"issues":[{"line":1,"severity":"high|medium|low","title":"short title","reason":"why","solution":"suggested change"}]}. Lines are 1-based in the target file. Return an empty list if no bug is evident.',
        dict(target=path, code=code, question=question, evidence=related, already_flagged=result),
    )
    entries = report.get("issues")
    if not isinstance(entries, list):
        raise ValueError("Invalid analysis response")
    for i in entries[:8]:
        if (
            not isinstance(i, dict)
            or type(i.get("line")) is not int
            or not 1 <= i["line"] <= len(code.splitlines())
        ):
            continue
        if i.get("severity") not in ("low", "medium", "high"):
            continue
        if not all(
            isinstance(i.get(k), str) and i[k].strip() and "\0" not in i[k]
            for k in ("title", "solution", "reason")
        ):
            continue
        if any(r["line"] == i["line"] for r in result):
            continue
        result.append(
            finding(
                path,
                i["line"],
                "model",
                i["title"][:120],
                i["severity"],
                i["reason"][:800],
                i["solution"][:500],
            )
        )
    return result
