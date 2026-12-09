"""Tests for the three fences in sandbox.py."""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from sahayak.sandbox import SandboxError, Workspace, http_get, run_sandboxed


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.ws = Workspace(self.root / "ticket")

    def test_reads_and_writes_inside(self):
        self.ws.write("notes/a.txt", "hello")
        self.assertEqual(self.ws.read("notes/a.txt"), "hello")

    def test_dotdot_cannot_escape(self):
        (self.root / "secret.txt").write_text("api key")
        for attempt in ("../secret.txt", "notes/../../secret.txt", "/etc/passwd", str(self.root / "secret.txt")):
            with self.assertRaises(SandboxError):
                self.ws.read(attempt)

    def test_symlink_cannot_escape(self):
        (self.root / "secret.txt").write_text("api key")
        os.symlink(self.root / "secret.txt", self.ws.root / "innocent.txt")
        with self.assertRaises(SandboxError):
            self.ws.read("innocent.txt")

    def test_a_sibling_directory_with_a_similar_name_is_outside(self):
        (self.root / "ticket-other").mkdir()
        with self.assertRaises(SandboxError):
            self.ws.resolve("../ticket-other/x")


class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Carrier(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/bounce"):
                    self.send_response(302)
                    self.send_header("Location", "http://example.com/")
                    self.end_headers()
                    return
                body = json.dumps({"events": [{"code": "OUT_FOR_DELIVERY"}]}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), Carrier)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_allowlisted_host_answers(self):
        self.assertIn(b"OUT_FOR_DELIVERY", http_get(f"{self.base}/track/TA-1008", allow_hosts={"127.0.0.1"}))

    def test_other_hosts_schemes_and_redirects_are_refused(self):
        for url, allow in ((f"{self.base}/track/x", {"carrier.example"}),
                           ("file:///etc/passwd", {""}),
                           ("http://169.254.169.254/latest/meta-data/", {"127.0.0.1"}),
                           (f"{self.base}/bounce", {"127.0.0.1"})):
            with self.assertRaises(SandboxError):
                http_get(url, allow_hosts=allow)


@unittest.skipIf(sys.platform == "win32", "resource limits need a POSIX system")
class ProcessTests(unittest.TestCase):
    cwd = tempfile.mkdtemp()

    def test_runs_and_captures_output(self):
        done = run_sandboxed([sys.executable, "-c", "print(6 * 7)"], cwd=self.cwd)
        self.assertEqual(done.stdout.strip(), "42")

    def test_secrets_are_not_inherited(self):
        os.environ["SAHAYAK_API_KEY"] = "canary-value"
        done = run_sandboxed([sys.executable, "-c", "import os; print(os.environ.get('SAHAYAK_API_KEY'))"], cwd=self.cwd)
        self.assertEqual(done.stdout.strip(), "None")

    def test_time_limit(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_sandboxed([sys.executable, "-c", "while True: pass"], cwd=self.cwd, timeout=1)

    def test_memory_limit(self):
        done = run_sandboxed([sys.executable, "-c", "x = bytearray(2_000_000_000)"], cwd=self.cwd, memory_mb=256)
        self.assertNotEqual(done.returncode, 0)

    def test_no_shell_means_no_shell_syntax(self):
        done = run_sandboxed([sys.executable, "-c", "import sys; print(sys.argv[1])", "x; echo INJECTED"], cwd=self.cwd)
        self.assertEqual(done.stdout.strip(), "x; echo INJECTED")   # printed as data, never executed


if __name__ == "__main__":
    unittest.main()
