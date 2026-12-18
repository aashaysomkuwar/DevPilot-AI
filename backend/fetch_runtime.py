"""Fetch a fixed WASI interpreter. Hash checked both here and at launch."""

from pathlib import Path
import hashlib
import urllib.request

URL = "https://github.com/vmware-labs/webassembly-language-runtimes/releases/download/python%2F3.12.0%2B20231211-040d5a6/python-3.12.0.wasm"
DIGEST = "e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763"
runtime = Path(__file__).resolve().parent / "runtime" / "python.wasm"
if __name__ == "__main__":
    runtime.parent.mkdir(exist_ok=True)
    if not runtime.exists() or hashlib.sha256(runtime.read_bytes()).hexdigest() != DIGEST:
        with urllib.request.urlopen(URL, timeout=120) as response:
            data = response.read(28_000_000)
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise SystemExit("Runtime checksum mismatch")
        runtime.write_bytes(data)
    print("Verified WASI Python runtime.")
