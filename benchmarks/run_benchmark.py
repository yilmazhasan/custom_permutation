#!/usr/bin/env python
"""Benchmark custom_permutation's generation and report the results.

    python benchmarks/run_benchmark.py                 # run, report, compare to baseline
    python benchmarks/run_benchmark.py --only derange  # run matching scenarios only
    python benchmarks/run_benchmark.py --diff A B      # compare two saved result files

See benchmarks/README.md for details.
"""
import argparse
import hashlib
import json
import multiprocessing as mp
import os
import platform
import statistics
import string
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
DEFAULT_SRC = REPO_ROOT / "src"
DEFAULT_BASELINE = BENCH_DIR / "results" / "baseline.json"
DEFAULT_OUTPUT = BENCH_DIR / "results" / "latest.json"

# A repeat is only started while the scenario has used less than this much time.
REPEAT_BUDGET_SECONDS = 2.0


def letters(n):
    return list(string.ascii_letters[:n])


def derangement_excludes(items):
    """Forbid every item from its own position."""
    return [f"{item},{i}" for i, item in enumerate(items)]


def band_excludes(items, width):
    """Allow slot i only the `width` items starting at i (wrapping around)."""
    n = len(items)
    return [
        f"{items[j]},{i}"
        for i in range(n)
        for j in range(n)
        if (j - i) % n >= width
    ]


def build_scenarios():
    """name -> (generate() kwargs, correct number of permutations).

    The expected counts are known independently of this package (factorials,
    multinomials, derangement numbers, circulant permanents), so the benchmark
    also catches an implementation that is fast but wrong.
    """
    return {
        "readme_example": (
            dict(items=letters(4), includes=["a,1"], excludes=["c,2"]), 4),
        "first_candidate_valid_n6": (
            dict(items=letters(6), includes=[f"{c},{i}" for i, c in enumerate(letters(6))]), 1),
        "unconstrained_n7": (dict(items=letters(7)), 5040),
        "unconstrained_n8": (dict(items=letters(8)), 40320),
        "unconstrained_n9": (dict(items=letters(9)), 362880),
        "duplicates_n7": (dict(items=list("aaabbcc")), 210),
        "duplicates_n12": (dict(items=list("aaaabbbbcccc")), 34650),
        "derangements_n7": (
            dict(items=letters(7), excludes=derangement_excludes(letters(7))), 1854),
        "pinned_3_of_n9": (
            dict(items=letters(9), includes=["a,0", "b,4", "c,8"]), 720),
        "last_slot_pinned_n9": (dict(items=letters(9), includes=["a,8"]), 40320),
        "band_width_2_n12": (
            dict(items=letters(12), excludes=band_excludes(letters(12), 2)), 2),
        "band_width_3_n16": (
            dict(items=letters(16), excludes=band_excludes(letters(16), 3)), 2209),
        "infeasible_n10": (
            dict(items=letters(10), includes=["a,8", "a,9"]), 0),
    }


def _worker(conn, src, name, repeats):
    """Runs in a child process so a slow scenario can be killed at the timeout."""
    sys.path.insert(0, src)
    from custom_permutation import CustomPermutation

    kwargs = build_scenarios()[name][0]
    started = time.perf_counter()
    for _ in range(repeats):
        t0 = time.perf_counter()
        results = CustomPermutation.generate(**kwargs)
        elapsed = time.perf_counter() - t0
        conn.send({"seconds": elapsed})
        if time.perf_counter() - started > REPEAT_BUDGET_SECONDS:
            break
    digest = hashlib.sha256(repr(results).encode()).hexdigest()[:16]
    unique = len({tuple(r) for r in results})
    conn.send({"done": True, "count": len(results), "unique": unique, "digest": digest})
    conn.close()


def run_scenario(ctx, src, name, expected, repeats, timeout):
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_worker, args=(child, str(src), name, repeats), daemon=True)
    proc.start()
    child.close()

    samples, summary, error = [], None, None
    deadline = time.monotonic() + timeout
    while summary is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not parent.poll(remaining):
            break
        try:
            message = parent.recv()
        except EOFError:
            error = f"worker exited with code {proc.join(5) or proc.exitcode}"
            break
        if message.get("done"):
            summary = message
        else:
            samples.append(message["seconds"])

    timed_out = summary is None and error is None
    if proc.is_alive():
        proc.kill()
    proc.join()

    record = {"name": name, "expected": expected, "repeats": len(samples)}
    if summary is None:
        status = "ERROR" if error else "TIMEOUT"
        record.update(status=status, median_s=None, timeout_s=timeout if timed_out else None)
        if error:
            record["error"] = error
        return record

    median = statistics.median(samples)
    correct = summary["count"] == expected and summary["unique"] == expected
    record.update(
        status="OK" if correct else "WRONG",
        median_s=median,
        best_s=min(samples),
        count=summary["count"],
        unique=summary["unique"],
        digest=summary["digest"],
    )
    return record


