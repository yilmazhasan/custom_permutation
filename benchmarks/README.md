# Benchmarks

Measures `CustomPermutation.generate` across unconstrained, duplicate, constrained
and infeasible inputs. It uses only the standard library, but needs the project's
requirements installed because the package imports `typer`.

```sh
python benchmarks/run_benchmark.py
```

This runs every scenario, prints a report, saves it to `results/latest.json`
(ignored by git) and compares it to `results/baseline.json`.

## Reading the report

| Status    | Meaning                                                    |
| --------- | ---------------------------------------------------------- |
| `OK`      | Correct number of permutations, with no repeats            |
| `WRONG`   | Wrong count or repeated results                            |
| `TIMEOUT` | Didn't finish within `--timeout`, which only means slow    |
| `ERROR`   | The scenario crashed                                       |

The exit code is 1 on `WRONG` or `ERROR`, so the script can be used as a check.

The comparison shows `OK, ORDER CHANGED` if the results are correct but a hash of
the output differs from the earlier run. Output order is meant to stay stable.

`median` is measured over up to `--repeats` runs, within a time budget. Results
under about a millisecond are noisy, so don't read much into small changes there.

## Useful options

```sh
python benchmarks/run_benchmark.py --list              # list the scenarios
python benchmarks/run_benchmark.py --only unconstrained  # run matching scenarios
python benchmarks/run_benchmark.py --timeout 10        # allow less time per scenario
python benchmarks/run_benchmark.py --diff OLD.json NEW.json  # compare saved runs
```

## The baseline

`results/baseline.json` was recorded from commit `c502aaf`, before the bug fixes and
the search rewrite. Its timings are only comparable on the machine that recorded
them. To record it on your own machine, benchmark that commit from a worktree:

```sh
git worktree add ../custom_permutation_base c502aaf
python benchmarks/run_benchmark.py --src ../custom_permutation_base/src \
    --label baseline --output benchmarks/results/baseline.json --no-compare
git worktree remove ../custom_permutation_base
```

That run exits with 1 because the old code gets two scenarios wrong.
