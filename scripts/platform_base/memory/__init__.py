"""The person's memory on this Mac, separate from any project: the app's own store, its feedback notes and its list of the
person's projects. Taken from spark at its commit 53734a5e3 and cut. An app says its name and store folder, and puts
`memory_operations(MemoryStore(name, folder, version), checkout)` in its catalogue; `checkout` is the app's own folder,
whose git commit each feedback note keeps (None: no commit)."""

from platform_base.memory.feedback import AddFeedback, CloseFeedback, ListFeedback
from platform_base.memory.projects import ListProjects


def memory_operations(store, checkout=None):
    """{name: Operation class bound to `store`, and the feedback notes to `checkout`}."""
    return {cls.name: type(cls.__name__, (cls,), {"store": store, "checkout": checkout})
            for cls in (AddFeedback, ListFeedback, CloseFeedback, ListProjects)}
