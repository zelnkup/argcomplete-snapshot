from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from argcomplete_snapshot import CompletionKind, render_activation, set_completion
from argcomplete_snapshot.refresh import refresh_from_parser_factory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mycli")
    parser.add_argument("--output", choices=["json", "yaml"])
    region = parser.add_argument("--region")
    set_completion(region, resolver="env_vars")
    target = parser.add_argument("target")
    set_completion(target, kind=CompletionKind.FILE)
    return parser


def test_generated_completion_script_completes_option_prefix(tmp_path: Path) -> None:
    _, paths, _ = refresh_from_parser_factory(
        parser_factory=build_parser,
        cache_root=tmp_path,
        cli_name="mycli",
        distribution_name="mycli",
        package_version="1.0.0",
        entrypoint="mycli",
    )

    command = """
source "$1"
COMP_WORDS=(mycli --ou)
COMP_CWORD=1
COMP_LINE='mycli --ou'
COMP_POINT=${#COMP_LINE}
_acs_complete_mycli
printf '%s\n' "${COMPREPLY[@]}"
"""
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", command, "bash", str(paths.completion)],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.strip() == "--output"


def test_render_activation_contains_refresh_command(tmp_path: Path) -> None:
    activation = render_activation(
        cli_name="mycli",
        distribution_name="mycli",
        factory="example.module:build_parser",
        cache_root=tmp_path,
        fallback_command="mycli --resolver-fallback",
    )

    assert "acs-refresh" in activation
    assert "print-activation" not in activation
    assert "complete -F _acs_complete_mycli 'mycli'" in activation
