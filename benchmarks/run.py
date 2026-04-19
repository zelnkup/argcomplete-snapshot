from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

from argcomplete_snapshot import render_activation
from argcomplete_snapshot.refresh import refresh_from_parser_factory

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "benchmarks" / "results"
SPAWN_ITERATIONS = 5
HOT_ITERATIONS = 15

matplotlib.use("Agg")


@dataclass(slots=True)
class BenchmarkCase:
    name: str
    cli_name: str
    completion_line: str
    fallback_command: str | None = None
    invalidate_snapshot: bool = False
    supports_shtab: bool = True
    shtab_unavailable_reason: str = "n/a"


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workspace = RESULTS_DIR / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    bin_dir = workspace / "bin"
    cache_root = workspace / "cache"
    bin_dir.mkdir(exist_ok=True)
    cache_root.mkdir(exist_ok=True)

    python_executable = sys.executable
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    env["PYTHONPATH"] = str(ROOT)
    env["MPLCONFIGDIR"] = str(workspace / "mplconfig")
    env["XDG_CACHE_HOME"] = str(workspace / "xdg-cache")
    os.environ["PATH"] = env["PATH"]
    os.environ["PYTHONPATH"] = env["PYTHONPATH"]
    os.environ["MPLCONFIGDIR"] = env["MPLCONFIGDIR"]
    os.environ["XDG_CACHE_HOME"] = env["XDG_CACHE_HOME"]

    launchers = {
        "slow-static-cli": _write_launcher(
            bin_dir / "slow-static-cli",
            python_executable,
            "benchmarks.fixtures.slow_static_cli",
        ),
        "slow-dynamic-cli": _write_launcher(
            bin_dir / "slow-dynamic-cli",
            python_executable,
            "benchmarks.fixtures.slow_dynamic_cli",
        ),
    }

    static_factory = "benchmarks.fixtures.slow_static_cli:build_parser"
    dynamic_factory = "benchmarks.fixtures.slow_dynamic_cli:build_parser"

    _seed_snapshot(factory=static_factory, cli_name="slow-static-cli", cache_root=cache_root)
    _seed_snapshot(
        factory=dynamic_factory,
        cli_name="slow-dynamic-cli",
        cache_root=cache_root,
        fallback_command="slow-dynamic-cli --resolver-fallback",
    )

    activation_scripts = {
        "slow-static-cli": _write_text(
            workspace / "slow-static-cli-activation.sh",
            render_activation(
                cli_name="slow-static-cli",
                distribution_name="slow-static-cli",
                factory=static_factory,
                cache_root=cache_root,
                entrypoint="slow-static-cli",
            ),
        ),
        "slow-dynamic-cli": _write_text(
            workspace / "slow-dynamic-cli-activation.sh",
            render_activation(
                cli_name="slow-dynamic-cli",
                distribution_name="slow-dynamic-cli",
                factory=dynamic_factory,
                cache_root=cache_root,
                entrypoint="slow-dynamic-cli",
                fallback_command="slow-dynamic-cli --resolver-fallback",
            ),
        ),
    }

    default_scripts = {
        name: _write_default_completion_script(workspace / f"{name}-default.sh", name, env)
        for name in launchers
    }
    shtab_scripts = {
        "slow-static-cli": _write_shtab_completion_script(
            workspace / "slow-static-cli-shtab.sh",
            static_factory,
        ),
    }

    cases = [
        BenchmarkCase(
            name="Static option completion",
            cli_name="slow-static-cli",
            completion_line="slow-static-cli server --ou",
        ),
        BenchmarkCase(
            name="Static option completion after upgrade",
            cli_name="slow-static-cli",
            completion_line="slow-static-cli server --ou",
            invalidate_snapshot=True,
            supports_shtab=False,
            shtab_unavailable_reason="not applicable: no auto-refresh",
        ),
        BenchmarkCase(
            name="Dynamic option value completion",
            cli_name="slow-dynamic-cli",
            completion_line="slow-dynamic-cli server --region us-",
            fallback_command="slow-dynamic-cli --resolver-fallback",
            supports_shtab=False,
            shtab_unavailable_reason="not applicable: no dynamic resolver path",
        ),
    ]

    summary: list[dict[str, object]] = []
    for case in cases:
        implementations: dict[str, dict[str, dict[str, float]] | None] = {}
        implementations["argcomplete"] = {
            "spawn_ms": _summary(
                _measure_default_argcomplete_spawn(case, default_scripts[case.cli_name], env)
            ),
            "hot_ms": _summary(
                _measure_default_argcomplete_hot(case, default_scripts[case.cli_name], env)
            ),
        }
        implementations["snapshot"] = {
            "spawn_ms": _summary(
                _measure_registered_spawn(
                    case,
                    activation_scripts[case.cli_name],
                    env,
                    launcher=launchers[case.cli_name],
                )
            ),
            "hot_ms": _summary(
                _measure_registered_hot(
                    case,
                    activation_scripts[case.cli_name],
                    env,
                    launcher=launchers[case.cli_name],
                )
            ),
        }
        if case.supports_shtab:
            implementations["shtab"] = {
                "spawn_ms": _summary(
                    _measure_registered_spawn(
                        case,
                        shtab_scripts[case.cli_name],
                        env,
                    )
                ),
                "hot_ms": _summary(
                    _measure_registered_hot(
                        case,
                        shtab_scripts[case.cli_name],
                        env,
                    )
                ),
            }
        else:
            implementations["shtab"] = None
        summary.append(
            {
                "case": case.name,
                "implementations": implementations,
                "shtab_unavailable_reason": case.shtab_unavailable_reason,
            }
        )

    (RESULTS_DIR / "benchmark-results.json").write_text(json.dumps(summary, indent=2))
    _write_report(summary)
    _render_chart(summary, metric_name="hot_ms", file_name="hot-path-comparison.png")
    _render_chart(summary, metric_name="spawn_ms", file_name="spawned-comparison.png")
    return 0


