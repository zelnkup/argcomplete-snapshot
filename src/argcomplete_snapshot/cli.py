from __future__ import annotations

import argparse
import importlib
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

from .bash import render_activation
from .refresh import refresh_from_parser_factory


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="acs-refresh")
    subparsers = parser.add_subparsers(dest="command", required=True)

    refresh_parser = subparsers.add_parser("refresh")
    _add_shared_arguments(refresh_parser)
    refresh_parser.add_argument("--package-version")
    refresh_parser.add_argument("--force", action="store_true")

    activation_parser = subparsers.add_parser("print-activation")
    _add_shared_arguments(activation_parser)

    args = parser.parse_args(argv)
    factory = _load_factory(args.factory)

    if args.command == "print-activation":
        print(
            render_activation(
                cli_name=args.cli_name,
                distribution_name=args.distribution,
                factory=args.factory,
                cache_root=args.cache_root,
                entrypoint=args.entrypoint,
                fallback_command=args.fallback_command,
            )
        )
        return 0

    snapshot, paths, refreshed = refresh_from_parser_factory(
        parser_factory=factory,
        cache_root=args.cache_root,
        cli_name=args.cli_name,
        distribution_name=args.distribution,
        package_version=args.package_version,
        entrypoint=args.entrypoint,
        fallback_command=args.fallback_command,
        force=args.force,
    )
    print(
        json.dumps(
            {
                "cli_name": snapshot.cli_name,
                "distribution": snapshot.distribution,
                "package_version": snapshot.package_version,
                "fingerprint": snapshot.fingerprint,
                "refreshed": refreshed,
                "cache_dir": str(paths.root),
            }
        )
    )
    return 0


def _add_shared_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--factory", required=True, help="Import path in module:callable form.")
    parser.add_argument("--cli-name", required=True)
    parser.add_argument("--distribution", required=True)
    parser.add_argument("--cache-root", type=Path, default=Path("~/.cache").expanduser())
    parser.add_argument("--entrypoint")
    parser.add_argument("--fallback-command")


def _load_factory(import_path: str) -> Callable[[], argparse.ArgumentParser]:
    module_name, separator, attribute = import_path.partition(":")
    if not separator:
        msg = "--factory must be in module:callable format."
        raise ValueError(msg)
    module = importlib.import_module(module_name)
    factory = getattr(module, attribute)
    if not callable(factory):
        msg = f"{import_path!r} does not resolve to a callable."
        raise TypeError(msg)
    return cast("Callable[[], argparse.ArgumentParser]", factory)
