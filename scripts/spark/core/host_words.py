"""
The words of one host (P1733, #2467): the core speaks to a chat and a terminal, and the `--web` page has neither. The core writes the
page's sentence beside the chat's as a sibling key `<key>_on_page`, and a host that is a page calls `on_page` once on its answer.
It chooses no words and holds none: it only puts each sibling in the place of its key. Only a sibling whose value is a string counts,
so a data key that happens to end in `_on_page` (a need's id) is left as it is.
"""

PAGE_SUFFIX = "_on_page"


def on_page(value):
    """`value` (a JSON value) with, in each dict, every key that has a string `<key>_on_page` sibling taking the sibling's value, and the sibling
    gone; a string sibling with no key becomes the key. It walks lists and dicts, returns any other value as it is, and changes none it was given."""
    if isinstance(value, list):
        return [on_page(item) for item in value]
    if not isinstance(value, dict):
        return value
    size = len(PAGE_SUFFIX)
    siblings = {key for key, item in value.items() if key.endswith(PAGE_SUFFIX) and isinstance(item, str)}
    found = {}
    for key, item in value.items():
        if key in siblings:
            found[key[:-size]] = item  # the page's sentence takes the key's place, and its position when the key came first
        elif key + PAGE_SUFFIX not in siblings:
            found[key] = on_page(item)
    return found
