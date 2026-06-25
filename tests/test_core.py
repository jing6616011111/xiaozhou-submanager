import base64
import sqlite3
import unittest

from submanager.core import (
    add_nodes,
    get_subscription_token,
    init_db,
    list_nodes,
    parse_node_uri,
    render_subscription,
    reset_subscription_token,
)


class NodeParsingTests(unittest.TestCase):
    def test_parse_supported_node_extracts_scheme_and_decoded_name(self):
        parsed = parse_node_uri(
            "vless://uuid@example.com:443?security=tls#Hong%20Kong-01"
        )

        self.assertEqual(parsed.scheme, "vless")
        self.assertEqual(parsed.name, "Hong Kong-01")
        self.assertEqual(
            parsed.uri,
            "vless://uuid@example.com:443?security=tls#Hong%20Kong-01",
        )

    def test_parse_supported_node_without_fragment_uses_scheme_name(self):
        parsed = parse_node_uri("trojan://password@example.com:443?sni=example.com")

        self.assertEqual(parsed.scheme, "trojan")
        self.assertEqual(parsed.name, "TROJAN node")

    def test_parse_rejects_empty_or_unknown_scheme(self):
        with self.assertRaises(ValueError):
            parse_node_uri("   ")

        with self.assertRaises(ValueError):
            parse_node_uri("ftp://example.com/config")


class SubscriptionRenderingTests(unittest.TestCase):
    def test_render_subscription_outputs_base64_node_lines(self):
        payload = render_subscription(["ss://one#A", "vless://two#B"])

        decoded = base64.b64decode(payload).decode("utf-8")
        self.assertEqual(decoded, "ss://one#A\nvless://two#B")


class DatabaseTests(unittest.TestCase):
    def test_add_nodes_persists_valid_unique_nodes(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        try:
            init_db(conn)

            result = add_nodes(
                conn,
                """
                ss://one#A
                ss://one#A
                vless://two#B
                ftp://bad
                """,
            )

            self.assertEqual(result.added, 2)
            self.assertEqual(result.duplicates, 1)
            self.assertEqual(result.invalid, ["ftp://bad"])
            self.assertEqual([node["name"] for node in list_nodes(conn)], ["A", "B"])
        finally:
            conn.close()

    def test_subscription_token_is_stable_until_reset(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        try:
            init_db(conn)

            first = get_subscription_token(conn)
            second = get_subscription_token(conn)
            reset = reset_subscription_token(conn)

            self.assertEqual(first, second)
            self.assertNotEqual(first, reset)
            self.assertGreaterEqual(len(reset), 32)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
