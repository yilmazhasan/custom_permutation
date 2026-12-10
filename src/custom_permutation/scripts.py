import math
from collections import Counter
from .lib import get_list_from_ids_mapping, increment_by_custom_base, freq_in_range

# To permutate the list with some custom options, such as we don't want `c` to be at first option.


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
    items_by_id = {i: v for i, v in enumerate(item_set)}

    # Create a list of ids for the each distinct item
    id_list = list(ids_by_item.values())

    item_id_list = [ids_by_item[item] for item in item_list]

    # The actual frequency by id needed for the result
    needed_freq_by_id = Counter(item_id_list)

    if item_options:
        if len(item_options) != slot_count:
            raise ValueError(f"Expected options for {slot_count} slots, got {len(item_options)}")
        unknown = [item for option in item_options for item in option if item not in ids_by_item]
        if unknown:
            raise ValueError(f"Options contain unknown items: {unknown!r}")
        # A choice repeated within a slot would yield the same permutation twice
        the_choices = [[ids_by_item[item] for item in dict.fromkeys(option)] for option in item_options]
    else:
        the_choices = [id_list[:] for _ in range(slot_count)]

    # The base for the position that should be limited
    item_bases = [len(the_choices[i]) for i in range(slot_count)]

    iter_count = math.prod(item_bases)

    current = [0] * slot_count

    for _ in range(iter_count):
        next_ids = [the_choices[j][current[j]] for j in range(len(the_choices))]
        current_ctr = Counter(next_ids)
        if freq_in_range(current_ctr, needed_freq_by_id):
            next_item_list = get_list_from_ids_mapping(next_ids, items_by_id)
            yield next_item_list
        current = increment_by_custom_base(current, item_bases)
