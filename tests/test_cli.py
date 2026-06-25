import unittest

from submanager.cli import build_parser


class CliTests(unittest.TestCase):
    def test_parser_defaults_to_local_host_and_standard_port(self):
        args = build_parser().parse_args([])

        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8080)
        self.assertEqual(args.db_path, "/var/lib/submanager/app.sqlite3")


if __name__ == "__main__":
    unittest.main()
