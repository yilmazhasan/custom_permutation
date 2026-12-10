# Custom Permutation

[![PyPI version](https://img.shields.io/pypi/v/custom_permutation)](https://pypi.org/project/custom_permutation/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)](https://pypi.org/project/custom_permutation/)
[![Tests](https://github.com/yilmazhasan/custom_permutation/actions/workflows/test-app.yaml/badge.svg)](https://github.com/yilmazhasan/custom_permutation/actions/workflows/test-app.yaml)
[![License: MIT](https://img.shields.io/pypi/l/custom_permutation)](https://github.com/yilmazhasan/custom_permutation/blob/main/LICENCE)

Generate permutations of a list while controlling which items may appear at each position. Use it from Python or the command line.

- **Constrain any position:** require or forbid items at specific indexes.
- **Handle repeated items:** each distinct permutation appears exactly once.
- **Stay fast on tight constraints:** the search skips prefixes that can't lead to a result.

## Contents

- [Installation](#installation)
- [Quick start](#quick-start)
- [How constraints work](#how-constraints-work)
- [CLI reference](#cli-reference)
- [Python reference](#python-reference)
- [Performance](#performance)
- [Development](#development)
- [Roadmap](#roadmap)

## Installation

```sh
pip install custom_permutation
```

Requires Python 3.9 or later.

## Quick start

Put `a` at index 1 and keep `c` away from index 2.

**Python:**

```py
from custom_permutation import CustomPermutation

CustomPermutation.generate(
    items=["a", "b", "c", "d"],
    includes=["a,1"],
    excludes=["c,2"],
)
```

```py
[
    ['b', 'a', 'd', 'c'],
    ['c', 'a', 'b', 'd'],
    ['c', 'a', 'd', 'b'],
    ['d', 'a', 'b', 'c'],
]
```

**Command line:**

```sh
custom_permutation --items a,b,c,d -i a,1 -x c,2
```

```text
['b', 'a', 'd', 'c']
['c', 'a', 'b', 'd']
['c', 'a', 'd', 'b']
['d', 'a', 'b', 'c']
```

## How constraints work

A constraint has the form `item,index`, and indexes start at 0. In Python, it can also be an `(item, index)` tuple.

| Constraint | Flag | Meaning |
| ---------- | ---- | ------- |
| Include | `-i a,0` | Index `0` may only hold the included items |
| Exclude | `-x c,1` | Index `1` may not hold `c` |

Constraints first narrow down the options for each index. The search then finds every way to use each item exactly as many times as it appears in the list.

```mermaid
flowchart LR
    A["Items and constraints"] --> B["Options for each index"]
    B --> C["Search"]
    C --> D["Permutations"]
```

### Worked example

```sh
custom_permutation --items a,b,c,d -i a,0 -x c,1 -x a,2
```

| Index | Constraint | Allowed items |
| ----: | ---------- | ------------- |
| 0 | `a` is required | `a` |
| 1 | `c` is forbidden | `a`, `b`, `d` |
| 2 | `a` is forbidden | `b`, `c`, `d` |
| 3 | None | `a`, `b`, `c`, `d` |

Using each item once, that leaves four permutations:

```text
['a', 'b', 'c', 'd']
['a', 'b', 'd', 'c']
['a', 'd', 'b', 'c']
['a', 'd', 'c', 'b']
```

### Rules

<details>
<summary><strong>Several includes on one index</strong></summary>

They mean "any of these". Here, index 0 can hold `a` or `b`:

```py
CustomPermutation.generate(["a", "b", "c"], includes=["a,0", "b,0"])
# [['a', 'b', 'c'], ['a', 'c', 'b'], ['b', 'a', 'c'], ['b', 'c', 'a']]
```

</details>

<details>
<summary><strong>Includes and excludes on the same index</strong></summary>

Excludes are applied last, so they win. A contradiction gives no results rather than an error:

```py
CustomPermutation.generate(["a", "b"], includes=["a,0"], excludes=["a,0"])
# []
```

</details>

<details>
<summary><strong>Repeated items</strong></summary>

Each distinct permutation appears once, and an exclude applies to every copy of the item:

```py
CustomPermutation.generate(["a", "a", "b"])
# [['a', 'a', 'b'], ['a', 'b', 'a'], ['b', 'a', 'a']]

CustomPermutation.generate(["a", "a", "b"], excludes=["a,0"])
# [['b', 'a', 'a']]
```

</details>

<details>
<summary><strong>Negative indexes</strong></summary>

They count from the end, as in Python lists, so `a,-1` is the last index:

```py
CustomPermutation.generate(["a", "b", "c"], includes=["a,-1"])
# [['b', 'c', 'a'], ['c', 'b', 'a']]
```

</details>

<details>
<summary><strong>Items that contain the separator</strong></summary>

A constraint is split at its last separator, so items can contain commas when you pass them as a list:

```py
CustomPermutation.generate(["x,y", "z"], includes=["x,y,0"])
# [['x,y', 'z']]
```

</details>

> [!NOTE]
> Results are ordered by each index's options, with the last index changing fastest. Without includes, the options follow the order of your items. An include replaces an index's options with the included items, in the order you listed them.

## CLI reference

```sh
custom_permutation --items ITEMS [-i ITEM,INDEX]... [-x ITEM,INDEX]... [-o FILE]
```

| Option | Aliases | Description |
| ------ | ------- | ----------- |
| `--items` | | Comma-separated items. Required. |
| `--include` | `-i`, `-ix`, `-inc` | Include constraint. Can be repeated. |
| `--exclude` | `-x`, `-ex`, `-exc` | Exclude constraint. Can be repeated. |
| `--out` | `-o` | Write the results to this file instead of printing them. |

With `--out`, each permutation is written as a comma-separated line:

```sh
custom_permutation --items a,b,c -i a,0 -o output.txt
```

```text
a,b,c
a,c,b
```

Invalid input, such as an unknown item or an out-of-range index, prints an error and exits with code `2`.

## Python reference

```py
CustomPermutation.generate(items, includes=None, excludes=None, separator=",")
```

| Parameter | Type | Description |
| --------- | ---- | ----------- |
| `items` | `list` or `str` | The items. A string is split on `separator`. |
| `includes` | `list[str \| tuple]` | Include constraints, such as `"a,1"` or `("a", 1)`. |
| `excludes` | `list[str \| tuple]` | Exclude constraints, such as `"c,2"` or `("c", 2)`. |
| `separator` | `str` | Separates the item from the index, and the items in a string. |

It returns a list of permutations, each one a list. If no permutation satisfies the constraints, the list is empty.

```py
CustomPermutation.generate("a;b;c", includes=["a;0"], excludes=["b;1"], separator=";")
# [['a', 'c', 'b']]
```

| Exception | Raised when |
| --------- | ----------- |
| `ValueError` | A constraint is malformed or names an unknown item |
| `IndexError` | A constraint's index is out of range |

> [!IMPORTANT]
> String constraints are matched as text, so they only work with string items. For anything else, use tuples:
>
> ```py
> CustomPermutation.generate([1, 2, 3], includes=[(1, 0)], excludes=[(2, 1)])
> # [[1, 3, 2]]
> ```

> [!CAUTION]
> `generate` holds every result in memory, and the count grows factorially: 12 distinct unconstrained items produce about 479 million permutations. Add constraints or use fewer items if you're approaching that scale.

## Performance

The search only extends a prefix if the remaining indexes can still be filled, so it doesn't spend time on dead ends. An impossible set of constraints returns almost immediately.

<details>
<summary><strong>Benchmark results: 1.0.8 compared to 1.1.0</strong></summary>

Measured on one machine with Python 3.12.7. Each scenario had a 60-second limit, and `>60 s` means 1.0.8 didn't finish in that time.

| Scenario | 1.0.8 | 1.1.0 | Speedup |
| -------- | ----: | ----: | ------: |
| 8 distinct items, no constraints | 39.56 s | 9.42 ms | 4,197x |
| 9 distinct items, no constraints | >60 s | 104.68 ms | at least 573x |
| 12 items with repeats (`aaaabbbbcccc`) | >60 s | 80.74 ms | at least 743x |
| 7 items, none in its original position | 620.48 ms | 4.38 ms | 142x |
| 9 items, 3 positions pinned | 1.38 s | 2.52 ms | 547x |
| 16 items, 3 options per position | >60 s | 10.07 ms | at least 5,958x |
| 10 items, impossible constraints | >60 s | 55 µs | at least 1,000,000x |

Run it yourself with `python benchmarks/run_benchmark.py`. See the [benchmark guide](https://github.com/yilmazhasan/custom_permutation/blob/main/benchmarks/README.md) for details.

</details>

## Development

```sh
git clone https://github.com/yilmazhasan/custom_permutation.git
cd custom_permutation
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

| Task | Command |
| ---- | ------- |
| Run the tests | `pytest` |
| Run the benchmark | `python benchmarks/run_benchmark.py` |
| Try the CLI | `custom_permutation --items a,b,c,d -i a,0 -x c,1 -x a,2` |

## Roadmap

- [ ] Support anchored elements, such as multiple includes at a time
- [ ] Remove the helpers in `lib.py` that the package no longer uses

## License

[MIT](https://github.com/yilmazhasan/custom_permutation/blob/main/LICENCE)
