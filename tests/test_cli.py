from __future__ import annotations

import json
import runpy
import sys
import types
from pathlib import Path

import pytest

from argcomplete_snapshot.cli import main

FACTORY = "cli_fixture_module:build_parser"


def build_parser() -> object:
    import argparse

    parser = argparse.ArgumentParser(prog="cli-fixture")
    parser.add_argument("--output", choices=["json", "yaml"])
    return parser


@pytest.fixture()
def install_factory_module(monkeypatch: pytest.MonkeyPatch) -> None:
    module = types.ModuleType("cli_fixture_module")
    module.build_parser = build_parser
    monkeypatch.setitem(sys.modules, "cli_fixture_module", module)


def test_refresh_command_emits_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    install_factory_module: None,  # noqa: ARG001
) -> None:
    exit_code = main(
        [
            "refresh",
            "--factory",
            FACTORY,
            "--cli-name",
            "cli-fixture",
            "--distribution",
            "cli-fixture",
            "--cache-root",
            str(tmp_path),
            "--package-version",
            "1.0.0",
        ]
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["cli_name"] == "cli-fixture"
    assert payload["distribution"] == "cli-fixture"
    assert payload["package_version"] == "1.0.0"


def test_print_activation_emits_shell_snippet(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    install_factory_module: None,  # noqa: ARG001
) -> None:
    exit_code = main(
        [
            "print-activation",
            "--factory",
            FACTORY,
            "--cli-name",
            "cli-fixture",
            "--distribution",
            "cli-fixture",
            "--cache-root",
            str(tmp_path),
        ]
    )

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "complete -F" in captured.out
    assert "__acs_bootstrap_cli_fixture" in captured.out


def test_invalid_factory_format_raises_value_error() -> None:
    with pytest.raises(ValueError, match="module:callable"):
        main(
            [
                "refresh",
                "--factory",
                "not-a-valid-factory",
                "--cli-name",
                "cli-fixture",
                "--distribution",
                "cli-fixture",
            ]
        )


def test_module_entrypoint_executes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    install_factory_module: None,  # noqa: ARG001
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
                "argcomplete_snapshot",
                "print-activation",
                "--factory",
                FACTORY,
                "--cli-name",
                "cli-fixture",
            "--distribution",
            "cli-fixture",
            "--cache-root",
            str(tmp_path),
        ],
    )

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("argcomplete_snapshot.__main__", run_name="__main__")

    captured = capsys.readouterr()
    assert exit_info.value.code == 0
    assert "__acs_bootstrap_cli_fixture" in captured.out