def _write_launcher(path: Path, python_executable: str, module_name: str) -> Path:
    path.write_text(
        textwrap.dedent(
            f"""\
            #!/usr/bin/env bash
            exec {python_executable!r} -m {module_name!r} "$@"
            """
        )
    )
    path.chmod(0o755)
    return path


def _seed_snapshot(
    *,
    factory: str,
    cli_name: str,
    cache_root: Path,
    fallback_command: str | None = None,
) -> None:
    refresh_from_parser_factory(
        parser_factory=_load_factory(factory),
        cache_root=cache_root,
        cli_name=cli_name,
        distribution_name=cli_name,
        package_version="0.1.0",
        entrypoint=cli_name,
        fallback_command=fallback_command,
        force=True,
    )


def _load_factory(factory: str) -> Any:
    module_name, _, attribute = factory.partition(":")
    module = __import__(module_name, fromlist=[attribute])
    return getattr(module, attribute)


def _write_text(path: Path, content: str) -> Path:
    path.write_text(content)
    return path


def _write_default_completion_script(path: Path, cli_name: str, env: dict[str, str]) -> Path:
    output = subprocess.run(
        ["register-python-argcomplete", cli_name],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout
    path.write_text(output)
    return path


def _write_shtab_completion_script(path: Path, factory: str) -> Path:
    import shtab

    parser = _load_factory(factory)()
    return _write_text(path, shtab.complete(parser, shell="bash"))


def _measure_default_argcomplete_spawn(
    case: BenchmarkCase,
    completion_script: Path,
    env: dict[str, str],
    iterations: int = SPAWN_ITERATIONS,
) -> list[float]:
    command = _default_spawn_command(
        cli_name=case.cli_name,
        completion_script=completion_script,
        completion_line=case.completion_line,
    )
    return [_timed_run(command, env) for _ in range(iterations)]


def _measure_default_argcomplete_hot(
    case: BenchmarkCase,
    completion_script: Path,
    env: dict[str, str],
    iterations: int = HOT_ITERATIONS,
) -> list[float]:
    command = _default_hot_command(
        cli_name=case.cli_name,
        completion_script=completion_script,
        completion_line=case.completion_line,
        iterations=iterations,
    )
    return _timed_lines(command, env)


def _measure_registered_spawn(
    case: BenchmarkCase,
    completion_script: Path,
    env: dict[str, str],
    launcher: Path | None = None,
    iterations: int = SPAWN_ITERATIONS,
) -> list[float]:
    samples: list[float] = []
    for _ in range(iterations):
        if case.invalidate_snapshot and launcher is not None:
            now = time.time()
            os.utime(launcher, (now, now))
        command = _registered_spawn_command(
            cli_name=case.cli_name,
            completion_script=completion_script,
            completion_line=case.completion_line,
        )
        samples.append(_timed_run(command, env))
    return samples


def _measure_registered_hot(
    case: BenchmarkCase,
    completion_script: Path,
    env: dict[str, str],
    launcher: Path | None = None,
    iterations: int = HOT_ITERATIONS,
) -> list[float]:
    if case.invalidate_snapshot and launcher is not None:
        now = time.time()
        os.utime(launcher, (now, now))
    command = _registered_hot_command(
        cli_name=case.cli_name,
        completion_script=completion_script,
        completion_line=case.completion_line,
        iterations=iterations,
    )
    return _timed_lines(command, env)


def _timed_run(command: str, env: dict[str, str]) -> float:
    started = time.perf_counter()
    subprocess.run(
        ["bash", "--noprofile", "--norc", "-lc", command],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return (time.perf_counter() - started) * 1000.0


def _timed_lines(command: str, env: dict[str, str]) -> list[float]:
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-lc", command],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return [float(line.strip()) / 1000.0 for line in result.stdout.splitlines() if line.strip()]


def _words_expr(completion_line: str) -> tuple[str, int]:
    words = completion_line.split()
    return " ".join(repr(word) for word in words), len(words) - 1


def _default_spawn_command(
    *,
    cli_name: str,
    completion_script: Path,
    completion_line: str,
) -> str:
    words_expr, comp_cword = _words_expr(completion_line)
    return textwrap.dedent(
        f"""\
        source {completion_script}
        COMP_LINE={completion_line!r}
        COMP_POINT=${{#COMP_LINE}}
        COMP_CWORD={comp_cword}
        COMP_WORDS=({words_expr})
        _python_argcomplete {cli_name!r}
        """
    )


def _default_hot_command(
    *,
    cli_name: str,
    completion_script: Path,
    completion_line: str,
    iterations: int,
) -> str:
    words_expr, comp_cword = _words_expr(completion_line)
    return textwrap.dedent(
        f"""\
        source {completion_script}
        COMP_LINE={completion_line!r}
        COMP_POINT=${{#COMP_LINE}}
        COMP_CWORD={comp_cword}
        COMP_WORDS=({words_expr})
        _python_argcomplete {cli_name!r} >/dev/null 2>&1 || true
        for ((i=0; i<{iterations}; i++)); do
            start=${{EPOCHREALTIME/./}}
            _python_argcomplete {cli_name!r}
            end=${{EPOCHREALTIME/./}}
            printf '%s\\n' $((10#$end - 10#$start))
        done
        """
    )


def _registered_spawn_command(
    *,
    cli_name: str,
    completion_script: Path,
    completion_line: str,
) -> str:
    words_expr, comp_cword = _words_expr(completion_line)
    return textwrap.dedent(
        f"""\
        source {completion_script}
        completion_spec="$(complete -p {cli_name})"
        completion_func="${{completion_spec#* -F }}"
        completion_func="${{completion_func%% *}}"
        COMP_LINE={completion_line!r}
        COMP_POINT=${{#COMP_LINE}}
        COMP_CWORD={comp_cword}
        COMP_WORDS=({words_expr})
        "$completion_func"
        """
    )


def _registered_hot_command(
    *,
    cli_name: str,
    completion_script: Path,
    completion_line: str,
    iterations: int,
) -> str:
    words_expr, comp_cword = _words_expr(completion_line)
    return textwrap.dedent(
        f"""\
        source {completion_script}
        completion_spec="$(complete -p {cli_name})"
        completion_func="${{completion_spec#* -F }}"
        completion_func="${{completion_func%% *}}"
        COMP_LINE={completion_line!r}
        COMP_POINT=${{#COMP_LINE}}
        COMP_CWORD={comp_cword}
        COMP_WORDS=({words_expr})
        "$completion_func" >/dev/null 2>&1 || true
        completion_spec="$(complete -p {cli_name})"
        completion_func="${{completion_spec#* -F }}"
        completion_func="${{completion_func%% *}}"
        for ((i=0; i<{iterations}; i++)); do
            start=${{EPOCHREALTIME/./}}
            "$completion_func"
            end=${{EPOCHREALTIME/./}}
            printf '%s\\n' $((10#$end - 10#$start))
        done
        """
    )


def _summary(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    return {
        "median": round(statistics.median(ordered), 2),
        "p95": round(_percentile(ordered, 0.95), 2),
        "min": round(min(ordered), 2),
    }


def _percentile(samples: list[float], quantile: float) -> float:
    if not samples:
        msg = "Cannot compute a percentile for an empty sample set."
        raise ValueError(msg)
    if len(samples) == 1:
        return samples[0]
    index = (len(samples) - 1) * quantile
    lower_index = int(index)
    upper_index = min(lower_index + 1, len(samples) - 1)
    fraction = index - lower_index
    return samples[lower_index] + (samples[upper_index] - samples[lower_index]) * fraction


def _write_report(summary: list[dict[str, object]]) -> None:
    lines = [
        "# Benchmark Results",
        "",
        "## Methodology",
        "",
        "Environment:",
        "- macOS 26.3.1",
        "- MacBook Pro (Model Identifier: MacBookPro17,1)",
        "- 8 CPU cores (4 performance + 4 efficiency)",
        "- 16 GB memory",
        "- Python 3.13.12 under `uv`",
        "",
        "Benchmark setup:",
        (
            "- bundled benchmark fixtures simulate import-heavy CLIs by importing "
            "`requests` and sleeping for 200 ms during normal CLI startup"
        ),
        (
            "- `argcomplete` benchmarks use the script generated by "
            "`register-python-argcomplete`"
        ),
        (
            "- `snapshot` benchmarks use the activation snippet emitted by "
            "`acs-refresh print-activation`"
        ),
        (
            "- `shtab` benchmarks use the generated Bash script from "
            "`shtab.complete(..., shell='bash')`"
        ),
        (
            "- spawned-shell timings start a fresh `bash` process for each sample "
            "and source completion code before completing once"
        ),
        (
            "- hot-path timings source once, warm once, and then measure repeated "
            "completions in the same shell session"
        ),
        (
            "- hot-path medians below ~5 ms should be read as directional shell-level "
            "timings, not as universal absolute latency guarantees"
        ),
        (
            "- current sample counts: 5 spawned-shell samples and 15 hot-path samples "
            "per implementation/case"
        ),
        "",
        "## Hot Path",
        "",
        "| Case | Argcomplete | Snapshot | shtab |",
        "| --- | ---: | ---: | ---: |",
    ]
    for item in summary:
        implementations = item["implementations"]
        argcomplete = _median_label(implementations, "argcomplete", "hot_ms")
        snapshot = _median_label(implementations, "snapshot", "hot_ms")
        shtab = _median_label(
            implementations,
            "shtab",
            "hot_ms",
            unavailable_reason=str(item.get("shtab_unavailable_reason", "n/a")),
        )
        lines.append(f"| {item['case']} | {argcomplete} | {snapshot} | {shtab} |")
    lines.extend(
        [
            "",
            "## Spawned Shell",
            "",
            "| Case | Argcomplete | Snapshot | shtab |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for item in summary:
        implementations = item["implementations"]
        argcomplete = _median_label(implementations, "argcomplete", "spawn_ms")
        snapshot = _median_label(implementations, "snapshot", "spawn_ms")
        shtab = _median_label(
            implementations,
            "shtab",
            "spawn_ms",
            unavailable_reason=str(item.get("shtab_unavailable_reason", "n/a")),
        )
        lines.append(f"| {item['case']} | {argcomplete} | {snapshot} | {shtab} |")
    (RESULTS_DIR / "README.md").write_text("\n".join(lines) + "\n")


def _median_label(
    implementations: object,
    implementation: str,
    metric_name: str,
    *,
    unavailable_reason: str = "n/a",
) -> str:
    if not isinstance(implementations, dict):
        return unavailable_reason
    data = implementations.get(implementation)
    if data is None or not isinstance(data, dict):
        return unavailable_reason
    metric = data.get(metric_name)
    if not isinstance(metric, dict):
        return unavailable_reason
    median = metric.get("median")
    if not isinstance(median, int | float):
        return unavailable_reason
    return f"{median:.2f} ms"


def _render_chart(
    summary: list[dict[str, object]],
    *,
    metric_name: str,
    file_name: str,
) -> None:
    import matplotlib.pyplot as plt

    labels = [str(item["case"]) for item in summary]
    argcomplete_values = [
        _median(summary_item, "argcomplete", metric_name) for summary_item in summary
    ]
    snapshot_values = [_median(summary_item, "snapshot", metric_name) for summary_item in summary]
    shtab_values = [_median(summary_item, "shtab", metric_name) for summary_item in summary]

    fig, axis = plt.subplots(figsize=(10.5, 5.0))
    positions = list(range(len(labels)))
    width = 0.24

    axis.bar(
        [position - width for position in positions],
        argcomplete_values,
        width=width,
        color="#b45309",
        label="argcomplete",
    )
    axis.bar(
        positions,
        snapshot_values,
        width=width,
        color="#0f766e",
        label="snapshot",
    )
    axis.bar(
        [position + width for position in positions],
        shtab_values,
        width=width,
        color="#1d4ed8",
        label="shtab",
    )
    axis.set_ylabel("Median completion latency (ms)")
    axis.set_title("Bash completion latency comparison")
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, rotation=10, ha="right")
    axis.legend(frameon=False)
    axis.grid(axis="y", linestyle="--", alpha=0.3)

    for bar_positions, values in (
        ([position - width for position in positions], argcomplete_values),
        (positions, snapshot_values),
        ([position + width for position in positions], shtab_values),
    ):
        for position, value in zip(bar_positions, values, strict=True):
            if value <= 0:
                continue
            axis.text(
                position,
                value + max(1.0, value * 0.02),
                f"{value:.1f}",
                ha="center",
                va="bottom",
                fontsize=9,
            )

    fig.tight_layout()
    fig.savefig(RESULTS_DIR / file_name, dpi=180)


def _median(summary_item: dict[str, object], implementation: str, metric_name: str) -> float:
    implementations = summary_item.get("implementations")
    if not isinstance(implementations, dict):
        return 0.0
    data = implementations.get(implementation)
    if data is None or not isinstance(data, dict):
        return 0.0
    metric = data.get(metric_name)
    if not isinstance(metric, dict):
        return 0.0
    median = metric.get("median")
    if not isinstance(median, int | float):
        return 0.0
    return float(median)


if __name__ == "__main__":
    raise SystemExit(main())
