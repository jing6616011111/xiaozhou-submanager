import base64
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import unquote


SUPPORTED_SCHEMES = {
    "ss",
    "ssr",
    "vmess",
    "vless",
    "trojan",
    "hysteria",
    "hysteria2",
    "hy2",
    "tuic",
}


@dataclass(frozen=True)
class ParsedNode:
    name: str
    scheme: str
    uri: str


@dataclass(frozen=True)
class AddNodesResult:
    added: int
    duplicates: int
    invalid: list[str]


def parse_node_uri(raw_uri: str) -> ParsedNode:
    uri = raw_uri.strip()
    if not uri:
        raise ValueError("Node link is empty.")

    if "://" not in uri:
        raise ValueError("Node link must include a URI scheme.")

    scheme = uri.split(":", 1)[0].lower()
    if scheme not in SUPPORTED_SCHEMES:
        raise ValueError(f"Unsupported node scheme: {scheme}")

    fragment = uri.rsplit("#", 1)[1] if "#" in uri else ""
    name = unquote(fragment).strip() if fragment else f"{scheme.upper()} node"
    if not name:
        name = f"{scheme.upper()} node"

    return ParsedNode(name=name, scheme=scheme, uri=uri)


def render_subscription(uris: Iterable[str]) -> str:
    lines = [uri.strip() for uri in uris if uri.strip()]
    return base64.b64encode("\n".join(lines).encode("utf-8")).decode("ascii")


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS nodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            scheme TEXT NOT NULL,
            uri TEXT NOT NULL UNIQUE,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    if _get_setting(conn, "subscription_token") is None:
        _set_setting(conn, "subscription_token", _new_token())
    if _get_setting(conn, "csrf_token") is None:
        _set_setting(conn, "csrf_token", _new_token())
    if _get_setting(conn, "session_version") is None:
        _set_setting(conn, "session_version", "0")
    conn.commit()


def add_nodes(conn: sqlite3.Connection, raw_nodes: str) -> AddNodesResult:
    added = 0
    duplicates = 0
    invalid: list[str] = []

    for raw_line in raw_nodes.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        try:
            parsed = parse_node_uri(line)
        except ValueError:
            invalid.append(line)
            continue

        try:
            conn.execute(
                """
                INSERT INTO nodes (name, scheme, uri, enabled, created_at)
                VALUES (?, ?, ?, 1, ?)
                """,
                (parsed.name, parsed.scheme, parsed.uri, _now_iso()),
            )
            added += 1
        except sqlite3.IntegrityError:
            duplicates += 1

    conn.commit()
    return AddNodesResult(added=added, duplicates=duplicates, invalid=invalid)


def list_nodes(conn: sqlite3.Connection, enabled_only: bool = False) -> list[sqlite3.Row]:
    if enabled_only:
        cursor = conn.execute(
            """
            SELECT id, name, scheme, uri, enabled, created_at
            FROM nodes
            WHERE enabled = 1
            ORDER BY id ASC
            """
        )
    else:
        cursor = conn.execute(
            """
            SELECT id, name, scheme, uri, enabled, created_at
            FROM nodes
            ORDER BY id ASC
            """
        )
    return list(cursor.fetchall())


def update_node(
    conn: sqlite3.Connection, node_id: int, name: str, uri: str, enabled: bool
) -> None:
    parsed = parse_node_uri(uri)
    display_name = name.strip() or parsed.name
    conn.execute(
        """
        UPDATE nodes
        SET name = ?, scheme = ?, uri = ?, enabled = ?
        WHERE id = ?
        """,
        (display_name, parsed.scheme, parsed.uri, 1 if enabled else 0, node_id),
    )
    conn.commit()


def delete_node(conn: sqlite3.Connection, node_id: int) -> None:
    conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
    conn.commit()


def get_subscription_token(conn: sqlite3.Connection) -> str:
    token = _get_setting(conn, "subscription_token")
    if token is None:
        token = _new_token()
        _set_setting(conn, "subscription_token", token)
        conn.commit()
    return token


def reset_subscription_token(conn: sqlite3.Connection) -> str:
    token = _new_token()
    _set_setting(conn, "subscription_token", token)
    conn.commit()
    return token


def get_session_version(conn: sqlite3.Connection) -> int:
    version = _get_setting(conn, "session_version")
    if version is None:
        version = "0"
        _set_setting(conn, "session_version", version)
        conn.commit()
    return int(version)


def bump_session_version(conn: sqlite3.Connection) -> int:
    next_version = get_session_version(conn) + 1
    _set_setting(conn, "session_version", str(next_version))
    conn.commit()
    return next_version


def get_csrf_token(conn: sqlite3.Connection) -> str:
    token = _get_setting(conn, "csrf_token")
    if token is None:
        token = _new_token()
        _set_setting(conn, "csrf_token", token)
        conn.commit()
    return token


def _get_setting(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return None if row is None else row["value"]


def _set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        """
        INSERT INTO settings (key, value)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def _new_token() -> str:
    return secrets.token_urlsafe(32)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
