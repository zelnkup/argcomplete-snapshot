from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .spec import Snapshot


@dataclass(slots=True, frozen=True)
class CachePaths:
    root: Path
    snapshot: Path
    completion: Path
    stamp: Path


def cache_paths_for(cache_root: Path, cli_name: str) -> CachePaths:
    root = cache_root / "argcomplete-snapshot" / cli_name
    return CachePaths(
        root=root,
        snapshot=root / "snapshot-v1.json",
        completion=root / "completion-v1.bash",
        stamp=root / "version-stamp",
    )


def write_snapshot_artifacts(
    paths: CachePaths,
    *,
    snapshot: Snapshot,
    bash_script: str,
) -> None:
    paths.root.mkdir(parents=True, exist_ok=True)
    snapshot_json = json.dumps(snapshot.to_dict(), indent=2, sort_keys=True) + os.linesep
    _atomic_write(paths.snapshot, snapshot_json)
    _atomic_write(paths.completion, bash_script)
    _atomic_write(paths.stamp, _stamp_contents(snapshot))


def needs_refresh(paths: CachePaths, *, package_version: str, fingerprint: str) -> bool:
    if not paths.snapshot.exists() or not paths.completion.exists() or not paths.stamp.exists():
        return True
    stamp = read_stamp(paths.stamp)
    return (
        stamp.get("schema") != "1"
        or stamp.get("package_version") != package_version
        or stamp.get("fingerprint") != fingerprint
    )


def read_snapshot(paths: CachePaths) -> Snapshot:
    return Snapshot.from_dict(json.loads(paths.snapshot.read_text()))


def read_stamp(path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line or "=" not in line:
            continue
        key, value = line.split("=", 1)
        parsed[key] = _unquote_stamp_value(value)
    return parsed


def _atomic_write(path: Path, content: str) -> None:
    temp_path = path.with_name(f"{path.name}.tmp")
    temp_path.write_text(content)
    temp_path.replace(path)


def _stamp_contents(snapshot: Snapshot) -> str:
    runtime_signature = (
        f"{snapshot.runtime.executable_path}|"
        f"{snapshot.runtime.executable_mtime}|"
        f"{snapshot.runtime.executable_size}"
    )
    return (
        os.linesep.join(
            [
                "schema=1",
                f"distribution={_quote_stamp_value(snapshot.distribution)}",
                f"entrypoint={_quote_stamp_value(snapshot.entrypoint)}",
                f"package_version={_quote_stamp_value(snapshot.package_version)}",
                f"fingerprint={_quote_stamp_value(snapshot.fingerprint)}",
                f"runtime_signature={_quote_stamp_value(runtime_signature)}",
            ]
        )
        + os.linesep
    )


def _quote_stamp_value(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def _unquote_stamp_value(value: str) -> str:
    if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
        return value[1:-1].replace("'\"'\"'", "'")
    return value
