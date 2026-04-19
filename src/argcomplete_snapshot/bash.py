from __future__ import annotations

from pathlib import Path

from .cache import cache_paths_for


def render_activation(
    *,
    cli_name: str,
    distribution_name: str,
    factory: str,
    cache_root: Path,
    entrypoint: str | None = None,
    fallback_command: str | None = None,
) -> str:
    resolved_entrypoint = entrypoint or cli_name
    paths = cache_paths_for(cache_root, cli_name)
    safe_name = _safe_name(cli_name)
    real_function_name = f"_acs_complete_{safe_name}"
    bootstrap_function_name = f"__acs_bootstrap_{safe_name}"
    refresh_command = _shell_join(
        [
            "acs-refresh",
            "refresh",
            "--factory",
            factory,
            "--cli-name",
            cli_name,
            "--distribution",
            distribution_name,
            "--cache-root",
            str(cache_root),
            "--entrypoint",
            resolved_entrypoint,
            *(["--fallback-command", fallback_command] if fallback_command else []),
        ]
    )
    return f"""# shellcheck shell=bash
__acs_stat_signature() {{
    local target="$1"
    if [[ ! -e "$target" ]]; then
        return 1
    fi
    if stat -f '%N|%m|%z' "$target" >/dev/null 2>&1; then
        stat -f '%N|%m|%z' "$target"
        return 0
    fi
    stat -c '%n|%Y|%s' "$target"
}}

__acs_needs_refresh_{safe_name}() {{
    local stamp_file={_shell_quote(str(paths.stamp))}
    local executable
    local current_signature
    if [[ ! -f "$stamp_file" ]]; then
        return 0
    fi
    source "$stamp_file"
    executable="$(command -v { _shell_quote(resolved_entrypoint) })" || return 0
    current_signature="$(__acs_stat_signature "$executable")" || return 0
    [[ "$schema" != "1" ]] && return 0
    [[ "$entrypoint" != { _shell_quote(resolved_entrypoint) } ]] && return 0
    [[ "$current_signature" != "$runtime_signature" ]]
}}

__acs_activate_{safe_name}() {{
    local completion_file={_shell_quote(str(paths.completion))}
    if __acs_needs_refresh_{safe_name} || [[ ! -f "$completion_file" ]]; then
        {refresh_command} >/dev/null 2>&1 || true
    fi
    [[ -f "$completion_file" ]] || return 1
    source "$completion_file"
}}

{bootstrap_function_name}() {{
    if ! __acs_activate_{safe_name}; then
        COMPREPLY=()
        return 1
    fi
    complete -F {real_function_name} { _shell_quote(cli_name) }
    {real_function_name}
}}

complete -F {bootstrap_function_name} { _shell_quote(cli_name) }
"""


def _safe_name(value: str) -> str:
    return "".join(character if character.isalnum() else "_" for character in value)


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def _shell_join(parts: list[str]) -> str:
    return " ".join(_shell_quote(part) for part in parts)
