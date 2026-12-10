import random
from collections import Counter
from itertools import product

import pytest
from typer.testing import CliRunner

from custom_permutation import CustomPermutation
from custom_permutation.cli import app
from custom_permutation.lib import get_options
from custom_permutation.scripts import custom_permutate_by_options

generate = CustomPermutation.generate


def expected_permutations(items, options):
    """Brute-force definition of the correct output, including its order."""
    needed = Counter(items)
    distinct_options = [list(dict.fromkeys(option)) for option in options]
    return [list(c) for c in product(*distinct_options) if Counter(c) == needed]


@pytest.mark.parametrize("seed", range(400))
def test_matches_brute_force_on_random_options(seed):
    rng = random.Random(seed)
    items = [rng.choice("abcde") for _ in range(rng.randint(1, 6))]
    alphabet = list(dict.fromkeys(items))
    options = [
        rng.sample(alphabet, rng.randint(0 if rng.random() < 0.1 else 1, len(alphabet)))
        for _ in items
    ]

    assert list(custom_permutate_by_options(items, options)) == expected_permutations(items, options)


@pytest.mark.parametrize("seed", range(200))
def test_matches_brute_force_on_random_constraints(seed):
    rng = random.Random(1000 + seed)
    items = [rng.choice("abcde") for _ in range(rng.randint(1, 6))]
    alphabet = list(dict.fromkeys(items))
    constraint = lambda: f"{rng.choice(alphabet)},{rng.randrange(len(items))}"
    includes = [constraint() for _ in range(rng.randint(0, 2))]
    excludes = [constraint() for _ in range(rng.randint(0, 3))]

    results = generate(items, includes, excludes)

    assert results == expected_permutations(items, get_options(items, includes, excludes))
    for constraint_text in excludes:
        item, index = constraint_text.split(",")
        assert all(r[int(index)] != item for r in results)
    for index in {int(c.split(",")[1]) for c in includes}:
        allowed = {c.split(",")[0] for c in includes if int(c.split(",")[1]) == index}
        assert all(r[index] in allowed for r in results)


@pytest.mark.parametrize("seed", range(300))
def test_no_copies_lost_when_slots_share_tight_options(seed):
    # Few distinct options per slot force the search to repair its assignment.
    rng = random.Random(5000 + seed)
    items = list("abcdefg"[:rng.randint(2, 7)])
    if rng.random() < 0.5:
        items[-1] = items[0]
    alphabet = list(dict.fromkeys(items))
    options = [rng.sample(alphabet, min(len(alphabet), rng.randint(1, 3))) for _ in items]

    assert list(custom_permutate_by_options(items, options)) == expected_permutations(items, options)


def test_large_inputs_with_few_results_finish():
    # Searching these without pruning dead ends would effectively never finish.
    items = [chr(ord("a") + i) for i in range(26)]
    assert generate(items, includes=["a,24", "a,25"]) == []
    assert generate(items, includes=[f"{item},{25 - i}" for i, item in enumerate(items)]) == [items[::-1]]
    band = [f"{items[j]},{i}" for i in range(26) for j in range(26) if (j - i) % 26 >= 2]
    assert len(generate(items, excludes=band)) == 2


def test_first_candidate_is_not_dropped():
    assert generate(["a"]) == [["a"]]
    assert generate(["a", "a"]) == [["a", "a"]]
    assert generate(["a", "b"], includes=["a,0", "b,1"]) == [["a", "b"]]
    assert list(custom_permutate_by_options(["a", "b"], [["a", "b"], ["b", "a"]])) == [["a", "b"], ["b", "a"]]


def test_duplicate_items_yield_each_permutation_once():
    assert generate(["a", "a", "b"]) == [["a", "a", "b"], ["a", "b", "a"], ["b", "a", "a"]]


def test_exclude_applies_to_every_copy_of_a_duplicate_item():
    assert generate(["a", "a", "b"], excludes=["a,0"]) == [["b", "a", "a"]]


def test_repeated_constraints_are_idempotent():
    assert generate(["a", "b"], includes=["a,0", "a,0"]) == [["a", "b"]]
    assert generate(["a", "b"], excludes=["a,0", "a,0"]) == [["b", "a"]]


