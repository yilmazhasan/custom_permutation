# Agent guide

Python library and CLI that generates permutations of a list, with constraints on
which items may appear at each index.

## Setup

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Commands

- Test: `pytest`
- Benchmark: `python benchmarks/run_benchmark.py` (see `benchmarks/README.md`)
- Run the CLI: `custom_permutation --items a,b,c,d -i a,1 -x c,2`

## Layout

- `src/custom_permutation/core.py`: `generate`, the entry point behind the API and CLI
- `src/custom_permutation/lib.py`: parses constraints into per-slot options
- `src/custom_permutation/scripts.py`: the search that yields permutations
- `src/custom_permutation/cli.py`: the Typer CLI
- `tests/test_regressions.py`: bug regressions and brute-force comparison tests

## Rules

- The package supports Python 3.9 and later.
- Keep the output order stable: results follow each slot's options, with the last
  slot changing fastest. Each distinct permutation appears exactly once.
- After changing the generation code, run the benchmark. It must not report `WRONG`,
  `ERROR` or `OK, ORDER CHANGED`.
- `lib.py`'s `increment_by_custom_base`, `freq_in_range` and `get_list_from_ids_mapping`
  are deprecated and unused by the package. Don't build on them.

## Releasing

1. Update the version in `src/custom_permutation/__init__.py`. The README badge reads it from PyPI.
2. Push to `main`, then push a tag with the bare version, such as `1.1.0`.

Pushing a tag publishes to PyPI through `.github/workflows/publish-to-pypi.yaml`.
Every push also publishes to TestPyPI, skipping versions that already exist.
