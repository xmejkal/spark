"""
The bench area: the Operations on a board on USB, and the outside they reach. `look` is the first on the core (P442,
W3-3), `deploy` the second (P655, W4-2), the grant, live and reach Operations (`issue-grant`, `check-grant`, `live`, `reach`) the next (P657), `show-bench`,
the bench's show (P919), and `register-project` and `record-deploy`, which let a project that is not spark's record its
deploys (P920), and `disallow-direct-flashing`, grant.py's third mode (P1029). `OPERATIONS` maps each printed `op` to its class, for the frontends.
"""

import io

from spark.bench import deploy_gate
from spark.records.tool_finder import build_tool_outside_world
from spark.bench.deploy_image import DeployImage
from spark.bench.check_grant import CheckGrant
from spark.bench.direct_flashing import DisallowDirectFlashing
from spark.bench.issue_grant import IssueGrant
from spark.bench.look_at_board import LookAtBoard
from spark.bench.reach_board import ReachBoard
from spark.bench.record_deploy import RecordDeploy
from spark.bench.register_project import RegisterProject
from spark.bench.run_live_code import RunLiveCode
from spark.bench.show_bench import ShowBench
from platform_base.core.operation import JSON_DEST, TERMINAL_DEST
from platform_base.core.replies import Terminal, reply_strategy_for

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (LookAtBoard, DeployImage, IssueGrant, CheckGrant, RunLiveCode, ReachBoard,
                                                            ShowBench, RegisterProject, RecordDeploy, DisallowDirectFlashing)}


def build_project_outside_world(project, effects, reporter, values=None):
    """Core's OutsideWorld for an Operation on `project`, `tool_finder.build_tool_outside_world`'s (P1078): `find_tool` is
    `ToolFinder(project).find`, which finds a role or a tool as the project's tools list says (P725); `report` is the given
    Reporter's (P507); `clock` the computer's;
    `make_consent` asks in the terminal, on the Reporter's stream (P655), the question masked as the Reporter masks (P677); with
    `terminal` false or missing in `values` (a frontend whose person is not at this process's terminal, P1661) it never asks and gives the line.
    `replies` answers the board question (P865, P1785): the person at a live terminal, else deferred (with `--json` no terminal is
    built). A replies file never answers it."""
    values = values or {}
    replies = reply_strategy_for(None, None if values.get(JSON_DEST) else Terminal(stdout=getattr(reporter, "stream", None), mask=reporter.mask))
    # P1661: with no person at this terminal (`terminal` false or not given), stdin is a StringIO, which is no tty: the consent counts
    # the yes as not live and answers `no_terminal` with the line, so a yes typed in the server's own window is never read.
    stdin = None if values.get(TERMINAL_DEST, False) else io.StringIO()
    return build_tool_outside_world(project, effects, reporter, values,
                                    make_consent=lambda line: deploy_gate.TerminalConsentStrategy(line, stdin=stdin, stdout=reporter.stream,
                                                                                                  mask=reporter.mask),
                                    replies=replies)
# --- end MVP ---
