from __future__ import annotations

import argparse

import argcomplete

from . import common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slow-static-cli")
    parser.add_argument("--profile", choices=["dev", "stage", "prod"])
    parser.add_argument("--output", choices=["json", "yaml", "text"])
    subparsers = parser.add_subparsers(dest="command")
    server = subparsers.add_parser("server")
    server.add_argument("--format", choices=["table", "json", "yaml"])
    server.add_argument("--verbose", action="store_true")
    return parser


def main() -> int:
    parser = build_parser()
    parser.description = f"requests={common.REQUESTS_VERSION}"
    argcomplete.autocomplete(parser)
    parser.parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
