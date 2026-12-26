# Code that comes from platform-base

`scripts/platform_base` is platform-base as a library: the files that spark needs, in the platform's own folders and with its own names, so
that code and docs of the platform hold here as they stand. `core` is the contract of every Operation. `checks` is the architecture checker, which
`tools/measure.py` runs. `flow.py` holds the flow rules that `tools/board.py` calls: an item's age in days, the seven-day mark and the pull. `memory` holds the
feedback notes and the store's mask of a run's paths, which `scripts/spark/records/spark_store.py` binds to spark's store. `server` is what spark's MCP server shares
with every app: sign-in, tokens and the way online. The files of `screens/src` that [`tools/platform_copy.json`](../../tools/platform_copy.json) names
are copies too. The manifest holds the platform commit and each file's sha256. Spark is never pip-installed and a plugin install copies the repository, so they are committed.
[`tools/platform_copy.py`](../../tools/platform_copy.py) alone writes them. Never edit one here: `tests/test_platform_copy.py` refuses it
in every story run. Change it in platform-base, then run `python3 tools/platform_copy.py --commit <new commit>`
(`--source` names the platform-base checkout, by default the folder beside this one). The manifest's `held` names a file that stays at an
older commit of its own, each for a reason: `core/cli.py` and `memory/feedback.py`, because their newer versions read `core/outside_text.py`, a platform file that is not
marked public; `tool_screen.ts`, because its newer version reads a platform file that is not marked public; `view_parts.ts`,
because its newer version changes how the page shows a build's stages, which the PO did not see yet; `memory/__init__.py`, because
its newer version brings the store's save, which no spark command offers yet ([P2213](https://github.com/xmejkal/spark/issues/3164));
`operation_help_table.py`, because its newer version writes the whole `--help` into the pages, with paths of the machine that wrote them; and
`web_bridge.ts` with `operation_runner.ts`, because their newer versions read `changes.ts`, a platform file that is not marked public, and `board_view.ts`, because its
newer version needs the newer `operation_runner.ts`. A copy in `screens/src` also
means a rebuild of the viewer ([screens](../../screens/README.md#the-apps-bundle)). A copy is tested in platform-base. Spark's tests hold only what spark
adds through it, such as `tests/test_feedback.py` for the feedback verbs.

The command line always runs on `scripts/platform_base`. The MCP server and its page can also run on the whole installed package, which has the
parts that are not public: `spark_mcp/__init__.py` takes it when it was built from the manifest's commit, and `servers/mcp/setup.sh` installs it.
Only the second start, `python -m spark_mcp.app`, needs that package ([its README](../../servers/mcp/README.md#the-start-that-every-app-of-the-platform-has)). The
files under `scripts/platform_base` that `held` names are the newer ones in that package. With it, each answer to a chat starts with
`outside_text`, one sentence that calls the words of parts and files in it data (`OUTSIDE_TEXT` in `spark_mcp/spark_calls.py`). `tests/test_platform_package.py` tests the choice.

The page's rules are in two modules. `platform_base.server.policy` is the platform's copy, with the checks that every app's page shares: no
path outside the project, a default's too, and the start's one write slot. `spark_mcp.spark_policy` holds spark's own rules, and its `WebRunPolicy` asks
the platform's after them (swap 59). On `--web` a press is the person's yes (P1686), so spark hands the platform's check a yes.
