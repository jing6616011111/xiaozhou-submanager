import argparse
import os
from contextlib import suppress

from .web import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="submanager")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--db-path",
        default=os.environ.get("SUBMANAGER_DB", "/var/lib/submanager/app.sqlite3"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    os.environ.setdefault("SUBMANAGER_DB", args.db_path)
    server = create_server(args.host, args.port)
    with suppress(KeyboardInterrupt):
        server.serve_forever()
    return 0
