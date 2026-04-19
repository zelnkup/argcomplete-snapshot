from __future__ import annotations

from argcomplete_snapshot.emit_bash import emit_bash
from argcomplete_snapshot.spec import CommandNode, OptionMetadata, RuntimeMetadata, Snapshot


def test_emit_bash_renders_shell_maps() -> None:
    snapshot = Snapshot(
        schema_version=1,
        cli_name="mycli",
        distribution="mycli",
        package_version="1.0.0",
        entrypoint="mycli",
        fingerprint="sha256:123",
        fallback_command="mycli --resolver-fallback",
        runtime=RuntimeMetadata(),
        commands={
            "": CommandNode(subcommands=["server"], options=["--help", "--output"]),
            "server": CommandNode(subcommands=[], options=["--region"]),
        },
        option_metadata={
            "--output": OptionMetadata(takes_value=True, kind="choice", choices=["json", "yaml"]),
            "--region": OptionMetadata(
                takes_value=True,
                kind="resolver",
                resolver="config_regions",
            ),
        },
    )

    script = emit_bash(snapshot)

    assert "declare -Ag __acs_subcommands" in script
    assert "declare -Ag __acs_takes_value" in script
    assert "__acs_subcommands['__root__']='server'" in script
    assert "__acs_options['__root__']='--help --output'" in script
    assert "__acs_choices['--output']='json yaml'" in script
    assert "__acs_resolvers['--region']='config_regions'" in script
    assert "__acs_fallback_command='mycli --resolver-fallback'" in script
    assert "_acs_complete_mycli()" in script
