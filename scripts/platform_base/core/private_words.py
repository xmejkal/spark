"""What a text for people and agents never shows: the name of a secret, and a value that names a person or a secret. The ports, the
settings, the run file, the release record and the status card ask it."""

import re

#: Words that no setting's name may hold: a status is read by agents and shown on cards, so it never carries a secret.
SECRET_WORDS = ("token", "tokens", "secret", "secrets", "password", "passwd", "key", "apikey", "cookie", "authorization",
                "credential", "credentials", "dsn")
#: A setting's value that may name a person or a secret: a path of more than one folder, a home folder, a drive, a file
#: address, a query, or an @ (a sign-in in an address, or a mail address).
PRIVATE_VALUE = re.compile(r"^~|^/[^/\s]+/|^[A-Za-z]:[\\/]|^file:|\?|@")


def secret_like(name):
    """True when the setting's `name` holds a word of SECRET_WORDS as a whole word: `key_variable` does, `monkey` does not."""
    return bool(set(re.split(r"[^a-z0-9]+", name.lower())) & set(SECRET_WORDS))
