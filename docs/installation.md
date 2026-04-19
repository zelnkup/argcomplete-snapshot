# Installation

## Requirements

- Python `3.13+`
- Bash `4+`

`Bash 4+` is required because the generated runtime uses associative arrays.

## Install from PyPI

```bash
pip install argcomplete-snapshot
```

This also works inside a Conda environment if you prefer managing Python with Conda but install Python packages with `pip`.

## Install from a checkout

For local development:

```bash
uv sync
```

For benchmark dependencies:

```bash
uv sync --group bench
```

For documentation tooling:

```bash
uv sync --group docs
```

## Build the docs locally

```bash
make docs
```

Serve them locally with live reload:

```bash
make docs-serve
```

## Build package artifacts

```bash
uv build
```

## Compatibility notes

- The generated completion runtime targets Bash only.
- Dynamic resolvers require an explicit fallback command.
- The package is intentionally optimized for CLIs that already use `argparse`.
