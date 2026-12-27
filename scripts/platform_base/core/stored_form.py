"""The two numbers of the form in which an app keeps its data (specs/releases/design.md, section 5). The run file reads them
from `metadata.data`, and a store holds each program to them. Stdlib only.

An app that changed its form names them in its own code and gives them to `memory.store.store_for`, so an installed copy, which has
no `run.json`, has them too, and a program that still runs keeps the numbers of its own code after the files changed under it."""
from dataclasses import dataclass


@dataclass(frozen=True)
class StoredForm:
    """Value: the form of an app's data. `version` is the form that this code writes. `back_to` is the lowest version whose code can
    still read what this code writes. Code that does not know its numbers is version 1, back to 1."""

    version: int = 1
    back_to: int = 1

    def __post_init__(self):
        if type(self.version) is not int or type(self.back_to) is not int or not 1 <= self.back_to <= self.version:
            raise ValueError("version and back_to are whole numbers from 1, and back_to is not above version")
