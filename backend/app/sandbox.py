import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .config import BASE


def safe_path(path):
    return (
        len(path) <= 360
        and re.fullmatch(r"[a-zA-Z0-9_@+ #.,()/-]+", path)
        and all(
            part
            and not part.startswith(".")
            and part == part.strip()
            and not part.endswith(".")
            and part.lower()
            not in {
                "node_modules",
                "vendor",
                "dist",
                "venv",
                "build",
                "__pycache__",
                "coverage",
                "secrets",
            }
            and not re.fullmatch(r"(?i)(con|nul|aux|prn|com\d|lpt\d)(\..*)?", part)
            for part in path.split("/")
        )
    )


def run_tests(files, regression=False):
    if not (BASE / "runtime/python.wasm").exists():
        raise RuntimeError("Run python fetch_runtime.py before starting verification.")
    with tempfile.TemporaryDirectory() as tmp:
        for path, code in files.items():
            if not path.endswith(".py"):
                continue
            if not safe_path(path):
                raise ValueError("Unsafe path")
            target = Path(tmp) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(code.encode("utf-8"))
        try:
            result = subprocess.run(
                [sys.executable, "-I", str(BASE / "app/runner.py"), tmp, regression or "all"],
                cwd=BASE,
                timeout=30,
                capture_output=True,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k
                    in (
                        "HOME",
                        "SYSTEMROOT",
                        "LOCALAPPDATA",
                        "USERPROFILE",
                        "TEMP",
                        "TMP",
                        "XDG_CACHE_HOME",
                        "PATH",
                    )
                },
            )
        except subprocess.TimeoutExpired:
            return dict(passed=False, count=0, code=124, output="Sandbox wall time exceeded")
        if result.returncode:
            raise RuntimeError(
                "WASI interpreter could not start. Check the runtime and available memory."
            )
        row = json.loads(result.stdout)
        match = re.search(r"^Ran (\d+) tests? in ", row["output"], re.M)
        count = int(match[1]) if match else 0
        passed = (
            row["code"] == 0
            and count > 0
            and re.search(r"^OK(?: \(.+\))?\s*$", row["output"], re.M) is not None
        )
        return {**row, "passed": passed, "count": count}
