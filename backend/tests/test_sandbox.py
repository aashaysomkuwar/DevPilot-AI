from app.sandbox import run_tests


def test_no_outside_capabilities(monkeypatch):
    monkeypatch.setenv("DP_CANARY", "canary")
    result = run_tests(
        {
            "test_isolation.py": """import os, unittest
class Checks(unittest.TestCase):
    def test_boundary(self):
        self.assertIsNone(os.getenv("DP_CANARY"))
        for path, mode in [("/etc/passwd","r"),("../secret","r"),("test_isolation.py","w"),("created","w")]:
            with self.assertRaises(OSError):
                open(path,mode)
        try:
            import socket
            s=socket.socket()
        except (ImportError,AttributeError,OSError):
            return
        self.fail("unexpected network capability")
"""
        }
    )
    assert result["passed"], result["output"]


def test_fuel_exhaustion():
    result = run_tests({"test_loop.py": "while True: pass"})
    assert not result["passed"] and result["code"] == 124


def test_zero_tests_cannot_pass():
    assert not run_tests({"x.py": "x=1"})["passed"]
