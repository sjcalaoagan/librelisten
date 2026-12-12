from collections import deque
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from packaging.version import Version
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer

from librelisten.library import Library
from librelisten.updates import MAX_RESPONSE, RELEASE_PAGES, ReleaseUpdates, release_from_response


def release_data(tag, **properties):
    return json.dumps({"tag_name": tag, "draft": False, "prerelease": False} | properties).encode()


@contextmanager
def release_fixture():
    requests = []
    replies = deque()

    class ReleaseHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            requests.append((self.path, self.headers.get("Authorization")))
            status, body, headers = replies.popleft() if replies else (500, b"", {})
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for key, value in headers.items():
                self.send_header(key, value)
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), ReleaseHandler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.025}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/releases/latest", requests, replies
        finally:
            server.shutdown()
            thread.join()


class ReleaseUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        library = Library(Path(home.name) / "test.sqlite3")
        self.addCleanup(library.connection.close)
        self.library = library
        with patch.dict("os.environ", {"LIBRELISTEN_GITHUB_TOKEN": ""}):
            self.updates = ReleaseUpdates(library, {})
        self.updates.installed = Version("1.2.3")
        self.addCleanup(self.updates.close)

    def wait_for_check(self, start=None):
        done = QEventLoop()

        def finished():
            if not self.updates.state["checking"]:
                done.quit()

        self.updates.changed.connect(finished)
        timer = QTimer(singleShot=True, interval=3000)
        timer.timeout.connect(done.quit)
        timer.start()
        (start or self.updates.checkNow)()
        done.exec()
        self.updates.changed.disconnect(finished)
        self.assertFalse(self.updates.state["checking"], "GitHub fixture did not finish")

    def test_stable_version_precedence(self):
        self.assertEqual(release_from_response(release_data("v1.10.0"), Version("1.9.0")), "v1.10.0")
        self.assertEqual(release_from_response(release_data("1.2.3"), Version("1.2.3rc1")), "1.2.3")
        self.assertEqual(release_from_response(release_data("v1.2.3"), Version("1.2.3")), "")
        self.assertEqual(release_from_response(release_data("v1.1.0"), Version("1.2.3")), "")
        self.assertEqual(release_from_response(release_data("v2.0.0", draft=True), Version("1.2.3")), "")
        self.assertEqual(release_from_response(release_data("v2.0.0-rc.1", prerelease=True), Version("1.2.3")), "")
        with self.assertRaises(ValueError):
            release_from_response(release_data("v2.0.0/../../elsewhere"), Version("1.2.3"))

    def test_check_persists_result_and_deduplicates_notices(self):
        with release_fixture() as (url, requests, replies), patch("librelisten.updates.RELEASE_API", url):
            replies.extend([
                (200, release_data("v1.2.4", html_url="https://unrelated.example/"), {}),
                (200, release_data("1.2.4"), {}),
                (200, release_data("v2.0.0"), {}),
            ])
            self.updates.startup.setInterval(1)
            self.wait_for_check(self.updates.start)
            self.assertTrue(self.updates.state["showNotice"])
            self.assertEqual(self.updates.state["releaseUrl"], RELEASE_PAGES + "/tag/v1.2.4")
            self.updates.dismissNotice()
            saved = self.library.get_settings()["appUpdates"]
            restored = ReleaseUpdates(self.library, saved)
            try:
                restored.installed = Version("1.2.3")
                self.assertEqual(restored.state["available"], "1.2.4")
                self.assertFalse(restored.state["showNotice"])
                restored.installed = Version("1.2.4")
                self.assertFalse(restored.state["available"])
            finally:
                restored.close()
            self.updates.check_automatically()
            self.assertFalse(self.updates.state["checking"])
            self.assertEqual(len(requests), 1)
            self.wait_for_check()
            self.assertFalse(self.updates.state["showNotice"])
            self.wait_for_check()
            self.assertTrue(self.updates.state["showNotice"])
            self.updates.setAutomatic(False)
            self.assertFalse(self.library.get_settings()["appUpdates"]["automatic"])

    def test_responses_do_not_redirect_or_save_credentials(self):
        with release_fixture() as (url, requests, replies), patch("librelisten.updates.RELEASE_API", url):
            replies.extend([
                (404, b"", {}),
                (302, b"", {"Location": "/elsewhere"}),
                (403, b"", {"X-RateLimit-Remaining": "0"}),
                (200, b"x" * (MAX_RESPONSE + 1), {}),
                (200, b"malformed", {}),
                (200, release_data("v1.2.3"), {}),
            ])
            self.wait_for_check()
            self.assertEqual(self.updates.state["result"], "unavailable")
            self.assertTrue(self.updates.setSessionToken("fixture-token"))
            self.wait_for_check()
            self.assertEqual(self.updates.state["result"], "failed")
            self.assertEqual(requests, [("/releases/latest", None), ("/releases/latest", "Bearer fixture-token")])
            self.assertFalse(self.updates.setSessionToken("invalid\nheader"))
            self.wait_for_check()
            self.assertEqual(self.updates.state["result"], "limited")
            self.wait_for_check()
            self.assertIn(self.updates.state["result"], {"failed", "invalid"})
            self.wait_for_check()
            self.assertEqual(self.updates.state["result"], "invalid")
            self.wait_for_check()
            self.assertEqual(self.updates.state["result"], "current")
            self.assertNotIn("fixture-token", "".join(self.library.connection.iterdump()))