def git_description(src):
    """The commit of the source tree being measured, which --src can point elsewhere."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=src, capture_output=True, text=True).stdout.strip()
    try:
        commit = git("rev-parse", "--short", "HEAD")
        dirty = bool(git("status", "--porcelain", "--", "."))
    except OSError:
        return "unknown"
    return f"{commit}{'+dirty' if dirty else ''}" if commit else "unknown"


def fmt_time(seconds):
    if seconds is None:
        return "-"
    if seconds < 1e-3:
        return f"{seconds * 1e6:.0f} us"
    if seconds < 1:
        return f"{seconds * 1e3:.2f} ms"
    return f"{seconds:.2f} s"


def fmt_table(headers, rows):
    """Render a table; the first column is left-aligned, the others right-aligned."""
    widths = [max(len(str(r[i])) for r in [headers] + rows) for i in range(len(headers))]

    def line(row):
        cells = [str(c).ljust(w) if i == 0 else str(c).rjust(w)
                 for i, (c, w) in enumerate(zip(row, widths))]
        return "  ".join(cells)
    return "\n".join([line(headers), "  ".join("-" * w for w in widths)] + [line(r) for r in rows])


def report(run):
    rows = []
    for r in run["scenarios"]:
        count = r.get("count", "-")
        rate = "-"
        if r["median_s"] and r.get("unique"):
            rate = f"{r['unique'] / r['median_s']:,.0f}"
        rows.append([r["name"], r["status"], count, r["expected"], fmt_time(r["median_s"]), rate])
    print(fmt_table(["scenario", "status", "results", "expected", "median", "results/s"], rows))


def compare(old, new):
    old_by_name = {r["name"]: r for r in old["scenarios"]}
    rows = []
    for r in new["scenarios"]:
        before = old_by_name.get(r["name"])
        if before is None:
            continue
        rows.append(_compare_row(before, r))
    print(f"Comparing {old['meta']['label']} ({old['meta']['git']}) -> "
          f"{new['meta']['label']} ({new['meta']['git']})\n")
    print(fmt_table(["scenario", "before", "after", "speedup", "status"], rows))
    print("\n'>=' means the earlier run hit its timeout, so the speedup is a lower bound.")


def _compare_row(before, after):
    b, a = before["median_s"], after["median_s"]
    if b is not None and a is not None:
        before_text, speedup = fmt_time(b), f"{b / a:,.1f}x"
    elif b is None and a is not None and before.get("timeout_s"):
        before_text = f">{before['timeout_s']:.0f} s"
        speedup = f">={before['timeout_s'] / a:,.0f}x"
    else:
        before_text, speedup = before["status"], "-"
    if before["status"] == after["status"]:
        status = after["status"]
        if status == "OK" and before["digest"] != after["digest"]:
            status = "OK, ORDER CHANGED"
    else:
        status = f"{before['status']} -> {after['status']}"
    return [after["name"], before_text, fmt_time(a) if a is not None else after["status"], speedup, status]


def load(path):
    with open(path) as f:
        return json.load(f)


def parse_args():
    parser = argparse.ArgumentParser(description="Benchmark custom_permutation generation.")
    parser.add_argument("--only", help="run scenarios whose name contains this text")
    parser.add_argument("--list", action="store_true", help="list the scenarios and exit")
    parser.add_argument("--repeats", type=int, default=5, help="max repeats per scenario (default: 5)")
    parser.add_argument("--timeout", type=float, default=60, help="seconds allowed per scenario (default: 60)")
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC, help="source tree to benchmark (default: ./src)")
    parser.add_argument("--label", default="latest", help="name for this run in reports")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="where to save the JSON results")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="results to compare against")
    parser.add_argument("--no-compare", action="store_true", help="skip the baseline comparison")
    parser.add_argument("--diff", nargs=2, type=Path, metavar=("OLD", "NEW"),
                        help="compare two saved result files without running anything")
    return parser.parse_args()


def main():
    args = parse_args()

    if args.diff:
        compare(load(args.diff[0]), load(args.diff[1]))
        return 0

    scenarios = build_scenarios()
    if args.list:
        print("\n".join(scenarios))
        return 0
    if args.only:
        scenarios = {k: v for k, v in scenarios.items() if args.only in k}
        if not scenarios:
            print(f"No scenario matches {args.only!r}; see --list.", file=sys.stderr)
            return 2

    ctx = mp.get_context("spawn")
    records = []
    for name, (_, expected) in scenarios.items():
        print(f"running {name} ...", file=sys.stderr, flush=True)
        records.append(run_scenario(ctx, args.src, name, expected, args.repeats, args.timeout))

    run = {
        "meta": {
            "label": args.label,
            "git": git_description(args.src),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
            "timeout_s": args.timeout,
        },
        "scenarios": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(run, f, indent=2)
        f.write("\n")

    print(f"\nPython {run['meta']['python']}, code at {run['meta']['git']}\n")
    report(run)
    print(f"\nSaved to {args.output}")

    if not args.no_compare and args.baseline.exists() and args.baseline.resolve() != args.output.resolve():
        print()
        compare(load(args.baseline), run)

    # WRONG and ERROR mean a real problem. TIMEOUT only means slow.
    return 1 if any(r["status"] in ("WRONG", "ERROR") for r in records) else 0


if __name__ == "__main__":
    sys.exit(main())
