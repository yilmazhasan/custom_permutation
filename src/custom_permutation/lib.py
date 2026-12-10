# helpers from custom lib
from typing import List

# Check if the number items freq is a subset of needed freq


def freq_in_range(the_new_freq, the_freq):
    for k, v in the_new_freq.items():
        if k == -1:
            continue

        if k not in the_freq or the_new_freq[k] > the_freq[k]:
            return False
    return True

# Get the item list from the ids mapping


def get_list_from_ids_mapping(the_next, the_items_by_id):
    return [the_items_by_id[id] for id in the_next]

# Incremenet a number based on a specific custom base


def increment_by_custom_base(the_input_number, the_base_limit):
    the_number = the_input_number[:]
    carry = 1  # initialize by 1 initially to increment by one

    for i in range(len(the_number)-1, -1, -1):
        if the_number[i] + carry < the_base_limit[i]:
            the_number[i] += carry
            break
        else:
            the_number[i] = the_number[i] + carry - the_base_limit[i]

    return the_number

# Initiate the options based on the items


def initiate_options(items):
    # A repeated item is still one choice for a slot: the item frequencies, not
    # the options, decide how many times it may appear.
    distinct_items = list(dict.fromkeys(items))

    return [distinct_items[:] for _ in items]

# Remove an item from the options previously created


def remove_from_options(options, item, option_index):
    options[option_index] = [option for option in options[option_index] if option != item]

# Set the items as the options at a specific index


def set_as_options(options: List[List[str]], items: List, option_index):
    if option_index >= len(options):
        raise IndexError(
            f"option_index {option_index} is out of range for options of length {len(options)}")

    options[option_index] = items

# Parse an "item<separator>index" string or (item, index) tuple into a known item and a non-negative index


def parse_constraint(constraint, items, separator=","):
    if isinstance(constraint, tuple):
        if len(constraint) != 2:
            raise ValueError(f"Invalid constraint {constraint!r}: expected (item, index)")

        item, index = constraint
        if not isinstance(index, int) or isinstance(index, bool):
            raise ValueError(f"Invalid constraint {constraint!r}: index {index!r} is not an integer")
    else:
        parts = constraint.rsplit(separator, 1) if isinstance(constraint, str) else []
        if len(parts) != 2:
            raise ValueError(f"Invalid constraint {constraint!r}: expected 'item{separator}index' or (item, index)")

        item, raw_index = parts
        try:
            index = int(raw_index)
        except ValueError:
            raise ValueError(f"Invalid constraint {constraint!r}: index {raw_index!r} is not an integer") from None

    if item not in items:
        raise ValueError(f"Invalid constraint {constraint!r}: {item!r} is not one of the items")

    slot_count = len(items)
    if not -slot_count <= index < slot_count:
        raise IndexError(f"Invalid constraint {constraint!r}: index is out of range for {slot_count} items")

    return item, index % slot_count

# Get options by cli arguments


def get_options(items, includes, excludes, separator=","):
    options = initiate_options(items)

    included_by_index = {}
    for include in includes:
        item, idx = parse_constraint(include, items, separator)
        included_by_index.setdefault(idx, []).append(item)

    for idx, included in included_by_index.items():
        set_as_options(options, list(dict.fromkeys(included)), idx)

    # Excludes come last so they also apply to a slot that has includes.
    for exclude in excludes:
        item, idx = parse_constraint(exclude, items, separator)
        remove_from_options(options, item, idx)

    return options
