import contextlib
import http.server
import io
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import notbot  # noqa: E402


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send(self, code, body, content_type="text/plain; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/plain":
            self._send(200, "hello world".encode("utf-8"))
        elif self.path == "/latin":
            self._send(200, b"caf\xe9", "text/plain; charset=iso-8859-1")
        elif self.path == "/badcharset":
            self._send(200, "fallback".encode("utf-8"), "text/plain; charset=not-a-real-charset")
        elif self.path == "/redirect":
            self._send(302, b"", extra={"Location": "/plain"})
        elif self.path == "/redirect-file":
            self._send(302, b"", extra={"Location": "file:///etc/passwd"})
        elif self.path == "/redirect-ftp":
            self._send(302, b"", extra={"Location": "ftp://example.com/page"})
        elif self.path == "/missing":
            self._send(404, b"nope")
        elif self.path == "/large":
            self._send(200, b"x" * 2048)
        elif self.path == "/slow":
            time.sleep(1.0)
            self._send(200, b"late")
        else:
            self._send(500, b"unexpected")


class NotbotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = notbot.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_fetches_plain_body_and_summary(self):
        code, out, err = self.run_main([self.base + "/plain"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "hello world")
        self.assertIn("200", err)
        self.assertIn("charset=utf-8", err)

    def test_decodes_declared_charset(self):
        code, out, err = self.run_main([self.base + "/latin"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "caf\u00e9")
        self.assertIn("charset=iso-8859-1", err)

    def test_unknown_declared_charset_falls_back(self):
        code, out, err = self.run_main([self.base + "/badcharset"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "fallback")
        self.assertIn("ignored unknown declared charset", err)

    def test_follows_http_redirect(self):
        code, out, err = self.run_main([self.base + "/redirect"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "hello world")
        self.assertIn(self.base + "/plain", err)

    def test_blocks_redirect_to_file_scheme(self):
        code, out, err = self.run_main([self.base + "/redirect-file"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("not allowed", err)
        self.assertIn("file:///", err)

    def test_blocks_redirect_to_ftp_scheme(self):
        code, out, err = self.run_main([self.base + "/redirect-ftp"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("refusing redirect", err)
        self.assertIn("ftp", err)

    def test_http_error_returns_one(self):
        code, out, err = self.run_main([self.base + "/missing"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("HTTP 404", err)

    def test_timeout_returns_one(self):
        code, out, err = self.run_main([self.base + "/slow", "--timeout", "0.2"])
        self.assertEqual(code, 1)
        self.assertIn("failed to fetch", err)

    def test_max_bytes_rejects_large_body(self):
        code, out, err = self.run_main([self.base + "/large", "--max-bytes", "100"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("exceeds --max-bytes", err)

    def test_writes_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "page.html")
            code, out, err = self.run_main([self.base + "/plain", "-o", target])
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(Path(target).read_text(encoding="utf-8"), "hello world")

    def test_unwritable_output_returns_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = self.run_main([self.base + "/plain", "-o", tmp])
            self.assertEqual(code, 1)
            self.assertIn("cannot write", err)

    def test_rejects_invalid_urls(self):
        for url in ["ftp://example.com/", "example.com", "/relative", "http://exa mple.com/"]:
            with self.subTest(url=url):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    notbot.main([url])
                self.assertEqual(ctx.exception.code, 2)

    def test_rejects_invalid_timeout_and_max_bytes(self):
        for argv in (
            [self.base + "/plain", "--timeout", "0"],
            [self.base + "/plain", "--timeout", "nan"],
            [self.base + "/plain", "--timeout", "inf"],
            [self.base + "/plain", "--max-bytes", "0"],
        ):
            with self.subTest(argv=argv):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                    notbot.main(argv)
                self.assertEqual(ctx.exception.code, 2)

    def test_rejects_multiline_user_agent(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            notbot.main([self.base + "/plain", "--user-agent", "a\nb"])
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
