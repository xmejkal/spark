"""
The words of one host (P1733, #2467): the core speaks to a chat and a terminal, and the `--web` page has neither. The core writes the
page's sentence beside the chat's as a sibling key `<key>_on_page`, and a host that is a page calls `on_page` once on its answer.
It chooses no words and holds none: it only puts each sibling in the place of its key.
"""

PAGE_SUFFIX = "_on_page"


def on_page(value):
    """`value` (a JSON value) with, in each dict, every key that has a `<key>_on_page` sibling taking the sibling's value, and the sibling
    gone; a sibling with no key becomes the key. It walks lists and dicts, returns any other value as it is, and changes none it was given."""
    if isinstance(value, list):
        return [on_page(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {key[:-len(PAGE_SUFFIX)] if key.endswith(PAGE_SUFFIX) else key:
            on_page(value[key + PAGE_SUFFIX] if key + PAGE_SUFFIX in value else item) for key, item in value.items()
            if not (key.endswith(PAGE_SUFFIX) and key[:-len(PAGE_SUFFIX)] in value)}
