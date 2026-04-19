from __future__ import annotations

import argparse
from pathlib import Path

from argcomplete_snapshot.cache import read_snapshot
from argcomplete_snapshot.refresh import refresh_from_parser_factory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mycli")
    parser.add_argument("--output", choices=["json", "yaml"])
    return parser


def test_refresh_writes_artifacts_and_skips_when_unchanged(tmp_path: Path) -> None:
    snapshot, paths, refreshed = refresh_from_parser_factory(
        parser_factory=build_parser,
        cache_root=tmp_path,
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.0.0",
    )

    assert refreshed is True
    assert paths.snapshot.exists()
    assert paths.completion.exists()
    assert paths.stamp.exists()
    assert read_snapshot(paths).fingerprint == snapshot.fingerprint

    snapshot_again, same_paths, refreshed_again = refresh_from_parser_factory(
        parser_factory=build_parser,
        cache_root=tmp_path,
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.0.0",
    )

    assert same_paths == paths
    assert snapshot_again.fingerprint == snapshot.fingerprint
    assert refreshed_again is False


def test_refresh_rebuilds_when_version_changes(tmp_path: Path) -> None:
    refresh_from_parser_factory(
        parser_factory=build_parser,
        cache_root=tmp_path,
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.0.0",
    )

    snapshot, paths, refreshed = refresh_from_parser_factory(
        parser_factory=build_parser,
        cache_root=tmp_path,
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.1.0",
    )

    stamp = paths.stamp.read_text()
    assert refreshed is True
    assert snapshot.package_version == "1.1.0"
    assert "entrypoint='mycli'" in stamp
    assert "package_version='1.1.0'" in stamp
