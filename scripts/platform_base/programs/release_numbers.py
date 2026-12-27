"""Version numbers compared: a pin against the release installed, and an installed release against the oldest one the app runs. Pure: no file, no process."""


def release(version):
    """A version without its trailing zero parts, so a pin of 5.5 is the 5.5.0 installed, as pip counts it."""
    parts = str(version).split(".")
    while len(parts) > 1 and parts[-1] == "0":
        parts.pop()
    return ".".join(parts)


def release_tuple(version):
    """A version as a tuple to compare: the leading digits of each dotted part, up to the first part that is not all
    digits, and no trailing zeros. So 5.0, 5.0.0, 5.0.0b1, 5.0.dev0 and 5.0.post1 are all (5,). None for no digits.
    In this floor compare a pre-release counts as its release; `release` keeps it."""
    parts = []
    for part in str(version).split("."):
        digits = part[:len(part) - len(part.lstrip("0123456789"))]
        if not digits:
            break
        parts.append(int(digits))
        if digits != part:
            break
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts) or None


def is_older(here, oldest):
    """True when `here` is below `oldest`. False when either is missing or has no digits: that refuses nothing."""
    if not here or not oldest:
        return False
    return None not in (release_tuple(here), release_tuple(oldest)) and release_tuple(here) < release_tuple(oldest)
