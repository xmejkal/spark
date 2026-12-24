# Code that comes from platform-base

Some files here are copies from platform-base: `scripts/spark/core`, `scripts/spark/base` (the architecture checker in `scripts/spark/base/checks`, which `tools/measure.py` runs; the flow rules that
`tools/board.py` calls: an item's age in days, the seven-day mark and the pull; and in `scripts/spark/base/memory` the
feedback notes and the store's mask of a run's paths, which `scripts/spark/records/spark_store.py` binds to spark's store; and in
`scripts/spark/base/server` the sign-in check of a request, which the copied store and spark's MCP server both read; and in `scripts/spark/base/programs` the list of the outside programs an app depends on: its finding, its checking and its installing, which `scripts/spark/records/tool_finder.py`, `tool_python.py`, `versions.py` and `setup_report.py` bind to spark's words, codes and paths), and the files of `servers/mcp/spark_mcp` and
`screens/src` that [`tools/platform_copy.json`](../../tools/platform_copy.json) names, with the platform commit and each
file's sha256. Spark is never pip-installed and a plugin install copies the repository, so they are committed.
[`tools/platform_copy.py`](../../tools/platform_copy.py) alone writes them, and renames `platform_base.core` to
`spark.core`, `platform_base.server` to `spark_mcp`, `platform_base.server.authenticator` to
`spark.base.server.authenticator`, and each other module to its own name under `spark.base`: the manifest's `renames` lists them. A rename is a plain
replacement, in the manifest's order, so the longer name stands first. Never edit one here: `tests/test_platform_copy.py` refuses it
in every story run. Change it in platform-base, then run `python3 tools/platform_copy.py --commit <new commit>`
(`--source` names the platform-base checkout, by default the folder beside this one). The manifest's `held` names a file that stays at an
older commit of its own, each for a reason: `tool_screen.ts`, because its newer version reads a platform file that is not marked public; `view_parts.ts`,
because its newer version changes how the page shows a build's stages, which the PO did not see yet; `memory/__init__.py`, because
its newer version brings the store's save, which no spark command offers yet ([P2213](https://github.com/xmejkal/spark/issues/3164)); and
`operation_help_table.py`, because its newer version writes the whole `--help` into the pages, with paths of the machine that wrote them. A copy in `screens/src` also
means a rebuild of the viewer ([screens](../../screens/README.md#the-apps-bundle)). A copy is tested in platform-base. Spark's tests hold only what spark
adds through it, such as `tests/test_feedback.py` for the feedback verbs.

The page's rules are in two modules. `spark_mcp.policy` is the platform's copy, with the checks that every app's page shares: no
path outside the project, a default's too, and the start's one write slot. `spark_mcp.spark_policy` holds spark's own rules, and its `WebRunPolicy` asks
the platform's after them (swap 59). On `--web` a press is the person's yes (P1686), so spark hands the platform's check a yes.
