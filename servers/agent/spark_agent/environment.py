"""
The agent's environment (P1398): the scrub that runs in `__main__` before LangGraph is imported. A tracing variable
in the person's shell would send the walk to a cloud, and no key of a model enters the walk before its cap (step 8).
"""

# --- MVP ---
#: The prefixes of every variable the scrub drops: a model's key and LangSmith's and LangChain's settings.
SCRUBBED_PREFIXES = ("ANTHROPIC_", "LANGSMITH_", "LANGCHAIN_")
#: What the scrub sets after it drops them: tracing off, whatever a library's default is.
TRACING_OFF = {"LANGSMITH_TRACING": "false"}


def scrubbed(environ):
    """A new dict of `environ` without a variable that starts with one of SCRUBBED_PREFIXES, with TRACING_OFF."""
    kept = {name: value for name, value in environ.items() if not name.startswith(SCRUBBED_PREFIXES)}
    return dict(kept, **TRACING_OFF)


def scrub(environ):
    """Puts `scrubbed(environ)` in place of `environ` (os.environ in `__main__`), so a child process inherits it too."""
    clean = scrubbed(environ)
    environ.clear()
    environ.update(clean)
# --- end MVP ---
