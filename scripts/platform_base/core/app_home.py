"""Where an app's private folder is on this machine: `<APP>_STORE`, else the XDG data folder. The store keeps the
person's data there and the settings read the machine's `.settings.json` there, so both import it from here (and the
store's callers from `platform_base.memory.store`). Stdlib only."""

import os
from pathlib import Path


def expanded(path):
    """`path` with a leading `~` or `~user` as that home folder; a `~user` of no known user stays as it is written."""
    try:
        return Path(path).expanduser()
    except RuntimeError:  # no home folder for that user: the name as it is, never a crash
        return Path(path)


def home_of(app, variable=None, default=None):
    """The store folder of `app`: the variable `<APP>_STORE`, else `$XDG_DATA_HOME/<app>`, else `~/.local/share/<app>`.
    An app that had its own folder before keeps its records in place with its `variable` in place of `<APP>_STORE`, and
    its `default` folder in place of the last two."""
    given = os.environ.get(variable or app.upper().replace("-", "_") + "_STORE")
    if given:
        return expanded(given)
    if default is not None:
        return Path(default)
    return data_home_of(app)


def data_home_of(app):
    """The folder of `app` that no variable names: `$XDG_DATA_HOME/<app>`, else `~/.local/share/<app>`. An app that offers to
    put a store back where none is named (spark's `default_store`) reads it here, whatever `<APP>_STORE` says now."""
    base = Path(os.environ.get("XDG_DATA_HOME") or "")
    return (base if base.is_absolute() else Path.home() / ".local" / "share") / app  # XDG: a relative value is ignored
