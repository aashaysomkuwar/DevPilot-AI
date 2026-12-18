"""Entry point run by trusted Python with -I. Only WASI sees repository files."""

import hashlib
import json
import sys
import threading
from pathlib import Path

import wasmtime as wasm


def execute(root, mode):
    data = (Path(__file__).resolve().parents[1] / "runtime" / "python.wasm").read_bytes()
    if (
        hashlib.sha256(data).hexdigest()
        != "e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763"
    ):
        raise ValueError("Runtime checksum mismatch")
    config = wasm.Config()
    config.consume_fuel = True
    config.epoch_interruption = True
    config.cranelift_opt_level = "none"
    config.parallel_compilation = False
    config.cache = True
    engine = wasm.Engine(config)
    module = wasm.Module(engine, data)
    output = bytearray()

    def capture(buf):
        output.extend(buf[: max(0, 16384 - len(output))])
        return len(buf)

    wasi = wasm.WasiConfig()
    wasi.preopen_dir(root, ".", False)
    wasi.stdout_custom = capture
    wasi.stderr_custom = capture
    args = [mode] if mode != "all" else ["discover", "-s", ".", "-p", "test*.py"]
    wasi.argv = ["python", "-B", "-m", "unittest", *args, "-v"]
    code = 0
    with wasm.Store(engine) as store, wasm.Linker(engine) as linker:
        store.set_limits(memory_size=128 << 20, instances=2, tables=4, memories=2)
        store.set_fuel(5_000_000_000)
        store.set_epoch_deadline(1)
        store.set_wasi(wasi)
        linker.define_wasi()
        timer = threading.Timer(8, engine.increment_epoch)
        timer.start()
        try:
            instance = linker.instantiate(store, module)
            instance.exports(store)["_start"](store)
        except wasm.ExitTrap as ex:
            code = ex.code
        except (wasm.Trap, wasm.WasmtimeError):
            code = 124
            output.extend(b"\nExecution trapped or exceeded its limits.")
        finally:
            timer.cancel()
    print(json.dumps(dict(code=code, output=output.decode("utf-8", "replace"))))


if __name__ == "__main__":
    execute(*sys.argv[1:])
