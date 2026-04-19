from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

from .cache import CachePaths, cache_paths_for, needs_refresh, write_snapshot_artifacts
from .emit_bash import emit_bash
from .extract import extract_snapshot
from .spec import Snapshot


def refresh_from_parser_factory(
    *,
    parser_factory: Callable[[], argparse.ArgumentParser],
    cache_root: Path,
    cli_name: str,
    distribution_name: str,
    package_version: str | None = None,
    entrypoint: str | None = None,
    fallback_command: str | None = None,
    force: bool = False,
) -> tuple[Snapshot, CachePaths, bool]:
    parser = parser_factory()
    return refresh_from_parser(
        parser,
        cache_root=cache_root,
        cli_name=cli_name,
        distribution_name=distribution_name,
        package_version=package_version,
        entrypoint=entrypoint,
        fallback_command=fallback_command,
        force=force,
    )


def refresh_from_parser(
    parser: argparse.ArgumentParser,
    *,
    cache_root: Path,
    cli_name: str,
    distribution_name: str,
    package_version: str | None = None,
    entrypoint: str | None = None,
    fallback_command: str | None = None,
    force: bool = False,
) -> tuple[Snapshot, CachePaths, bool]:
    snapshot = extract_snapshot(
        parser,
        cli_name=cli_name,
        distribution_name=distribution_name,
        package_version=package_version,
        entrypoint=entrypoint,
        fallback_command=fallback_command,
    )
    paths = cache_paths_for(cache_root, cli_name)
    refreshed = force or needs_refresh(
        paths,
        package_version=snapshot.package_version,
        fingerprint=snapshot.fingerprint,
    )
    if refreshed:
        bash_script = emit_bash(snapshot)
        write_snapshot_artifacts(paths, snapshot=snapshot, bash_script=bash_script)
    return snapshot, paths, refreshed
