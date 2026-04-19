from __future__ import annotations

import argparse
import os
from collections.abc import Iterable

from argcomplete_snapshot import set_completion

REGIONS = ["us-east-1", "us-east-2", "us-west-2", "eu-west-1"]


def _region_completer(prefix: str, **_: object) -> Iterable[str]:
    return [region for region in REGIONS if region.startswith(prefix)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slow-dynamic-cli")
    parser.add_argument("--profile", choices=["dev", "stage", "prod"])
    subparsers = parser.add_subparsers(dest="command")
    server = subparsers.add_parser("server")
    region = server.add_argument("--region")
    region.completer = _region_completer  # type: ignore[attr-defined]
    set_completion(region, resolver="config_regions")
    return parser


def main() -> int:
    if "--resolver-fallback" in os.sys.argv:
        prefix = os.environ.get("ACS_CURRENT", "")
        for region in _region_completer(prefix):
            print(region)
        return 0
    import argcomplete

    from . import common

    parser = build_parser()
    parser.description = f"requests={common.REQUESTS_VERSION}"
    argcomplete.autocomplete(parser)
    parser.parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
