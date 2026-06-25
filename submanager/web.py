import html
import hmac
import os
import time
from dataclasses import dataclass
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .core import (
    add_nodes,
    bump_session_version,
    connect,
    delete_node,
    get_session_version,
    get_subscription_token,
    init_db,
    list_nodes,
    render_subscription,
    reset_subscription_token,
    update_node,
)


SESSION_SECONDS = 60 * 60 * 24 * 7
MAX_FORM_BYTES = 1024 * 1024
APP_NAME = "小周订阅管理"
APP_DIR = Path(__file__).resolve().parent
LOGO_PATH = APP_DIR / "static" / "logo.png"


@dataclass(frozen=True)
class AppConfig:
    db_path: str
    admin_password: str
    secret_key: str
    public_base_url: str
    cookie_name: str = "sm_session"
    secure_cookie: bool = True


def create_server(host: str, port: int) -> ThreadingHTTPServer:
    config = AppConfig(
        db_path=os.environ.get("SUBMANAGER_DB", "/var/lib/submanager/app.sqlite3"),
        admin_password=_required_env("SUBMANAGER_ADMIN_PASSWORD"),
        secret_key=_required_env("SUBMANAGER_SECRET_KEY"),
        public_base_url=os.environ.get(
            "SUBMANAGER_PUBLIC_BASE_URL", f"http://{host}:{port}"
        ).rstrip("/"),
        secure_cookie=_truthy_env("SUBMANAGER_SECURE_COOKIE", default=True),
    )
    db_dir = os.path.dirname(config.db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = connect(config.db_path)
    try:
        init_db(conn)
    finally:
        conn.close()
    return ThreadingHTTPServer((host, port), make_handler(config))


def make_handler(config: AppConfig):
    class SubscriptionManagerHandler(BaseHTTPRequestHandler):
        server_version = "SubscriptionManager/1.0"

        def do_GET(self) -> None:
            self._head_only = False
            self._handle_request()

        def do_HEAD(self) -> None:
            self._head_only = True
            self._handle_request()

        def _handle_request(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/healthz":
                self._text(HTTPStatus.OK, "ok\n")
                return

            if path == "/static/logo.png":
                self._static_logo()
                return

            if path == "/login":
                self._html(HTTPStatus.OK, _render_login())
                return

            if path.startswith("/sub/"):
                self._subscription(path.removeprefix("/sub/"))
                return

            if path in {"/", "/admin"}:
                if not self._session_value():
                    self._redirect("/login")
                    return
                self._dashboard()
                return

            self._text(HTTPStatus.NOT_FOUND, "Not found\n")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/login":
                self._login()
                return

            if not self._session_value():
                self._redirect("/login")
                return

            form = self._read_form()
            if not self._csrf_ok(form.get("csrf", [""])[0]):
                self._text(HTTPStatus.FORBIDDEN, "Forbidden\n")
                return

            if path == "/logout":
                conn = self._db()
                try:
                    bump_session_version(conn)
                finally:
                    conn.close()
                self._redirect(
                    "/login",
                    extra_headers=[
                        (
                            "Set-Cookie",
                            (
                                f"{config.cookie_name}=; Path=/; Max-Age=0; "
                                "HttpOnly; SameSite=Lax"
                            ),
                        )
                    ],
                )
                return

            if path == "/nodes":
                self._add_nodes(form.get("nodes", [""])[0])
                return

            if path == "/token/reset":
                self._reset_token()
                return

            node_update = _match_node_route(path, "/nodes/", "/update")
            if node_update is not None:
                self._update_node(node_update, form)
                return

            node_delete = _match_node_route(path, "/nodes/", "/delete")
            if node_delete is not None:
                self._delete_node(node_delete)
                return

            self._text(HTTPStatus.NOT_FOUND, "Not found\n")

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _db(self):
            conn = connect(config.db_path)
            init_db(conn)
            return conn

        def _login(self) -> None:
            form = self._read_form()
            password = form.get("password", [""])[0]
            if not hmac.compare_digest(password, config.admin_password):
                self._html(HTTPStatus.UNAUTHORIZED, _render_login("密码不正确"))
                return

            conn = self._db()
            try:
                session_version = bump_session_version(conn)
            finally:
                conn.close()

            cookie_value = _make_session(config.secret_key, session_version)
            self._redirect(
                "/admin",
                extra_headers=[
                    (
                        "Set-Cookie",
                        (
                            f"{config.cookie_name}={cookie_value}; Path=/; "
                            f"Max-Age={SESSION_SECONDS}; HttpOnly; SameSite=Lax"
                            f"{'; Secure' if config.secure_cookie else ''}"
                        ),
                    )
                ],
            )

        def _session_value(self) -> str | None:
            header = self.headers.get("Cookie", "")
            if not header:
                return None
            cookies = SimpleCookie()
            cookies.load(header)
            morsel = cookies.get(config.cookie_name)
            if morsel is None:
                return None
            value = morsel.value
            conn = self._db()
            try:
                session_version = get_session_version(conn)
            finally:
                conn.close()
            return (
                value
                if _valid_session(value, config.secret_key, session_version)
                else None
            )

        def _csrf_ok(self, token: str) -> bool:
            session = self._session_value()
            if session is None:
                return False
            expected = _csrf_token(session, config.secret_key)
            return hmac.compare_digest(token, expected)

        def _dashboard(self) -> None:
            session = self._session_value()
            if session is None:
                self._redirect("/login")
                return

            conn = self._db()
            try:
                token = get_subscription_token(conn)
                nodes = list_nodes(conn)
            finally:
                conn.close()

            subscription_url = f"{config.public_base_url}/sub/{token}"
            csrf = _csrf_token(session, config.secret_key)
            self._html(HTTPStatus.OK, _render_dashboard(subscription_url, csrf, nodes))

        def _subscription(self, supplied_token: str) -> None:
            conn = self._db()
            try:
                expected_token = get_subscription_token(conn)
                if not hmac.compare_digest(supplied_token, expected_token):
                    self._text(HTTPStatus.NOT_FOUND, "Not found\n")
                    return
                payload = render_subscription(
                    row["uri"] for row in list_nodes(conn, enabled_only=True)
                )
            finally:
                conn.close()

            self._send(
                HTTPStatus.OK,
                payload.encode("utf-8"),
                [
                    ("Content-Type", "text/plain; charset=utf-8"),
                    ("Cache-Control", "no-store"),
                ],
            )

        def _add_nodes(self, raw_nodes: str) -> None:
            conn = self._db()
            try:
                add_nodes(conn, raw_nodes)
            finally:
                conn.close()
            self._redirect("/")

        def _update_node(self, node_id: int, form: dict[str, list[str]]) -> None:
            conn = self._db()
            try:
                update_node(
                    conn,
                    node_id,
                    form.get("name", [""])[0],
                    form.get("uri", [""])[0],
                    form.get("enabled", ["0"])[0] == "1",
                )
            finally:
                conn.close()
            self._redirect("/")

        def _delete_node(self, node_id: int) -> None:
            conn = self._db()
            try:
                delete_node(conn, node_id)
            finally:
                conn.close()
            self._redirect("/")

        def _reset_token(self) -> None:
            conn = self._db()
            try:
                reset_subscription_token(conn)
            finally:
                conn.close()
            self._redirect("/")

        def _read_form(self) -> dict[str, list[str]]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > MAX_FORM_BYTES:
                return {}
            body = self.rfile.read(length).decode("utf-8", errors="replace")
            return parse_qs(body, keep_blank_values=True)

        def _redirect(
            self,
            location: str,
            extra_headers: list[tuple[str, str]] | None = None,
        ) -> None:
            body = b""
            self.send_response(HTTPStatus.SEE_OTHER)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self._security_headers()
            for key, value in extra_headers or []:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _html(self, status: HTTPStatus, body: str) -> None:
            self._send(
                status,
                body.encode("utf-8"),
                [("Content-Type", "text/html; charset=utf-8")],
            )

        def _text(self, status: HTTPStatus, body: str) -> None:
            self._send(
                status,
                body.encode("utf-8"),
                [("Content-Type", "text/plain; charset=utf-8")],
            )

        def _static_logo(self) -> None:
            try:
                body = LOGO_PATH.read_bytes()
            except FileNotFoundError:
                self._text(HTTPStatus.NOT_FOUND, "Not found\n")
                return

            self._send(
                HTTPStatus.OK,
                body,
                [
                    ("Content-Type", "image/png"),
                    ("Cache-Control", "public, max-age=86400"),
                ],
            )

        def _send(
            self,
            status: HTTPStatus,
            body: bytes,
            headers: list[tuple[str, str]],
        ) -> None:
            self.send_response(status)
            for key, value in headers:
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self._security_headers()
            self.end_headers()
            if not getattr(self, "_head_only", False):
                self.wfile.write(body)

        def _security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")

    return SubscriptionManagerHandler


def _render_login(error: str = "") -> str:
    error_html = f'<p class="error">{html.escape(error)}</p>' if error else ""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{APP_NAME}</title>
  <style>
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f4f6f8;
      color: #17202a;
    }}
    main {{
      width: min(420px, calc(100vw - 32px));
      background: #fff;
      border: 1px solid #d7dde5;
      border-radius: 8px;
      padding: 28px 24px 24px;
      box-shadow: 0 18px 38px rgba(17, 24, 39, .08);
    }}
    .brand {{
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 14px;
      margin-bottom: 18px;
      text-align: center;
    }}
    .brand img {{
      display: block;
      width: min(100%, 320px);
      height: auto;
    }}
    h1 {{ margin: 0; font-size: 20px; }}
    label {{ display: block; margin-bottom: 8px; font-weight: 650; }}
    input {{
      width: 100%;
      box-sizing: border-box;
      border: 1px solid #b8c2cc;
      border-radius: 6px;
      padding: 10px 12px;
      font: inherit;
    }}
    button {{
      width: 100%;
      margin-top: 14px;
      border: 0;
      border-radius: 6px;
      padding: 10px 12px;
      background: #1769aa;
      color: #fff;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }}
    .error {{ color: #b42318; margin: 0 0 12px; }}
  </style>
</head>
<body>
  <main>
    <div class="brand">
      <img src="/static/logo.png" alt="{APP_NAME}">
      <h1>{APP_NAME}</h1>
    </div>
    {error_html}
    <form method="post" action="/login">
      <label for="password">管理密码</label>
      <input id="password" name="password" type="password" autocomplete="current-password" required>
      <button type="submit">登录</button>
    </form>
  </main>
</body>
</html>
"""


def _render_dashboard(subscription_url: str, csrf: str, nodes: list[Any]) -> str:
    rows = "\n".join(_render_node_row(row, csrf) for row in nodes)
    if not rows:
        rows = '<tr><td colspan="5" class="empty">还没有节点</td></tr>'

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{APP_NAME}</title>
  <style>
    body {{
      margin: 0;
      font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f4f6f8;
      color: #17202a;
    }}
    header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 16px 22px;
      background: #17202a;
      color: #fff;
    }}
    header h1 {{ margin: 0; font-size: 18px; }}
    main {{ width: min(1180px, calc(100vw - 32px)); margin: 22px auto; }}
    section {{
      background: #fff;
      border: 1px solid #d7dde5;
      border-radius: 8px;
      padding: 16px;
      margin-bottom: 16px;
    }}
    h2 {{ margin: 0 0 12px; font-size: 16px; }}
    .url {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      align-items: center;
    }}
    .url-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    code {{
      display: block;
      overflow-wrap: anywhere;
      background: #eef2f6;
      border: 1px solid #d7dde5;
      border-radius: 6px;
      padding: 10px;
      color: #0f172a;
    }}
    textarea, input[type="text"] {{
      width: 100%;
      box-sizing: border-box;
      border: 1px solid #b8c2cc;
      border-radius: 6px;
      padding: 8px 10px;
      font: inherit;
      background: #fff;
    }}
    textarea {{ min-height: 132px; resize: vertical; }}
    label {{ display: block; margin-bottom: 8px; font-weight: 650; }}
    button {{
      border: 0;
      border-radius: 6px;
      padding: 8px 12px;
      background: #1769aa;
      color: #fff;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
    }}
    button.secondary {{ background: #596774; }}
    button.danger {{ background: #b42318; }}
    .actions {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-top: 12px; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    th, td {{ border-top: 1px solid #e5e9ef; padding: 9px 8px; vertical-align: top; }}
    th {{ text-align: left; color: #596774; font-size: 12px; }}
    .id {{ width: 56px; }}
    .name {{ width: 180px; }}
    .state {{ width: 96px; }}
    .ops {{ width: 150px; }}
    .uri input {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
    .inline {{ display: inline; }}
    .row-actions {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .empty {{ color: #596774; text-align: center; padding: 20px; }}
    @media (max-width: 820px) {{
      .url {{ grid-template-columns: 1fr; }}
      .url-actions {{ justify-content: flex-start; }}
      table, thead, tbody, th, td, tr {{ display: block; }}
      thead {{ display: none; }}
      tr {{ border-top: 1px solid #e5e9ef; padding: 10px 0; }}
      td {{ border-top: 0; padding: 6px 0; }}
      .id, .name, .state, .ops {{ width: auto; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{APP_NAME}</h1>
    <form method="post" action="/logout">
      <input type="hidden" name="csrf" value="{html.escape(csrf)}">
      <button class="secondary" type="submit">退出</button>
    </form>
  </header>
  <main>
    <section>
      <h2>订阅链接</h2>
      <div class="url">
        <code id="sub-url">{html.escape(subscription_url)}</code>
        <div class="url-actions">
          <button
            class="secondary"
            id="copy-sub-url"
            type="button"
            data-copy-text="{html.escape(subscription_url)}"
          >
            复制链接
          </button>
          <form method="post" action="/token/reset">
            <input type="hidden" name="csrf" value="{html.escape(csrf)}">
            <button class="secondary" type="submit">重置链接</button>
          </form>
          <span id="copy-sub-status" aria-live="polite" style="color:#596774;font-size:12px;"></span>
        </div>
      </div>
    </section>

    <section>
      <h2>添加节点</h2>
      <form method="post" action="/nodes">
        <input type="hidden" name="csrf" value="{html.escape(csrf)}">
        <label for="nodes">每行一个 ss/vmess/vless/trojan 等节点链接</label>
        <textarea id="nodes" name="nodes" placeholder="vless://...#US-01&#10;trojan://...#HK-01"></textarea>
        <div class="actions">
          <button type="submit">添加节点</button>
        </div>
      </form>
    </section>

    <section>
      <h2>节点列表</h2>
      <table>
        <thead>
          <tr>
            <th class="id">ID</th>
            <th class="name">名称</th>
            <th>节点链接</th>
            <th class="state">启用</th>
            <th class="ops">操作</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </section>
  </main>
  <script>
    (() => {{
      const button = document.getElementById("copy-sub-url");
      const status = document.getElementById("copy-sub-status");
      if (!button) return;

      const setStatus = (message) => {{
        if (status) {{
          status.textContent = message;
        }}
      }};

      const fallbackCopy = (text) => {{
        const textarea = document.createElement("textarea");
        textarea.value = text;
        textarea.setAttribute("readonly", "true");
        textarea.style.position = "fixed";
        textarea.style.top = "-9999px";
        textarea.style.opacity = "0";
        document.body.appendChild(textarea);
        textarea.select();
        textarea.setSelectionRange(0, textarea.value.length);
        const ok = document.execCommand("copy");
        document.body.removeChild(textarea);
        return ok;
      }};

      button.addEventListener("click", async () => {{
        const text = button.dataset.copyText || "";
        if (!text) return;

        try {{
          if (navigator.clipboard && navigator.clipboard.writeText) {{
            await navigator.clipboard.writeText(text);
          }} else if (!fallbackCopy(text)) {{
            throw new Error("copy failed");
          }}
          setStatus("已复制");
          window.setTimeout(() => setStatus(""), 1800);
        }} catch (error) {{
          setStatus("复制失败");
          window.setTimeout(() => setStatus(""), 1800);
        }}
      }});
    }})();
  </script>
</body>
</html>
"""


def _render_node_row(row: Any, csrf: str) -> str:
    checked = "checked" if row["enabled"] else ""
    node_id = int(row["id"])
    return f"""
<tr>
  <td class="id">{node_id}</td>
  <td class="name">
    <form method="post" action="/nodes/{node_id}/update" id="node-{node_id}">
      <input type="hidden" name="csrf" value="{html.escape(csrf)}">
      <input type="text" name="name" value="{html.escape(row['name'])}">
    </form>
  </td>
  <td class="uri">
    <input form="node-{node_id}" type="text" name="uri" value="{html.escape(row['uri'])}">
  </td>
  <td class="state">
    <input form="node-{node_id}" type="checkbox" name="enabled" value="1" {checked}>
  </td>
  <td class="ops">
    <div class="row-actions">
      <button form="node-{node_id}" type="submit">保存</button>
      <form method="post" action="/nodes/{node_id}/delete" class="inline">
        <input type="hidden" name="csrf" value="{html.escape(csrf)}">
        <button class="danger" type="submit">删除</button>
      </form>
    </div>
  </td>
</tr>
"""


def _make_session(secret_key: str, session_version: int) -> str:
    expires_at = str(int(time.time()) + SESSION_SECONDS)
    nonce = os.urandom(16).hex()
    body = f"{expires_at}:{session_version}:{nonce}"
    signature = hmac.digest(secret_key.encode("utf-8"), body.encode("utf-8"), "sha256")
    return f"{body}:{signature.hex()}"


def _valid_session(value: str, secret_key: str, session_version: int) -> bool:
    parts = value.split(":")
    if len(parts) != 4:
        return False
    expires_at, supplied_version, nonce, supplied_signature = parts
    if not expires_at.isdigit() or int(expires_at) < int(time.time()):
        return False
    if not supplied_version.isdigit() or int(supplied_version) != session_version:
        return False
    body = f"{expires_at}:{supplied_version}:{nonce}"
    expected = hmac.digest(secret_key.encode("utf-8"), body.encode("utf-8"), "sha256")
    return hmac.compare_digest(supplied_signature, expected.hex())


def _csrf_token(session_value: str, secret_key: str) -> str:
    return hmac.digest(
        secret_key.encode("utf-8"),
        f"csrf:{session_value}".encode("utf-8"),
        "sha256",
    ).hex()


def _match_node_route(path: str, prefix: str, suffix: str) -> int | None:
    if not path.startswith(prefix) or not path.endswith(suffix):
        return None
    value = path[len(prefix) : len(path) - len(suffix)]
    if not value.isdigit():
        return None
    return int(value)


def _required_env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"{name} must be set.")
    return value


def _truthy_env(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    return normalized in {"1", "true", "yes", "on"}
