# Code that comes from platform-base

Some files here are copies from platform-base: `scripts/spark/core`, and the files of `servers/mcp/spark_mcp` and
`screens/src` that [`tools/platform_copy.json`](../../tools/platform_copy.json) names, with the platform commit and each
file's sha256. Spark is never pip-installed and a plugin install copies the repository, so they are committed.
[`tools/platform_copy.py`](../../tools/platform_copy.py) alone writes them, and renames `platform_base.core` to
`spark.core` and `platform_base.server` to `spark_mcp`. Never edit one here: `tests/test_platform_copy.py` refuses it
in every story run. Change it in platform-base, then run `python3 tools/platform_copy.py --commit <new commit>`
(`--source` names the platform-base checkout, by default the folder beside this one). A copy in `screens/src` also
means a rebuild of the viewer ([screens](../../screens/README.md#the-apps-bundle)).
