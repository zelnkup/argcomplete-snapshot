from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections.abc import Iterable
from enum import StrEnum
from importlib import metadata
from pathlib import Path

from .spec import CommandNode, OptionMetadata, RuntimeMetadata, Snapshot, ValueSpec


class CompletionKind(StrEnum):
    PLAIN = "plain"
    FILE = "file"
    DIR = "dir"
    CHOICE = "choice"
    RESOLVER = "resolver"


def set_completion(
    action: argparse.Action,
    *,
    kind: CompletionKind | None = None,
    resolver: str | None = None,
) -> argparse.Action:
    if kind is not None:
        action.acs_kind = kind.value  # type: ignore[attr-defined]
    if resolver is not None:
        action.acs_resolver = resolver  # type: ignore[attr-defined]
    return action


def extract_snapshot(
    parser: argparse.ArgumentParser,
    *,
    cli_name: str,
    distribution_name: str,
    package_version: str | None = None,
    entrypoint: str | None = None,
    fallback_command: str | None = None,
) -> Snapshot:
    package_version = package_version or _resolve_package_version(distribution_name)
    resolved_entrypoint = entrypoint or cli_name
    commands, option_metadata = _walk_parser(parser, path=())
    snapshot = Snapshot(
        schema_version=1,
        cli_name=cli_name,
        distribution=distribution_name,
        package_version=package_version,
        entrypoint=resolved_entrypoint,
        fingerprint="",
        fallback_command=fallback_command,
        runtime=_runtime_metadata(resolved_entrypoint),
        commands=commands,
        option_metadata=option_metadata,
    )
    fingerprint_source = json.dumps(snapshot.to_dict(), sort_keys=True)
    snapshot.fingerprint = f"sha256:{hashlib.sha256(fingerprint_source.encode()).hexdigest()}"
    return snapshot


def _resolve_package_version(distribution_name: str) -> str:
    try:
        return metadata.version(distribution_name)
    except metadata.PackageNotFoundError:
        return "0+unknown"


def _runtime_metadata(entrypoint: str) -> RuntimeMetadata:
    executable = shutil.which(entrypoint)
    if executable is None:
        return RuntimeMetadata()
    stat_result = Path(executable).stat()
    return RuntimeMetadata(
        executable_path=executable,
        executable_mtime=int(stat_result.st_mtime),
        executable_size=stat_result.st_size,
    )


def _walk_parser(
    parser: argparse.ArgumentParser,
    *,
    path: tuple[str, ...],
) -> tuple[dict[str, CommandNode], dict[str, OptionMetadata]]:
    command_key = " ".join(path)
    node = CommandNode()
    option_metadata: dict[str, OptionMetadata] = {}
    commands: dict[str, CommandNode] = {}

    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for subcommand, subparser in action.choices.items():
                node.subcommands.append(subcommand)
                child_commands, child_metadata = _walk_parser(subparser, path=(*path, subcommand))
                commands.update(child_commands)
                option_metadata.update(child_metadata)
            continue

        if action.option_strings:
            long_options = [option for option in action.option_strings if option.startswith("--")]
            if not long_options and action.option_strings:
                long_options = [action.option_strings[0]]
            if action.dest == "help":
                continue
            node.options.extend(long_options)
            option_metadata.update(_extract_option_metadata(action, long_options))
            continue

        if action.dest in {"help"}:
            continue
        node.positionals.append(_extract_positional(action))

    node.subcommands.sort()
    node.options = sorted(dict.fromkeys(node.options))
    commands[command_key] = node
    return commands, option_metadata


def _extract_option_metadata(
    action: argparse.Action,
    option_names: Iterable[str],
) -> dict[str, OptionMetadata]:
    metadata_by_option: dict[str, OptionMetadata] = {}
    for option_name in option_names:
        metadata_by_option[option_name] = OptionMetadata(
            takes_value=_takes_value(action),
            kind=_detect_kind(action),
            choices=_choices(action),
            resolver=_resolver(action),
        )
    return metadata_by_option


def _takes_value(action: argparse.Action) -> bool:
    if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
        return False
    return action.nargs != 0


def _detect_kind(action: argparse.Action) -> str:
    resolver = _resolver(action)
    if resolver is not None:
        return CompletionKind.RESOLVER.value
    if action.choices:
        return CompletionKind.CHOICE.value
    explicit_kind = getattr(action, "acs_kind", None)
    if isinstance(explicit_kind, str):
        return explicit_kind
    return CompletionKind.PLAIN.value


def _choices(action: argparse.Action) -> list[str]:
    if action.choices is None:
        return []
    return [str(choice) for choice in action.choices]


def _resolver(action: argparse.Action) -> str | None:
    resolver = getattr(action, "acs_resolver", None)
    if resolver is None:
        return None
    return str(resolver)


def _extract_positional(action: argparse.Action) -> ValueSpec:
    kind = _detect_kind(action)
    if action.choices:
        kind = CompletionKind.CHOICE.value
    return ValueSpec(name=action.dest, kind=kind)
