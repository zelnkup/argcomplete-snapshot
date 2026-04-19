# Contributing

## Local setup

Install development tools:

```bash
uv sync
```

Install benchmark and docs tools as needed:

```bash
uv sync --group bench --group docs
```

## Checks

Run the standard project checks:

```bash
make check
```

Run the documentation build:

```bash
make docs
```

## Benchmarks

Run benchmark comparisons locally with:

```bash
make benchmark
```

## Release-related workflows

- `publish.yaml` builds and publishes tagged releases to PyPI
- `pypi-smoke.yaml` installs the published release from PyPI and runs a smoke test
- `docs.yaml` builds the documentation on pull requests and deploys it from `main`

## Documentation style

- keep examples runnable
- prefer explicit commands over hand-wavy setup text
- document fallback behavior only when it reflects current implementation
