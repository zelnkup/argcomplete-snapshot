from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Self


@dataclass(slots=True)
class ValueSpec:
    name: str
    kind: str = "plain"


@dataclass(slots=True)
class CommandNode:
    subcommands: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    positionals: list[ValueSpec] = field(default_factory=list)


@dataclass(slots=True)
class OptionMetadata:
    takes_value: bool
    kind: str = "plain"
    choices: list[str] = field(default_factory=list)
    resolver: str | None = None


@dataclass(slots=True)
class RuntimeMetadata:
    executable_path: str = ""
    executable_mtime: int = 0
    executable_size: int = 0


@dataclass(slots=True)
class Snapshot:
    schema_version: int
    cli_name: str
    distribution: str
    package_version: str
    entrypoint: str
    fingerprint: str
    fallback_command: str | None
    runtime: RuntimeMetadata
    commands: dict[str, CommandNode]
    option_metadata: dict[str, OptionMetadata]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Self:
        command_data = _require_mapping(data.get("commands"), "commands")
        option_data = _require_mapping(data.get("option_metadata"), "option_metadata")
        commands = {
            path: CommandNode(
                subcommands=_require_string_list(node.get("subcommands"), f"{path}.subcommands"),
                options=_require_string_list(node.get("options"), f"{path}.options"),
                positionals=_parse_positionals(node.get("positionals"), path),
            )
            for path, node in _iter_nodes(command_data).items()
        }
        option_metadata = {
            option: _parse_option_metadata(meta, option)
            for option, meta in _iter_nodes(option_data).items()
        }
        return cls(
            schema_version=_require_int(data.get("schema_version"), "schema_version"),
            cli_name=_require_string(data.get("cli_name"), "cli_name"),
            distribution=_require_string(data.get("distribution"), "distribution"),
            package_version=_require_string(data.get("package_version"), "package_version"),
            entrypoint=_require_string(data.get("entrypoint"), "entrypoint"),
            fingerprint=_require_string(data.get("fingerprint"), "fingerprint"),
            fallback_command=_optional_string(data.get("fallback_command"), "fallback_command"),
            runtime=_parse_runtime(data.get("runtime")),
            commands=commands,
            option_metadata=option_metadata,
        )


def _iter_nodes(data: dict[object, object]) -> dict[str, dict[object, object]]:
    parsed: dict[str, dict[object, object]] = {}
    for key, value in data.items():
        parsed[_require_string(key, "mapping key")] = _require_mapping(value, str(key))
    return parsed


def _parse_positionals(value: object, path: str) -> list[ValueSpec]:
    if value is None:
        return []
    if not isinstance(value, list):
        msg = f"{path}.positionals must be a list."
        raise TypeError(msg)
    positionals: list[ValueSpec] = []
    for index, item in enumerate(value):
        mapping = _require_mapping(item, f"{path}.positionals[{index}]")
        positionals.append(
            ValueSpec(
                name=_require_string(mapping.get("name"), f"{path}.positionals[{index}].name"),
                kind=_require_string(mapping.get("kind"), f"{path}.positionals[{index}].kind"),
            )
        )
    return positionals


def _parse_option_metadata(value: object, option: str) -> OptionMetadata:
    mapping = _require_mapping(value, option)
    resolver_value = mapping.get("resolver")
    return OptionMetadata(
        takes_value=_require_bool(mapping.get("takes_value"), f"{option}.takes_value"),
        kind=_require_string(mapping.get("kind"), f"{option}.kind"),
        choices=_require_string_list(mapping.get("choices"), f"{option}.choices"),
        resolver=(
            None
            if resolver_value is None
            else _require_string(resolver_value, f"{option}.resolver")
        ),
    )


def _parse_runtime(value: object) -> RuntimeMetadata:
    mapping = _require_mapping(value, "runtime")
    return RuntimeMetadata(
        executable_path=_require_string(
            mapping.get("executable_path"),
            "runtime.executable_path",
        ),
        executable_mtime=_require_int(
            mapping.get("executable_mtime"),
            "runtime.executable_mtime",
        ),
        executable_size=_require_int(
            mapping.get("executable_size"),
            "runtime.executable_size",
        ),
    )


def _require_mapping(value: object, label: str) -> dict[object, object]:
    if not isinstance(value, dict):
        msg = f"{label} must be a mapping."
        raise TypeError(msg)
    return value


def _require_string_list(value: object, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        msg = f"{label} must be a list of strings."
        raise TypeError(msg)
    return list(value)


def _require_string(value: object, label: str) -> str:
    if not isinstance(value, str):
        msg = f"{label} must be a string."
        raise TypeError(msg)
    return value


def _optional_string(value: object, label: str) -> str | None:
    if value is None:
        return None
    return _require_string(value, label)


def _require_int(value: object, label: str) -> int:
    if not isinstance(value, int):
        msg = f"{label} must be an integer."
        raise TypeError(msg)
    return value


def _require_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        msg = f"{label} must be a boolean."
        raise TypeError(msg)
    return value
