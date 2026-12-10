from collections import Counter
from itertools import permutations

# To permutate the list with some custom options, such as we don't want `c` to be at first option.
#
# Permutations are found by a depth-first search over the slots, in the order of
# each slot's options. A plain search can spend exponential time on prefixes that
# can't be completed, so it keeps an `assignment`: one valid way to fill all the
# slots not placed yet. A choice is only taken if the assignment can be repaired
# to include it, which means that every prefix explored leads to a result.


def custom_permutate_by_options(item_list, item_options=None):

    # The total item count
    slot_count = len(item_list)

    # Create the item set to have distinct items, sorted when the items allow it
    item_set = list(dict.fromkeys(item_list))
    try:
        item_set.sort()
    except TypeError:
        pass  # Not comparable, such as [1, 'a']: keep them in the given order

    # Set an id for each distinct item
    ids_by_item = {v: i for i, v in enumerate(item_set)}

    if item_options:
        if len(item_options) != slot_count:
            raise ValueError(f"Expected options for {slot_count} slots, got {len(item_options)}")
        unknown = [item for option in item_options for item in option if item not in ids_by_item]
        if unknown:
            raise ValueError(f"Options contain unknown items: {unknown!r}")
        # A choice repeated within a slot would yield the same permutation twice
        choices = [[ids_by_item[item] for item in dict.fromkeys(option)] for option in item_options]
    else:
        choices = [list(range(len(item_set))) for _ in range(slot_count)]

    if slot_count == 0:
        yield []
        return

    # Distinct items that every slot may hold, in the same order, need no search
    if len(choices[0]) == slot_count == len(item_set) and all(choice == choices[0] for choice in choices):
        yield from map(list, permutations(item_set[item_id] for item_id in choices[0]))
        return

    # The number of copies of each item still to be placed
    remaining = [0] * len(item_set)
    for item, count in Counter(item_list).items():
        remaining[ids_by_item[item]] = count

    assignment = _find_assignment(choices, remaining)
    if assignment is None:
        return

    allowed = [set(choice) for choice in choices]
    last_slot = slot_count - 1
    prefix = [None] * slot_count
    next_choice = [0] * slot_count
    slot = 0

    while slot >= 0:
        # Only one copy is left for the last slot, and the assignment knows it fits
        if slot == last_slot:
            prefix[slot] = assignment[slot]
            yield [item_set[item_id] for item_id in prefix]
            slot -= 1
            continue

        # Coming back up from the next slot: take back this slot's previous choice
        if prefix[slot] is not None:
            remaining[prefix[slot]] += 1
            prefix[slot] = None

        slot_choices = choices[slot]
        for index in range(next_choice[slot], len(slot_choices)):
            item_id = slot_choices[index]
            if remaining[item_id] and (
                    assignment[slot] == item_id
                    or _free_a_copy(item_id, assignment[slot], slot + 1, assignment, choices, allowed, set())):
                assignment[slot] = item_id
                remaining[item_id] -= 1
                prefix[slot] = item_id
                next_choice[slot] = index + 1
                slot += 1
                next_choice[slot] = 0
                prefix[slot] = None
                break
        else:
            slot -= 1


def _free_a_copy(item_id, spare_id, first_slot, assignment, choices, allowed, seen):
    """Move slots >= first_slot off `item_id`, using up the one spare copy of `spare_id`.

    Follows a chain of slots: each moves to an item another slot gives up, and the
    last moves to the spare. Returns False, with nothing changed, if no chain exists.
    """
    seen.add(item_id)
    holders = [slot for slot in range(first_slot, len(assignment)) if assignment[slot] == item_id]

    for slot in holders:
        if spare_id in allowed[slot]:
            assignment[slot] = spare_id
            return True

    for slot in holders:
        for other_id in choices[slot]:
            if other_id not in seen and _free_a_copy(
                    other_id, spare_id, first_slot, assignment, choices, allowed, seen):
                assignment[slot] = other_id
                return True

    return False


def _find_assignment(choices, counts):
    """Return an item id for each slot that uses `counts` exactly, or None if impossible.

    This is bipartite matching (Kuhn's algorithm), where an item has `counts` copies.
    """
    holders = [[] for _ in counts]
    assignment = [None] * len(choices)

    def place(slot, seen):
        for item_id in choices[slot]:
            if item_id in seen:
                continue
            seen.add(item_id)

            if len(holders[item_id]) < counts[item_id]:
                holders[item_id].append(slot)
                assignment[slot] = item_id
                return True

            for position, holder in enumerate(holders[item_id]):
                if place(holder, seen):
                    holders[item_id][position] = slot
                    assignment[slot] = item_id
                    return True
        return False

    for slot in range(len(choices)):
        if not place(slot, set()):
            return None
    return assignment