def test_exclude_applies_to_a_slot_with_includes():
    assert generate(["a", "b", "c"], ["a,0", "b,0"], ["a,0"]) == [["b", "a", "c"], ["b", "c", "a"]]
    assert generate(["a", "b"], ["a,0"], ["a,0"]) == []


def test_negative_index_is_the_same_slot_as_its_positive_form():
    assert generate(["a", "b", "c"], includes=["a,-1"]) == generate(["a", "b", "c"], includes=["a,2"])
    assert generate(["a", "b", "c"], includes=["a,-1", "b,0"], excludes=["a,2"]) == []


def test_empty_input_has_one_empty_permutation():
    assert generate([]) == [[]]
    assert generate("") == [[]]


def test_items_of_mixed_types():
    assert generate([1, "a"]) == [[1, "a"], ["a", 1]]


def test_slot_with_no_options_has_no_results():
    assert generate(["a", "b"], excludes=["a,0", "b,0"]) == []


@pytest.mark.parametrize("kwargs, error", [
    (dict(includes=["z,0"]), ValueError),
    (dict(excludes=["z,0"]), ValueError),
    (dict(includes=["a"]), ValueError),
    (dict(excludes=["a,x"]), ValueError),
    (dict(includes=["a,5"]), IndexError),
    (dict(excludes=["a,5"]), IndexError),
    (dict(includes=["a,-9"]), IndexError),
])
def test_invalid_constraints_raise_clear_errors(kwargs, error):
    with pytest.raises(error, match="Invalid constraint"):
        generate(["a", "b"], **kwargs)


def test_tuple_constraints_match_string_constraints():
    items = ["a", "b", "c", "d"]
    assert generate(items, includes=[("a", 1)], excludes=[("c", 2)]) == generate(items, ["a,1"], ["c,2"])
    assert generate(items, includes=[("a", 1), "b,0"]) == generate(items, includes=["a,1", "b,0"])
    assert generate(items, includes=[("a", -1)]) == generate(items, includes=["a,3"])


def test_tuple_constraints_support_non_string_items():
    assert generate([1, 2, 3], includes=[(1, 0)], excludes=[(2, 1)]) == [[1, 3, 2]]
    assert generate([None, "a"], includes=[(None, 1)]) == [["a", None]]


def test_tuple_constraints_do_not_need_the_separator():
    assert generate(["x,y", "z"], includes=[("x,y", 0)]) == [["x,y", "z"]]


@pytest.mark.parametrize("constraint, error", [
    (("z", 0), ValueError),
    (("a",), ValueError),
    (("a", 0, 1), ValueError),
    (("a", "0"), ValueError),
    (("a", True), ValueError),
    (("a", 1.0), ValueError),
    (("a", 5), IndexError),
    (5, ValueError),
    (None, ValueError),
])
def test_invalid_tuple_constraints_raise_clear_errors(constraint, error):
    with pytest.raises(error, match="Invalid constraint"):
        generate(["a", "b"], includes=[constraint])


def test_string_constraints_stay_text_only():
    with pytest.raises(ValueError, match="not one of the items"):
        generate([1, 2], includes=["1,0"])


@pytest.mark.parametrize("options", [[["a", "b"]], [["a"], ["b"], ["a"]], [["z"], ["a"]]])
def test_invalid_predefined_options_raise_value_error(options):
    with pytest.raises(ValueError):
        list(custom_permutate_by_options(["a", "b"], options))


def test_cli_prints_permutations():
    result = CliRunner().invoke(app, ["--items", "a,b,c,d", "-i", "a,1", "-x", "c,2"])
    assert result.exit_code == 0
    assert result.output.splitlines() == [
        "['b', 'a', 'd', 'c']", "['c', 'a', 'b', 'd']", "['c', 'a', 'd', 'b']", "['d', 'a', 'b', 'c']"]


def test_cli_writes_to_file(tmp_path):
    out = tmp_path / "out.txt"
    result = CliRunner().invoke(app, ["--items", "a,b", "--out", str(out)])
    assert result.exit_code == 0
    assert out.read_text() == "a,b\nb,a"


@pytest.mark.parametrize("args", [[], ["--items", "a,b", "-i", "z,0"], ["--items", "a,b", "-x", "a,9"]])
def test_cli_reports_bad_input_as_a_usage_error(args):
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2
