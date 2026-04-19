from __future__ import annotations

import argparse

from argcomplete_snapshot import CompletionKind, extract_snapshot, set_completion


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mycli")
    parser.add_argument("--output", choices=["json", "yaml"])
    region = parser.add_argument("--region")
    set_completion(region, resolver="config_regions")
    parser.add_argument("target")
    subparsers = parser.add_subparsers(dest="command")
    server = subparsers.add_parser("server")
    server.add_argument("--format", choices=["table", "json"])
    path = server.add_argument("--path")
    set_completion(path, kind=CompletionKind.FILE)
    return parser


def test_extract_snapshot_builds_command_tree() -> None:
    snapshot = extract_snapshot(
        build_parser(),
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.2.3",
    )

    assert snapshot.package_version == "1.2.3"
    assert snapshot.entrypoint == "mycli"
    assert snapshot.fallback_command is None
    assert snapshot.commands[""].subcommands == ["server"]
    assert snapshot.commands[""].options == ["--output", "--region"]
    assert snapshot.commands[""].positionals[0].name == "target"
    assert snapshot.option_metadata["--output"].kind == "choice"
    assert snapshot.option_metadata["--output"].choices == ["json", "yaml"]
    assert snapshot.option_metadata["--region"].kind == "resolver"
    assert snapshot.option_metadata["--region"].resolver == "config_regions"
    assert snapshot.commands["server"].options == ["--format", "--path"]
    assert snapshot.option_metadata["--path"].kind == "file"
    assert snapshot.fingerprint.startswith("sha256:")
