import base64
import http.client
import os
import re
import sqlite3
import tempfile
import threading
import unittest
from http import HTTPStatus
from http.server import ThreadingHTTPServer

from submanager.core import add_nodes, connect, get_subscription_token, init_db
from submanager.web import AppConfig, make_handler, _truthy_env


class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test.sqlite3")
        self.config = AppConfig(
            db_path=self.db_path,
            admin_password="correct-password",
            secret_key="test-secret",
            public_base_url="https://key.example.test",
            secure_cookie=False,
        )
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(self.config)
        )
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.daemon = True
        self.thread.start()
        self.host, self.port = self.server.server_address

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmpdir.cleanup()

    def test_admin_requires_login_then_accepts_password(self):
        response = self.request("GET", "/admin")
        self.assertEqual(response.status, HTTPStatus.SEE_OTHER)
        self.assertEqual(response.getheader("Location"), "/login")

        response = self.request(
            "POST",
            "/login",
            body="password=correct-password",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(response.status, HTTPStatus.SEE_OTHER)
        cookie = response.getheader("Set-Cookie")
        self.assertIn("sm_session=", cookie)

        response = self.request("GET", "/admin", headers={"Cookie": cookie})
        self.assertEqual(response.status, 200)
        self.assertIn("https://key.example.test/sub/", response.body)
        self.assertIn("<title>小周订阅管理</title>", response.body)
        self.assertIn("<h1>小周订阅管理</h1>", response.body)

    def test_login_page_uses_brand_name_and_logo(self):
        response = self.request("GET", "/login")

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertIn("<title>小周订阅管理</title>", response.body)
        self.assertIn('src="/static/logo.png"', response.body)
        self.assertIn('alt="小周订阅管理"', response.body)
        self.assertIn("<h1>小周订阅管理</h1>", response.body)

    def test_static_logo_serves_png(self):
        response = self.request("GET", "/static/logo.png")

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertEqual(response.getheader("Content-Type"), "image/png")
        self.assertTrue(response.raw_body.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_static_logo_supports_head_request(self):
        response = self.request("HEAD", "/static/logo.png")

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertEqual(response.getheader("Content-Type"), "image/png")
        self.assertEqual(response.raw_body, b"")

    def test_dashboard_has_copy_subscription_button(self):
        login = self.request(
            "POST",
            "/login",
            body="password=correct-password",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        cookie = login.getheader("Set-Cookie")

        response = self.request("GET", "/admin", headers={"Cookie": cookie})

        self.assertEqual(response.status, HTTPStatus.OK)
        self.assertIn('id="sub-url"', response.body)
        self.assertIn('id="copy-sub-url"', response.body)
        self.assertIn('data-copy-text="https://key.example.test/sub/', response.body)
        self.assertIn("navigator.clipboard.writeText", response.body)

    def test_subscription_rejects_wrong_token_and_serves_enabled_nodes(self):
        conn = connect(self.db_path)
        init_db(conn)
        add_nodes(conn, "ss://one#A\nvless://two#B")
        token = get_subscription_token(conn)
        conn.close()

        response = self.request("GET", "/sub/wrong-token")
        self.assertEqual(response.status, 404)

        response = self.request("GET", f"/sub/{token}")
        self.assertEqual(response.status, 200)
        decoded = base64.b64decode(response.body).decode("utf-8")
        self.assertEqual(decoded, "ss://one#A\nvless://two#B")

    def test_add_nodes_form_requires_csrf_and_persists_nodes(self):
        login = self.request(
            "POST",
            "/login",
            body="password=correct-password",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        cookie = login.getheader("Set-Cookie")
        admin = self.request("GET", "/admin", headers={"Cookie": cookie})
        csrf = re.search(r'name="csrf" value="([^"]+)"', admin.body).group(1)

        rejected = self.request(
            "POST",
            "/nodes",
            body="nodes=ss%3A%2F%2Fone%23A",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cookie": cookie,
            },
        )
        self.assertEqual(rejected.status, 403)

        accepted = self.request(
            "POST",
            "/nodes",
            body=f"csrf={csrf}&nodes=ss%3A%2F%2Fone%23A",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cookie": cookie,
            },
        )
        self.assertEqual(accepted.status, HTTPStatus.SEE_OTHER)

        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        conn.close()
        self.assertEqual(count, 1)

    def test_truthy_env_parses_expected_boolean_values(self):
        os.environ["SUBMANAGER_TEST_BOOL"] = "false"
        try:
            self.assertFalse(_truthy_env("SUBMANAGER_TEST_BOOL", default=True))
            os.environ["SUBMANAGER_TEST_BOOL"] = "yes"
            self.assertTrue(_truthy_env("SUBMANAGER_TEST_BOOL", default=False))
        finally:
            os.environ.pop("SUBMANAGER_TEST_BOOL", None)

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        response.raw_body = response.read()
        response.body = response.raw_body.decode("utf-8", errors="replace")
        conn.close()
        return response


if __name__ == "__main__":
    unittest.main()
