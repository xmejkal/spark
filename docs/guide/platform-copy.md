# Code that comes from platform-base

Some files here are copies from platform-base: `scripts/spark/core`, `scripts/spark/base` (the architecture checker in `scripts/spark/base/checks`, which `tools/measure.py` runs; the flow rules that
`tools/board.py` calls: an item's age in days, the seven-day mark and the pull; and in `scripts/spark/base/memory` the
feedback notes and the store's mask of a run's paths, which `scripts/spark/records/spark_store.py` binds to spark's store), and the files of `servers/mcp/spark_mcp` and
`screens/src` that [`tools/platform_copy.json`](../../tools/platform_copy.json) names, with the platform commit and each
file's sha256. Spark is never pip-installed and a plugin install copies the repository, so they are committed.
[`tools/platform_copy.py`](../../tools/platform_copy.py) alone writes them, and renames `platform_base.core` to
`spark.core`, `platform_base.server` to `spark_mcp`, `platform_base.memory` to `spark.base.memory` and `platform_base.checks` to `spark.base.checks`. Never edit one here: `tests/test_platform_copy.py` refuses it
in every story run. Change it in platform-base, then run `python3 tools/platform_copy.py --commit <new commit>`
(`--source` names the platform-base checkout, by default the folder beside this one). A copy in `screens/src` also
means a rebuild of the viewer ([screens](../../screens/README.md#the-apps-bundle)). A copy is tested in platform-base. Spark's tests hold only what spark
adds through it, such as `tests/test_feedback.py` for the feedback verbs.

The page's rules are in two files. `servers/mcp/spark_mcp/policy.py` is the platform's copy, with the checks that every app's page shares: no
path outside the project, a default's too, and the start's one write slot. `spark_policy.py` holds spark's own rules, and its `WebRunPolicy` asks
the platform's after them (swap 59). On `--web` a press is the person's yes (P1686), so spark hands the platform's check a yes.
