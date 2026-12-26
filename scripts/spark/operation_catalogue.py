"""
The Operation catalogue (P1077, P793 piece 4): every OPERATIONS table, in the journey's order, as one map from the op
each prints to its class. It sits above the areas, outside the core: it imports their tables, and no module of the
core or of an area imports it (tests/test_operation_catalogue.py). A frontend hands it, or its slice, to the core's
DescribeOperations through the constructor. A later MCP server lists it.

Every entry builds with no argument, so a frontend that lists it needs nothing else, and a frontend that runs it hands
the area's outside builder, which `outside_builder_for` gives (P1402). A dependency comes from the frontend through
`outside`, or as a constructor keyword with a harmless default (each entry builds with no argument and no SPARK_HOME,
and writes nothing). DescribeOperations, which needs a registry, is the one exception and is no entry.

The word is not parts.py's --catalog, catalog_records or CATALOG_KEYS: those are the part records research kept.
"""

from spark.bench import OPERATIONS as BENCH
from spark.bench import build_project_outside_world
from spark.breadboard.breadboard_operations import OPERATIONS as BREADBOARD
from spark.build.build_operations import OPERATIONS as BUILD
from spark.checks.checks_operations import OPERATIONS as CHECKS
from platform_base.core.operation import FETCHES
from platform_base.core.outside import build_bare_outside_world
from spark.design.design_operations import OPERATIONS as DESIGN
from spark.feedback.feedback_operations import OPERATIONS as FEEDBACK
from spark.firmware.firmware_operations import OPERATIONS as FIRMWARE
from spark.flow.flow_operations import OPERATIONS as FLOW
from spark.idea import OPERATIONS as IDEA
from spark.layout.layout_operations import OPERATIONS as LAYOUT
from spark.records.records_operations import OPERATIONS as RECORDS
from spark.records.tool_finder import build_tool_outside_world
from spark.sourcing.research import build_research_outside_world
from spark.sourcing.research.research_operations import OPERATIONS as RESEARCH
from spark.sourcing.sourcing_operations import OPERATIONS as SOURCING

# --- MVP ---
#: Each table by the package under spark that holds it, in the journey's order (AGENTS.md).
TABLES = (("records", RECORDS), ("idea", IDEA), ("sourcing", SOURCING), ("sourcing.research", RESEARCH), ("design", DESIGN),
          ("build", BUILD), ("checks", CHECKS), ("layout", LAYOUT), ("breadboard", BREADBOARD), ("firmware", FIRMWARE), ("bench", BENCH), ("flow", FLOW),
          ("feedback", FEEDBACK))
#: Every Operation on the core, by the op it prints. A name in two tables keeps only the later one, so the test counts.
CATALOGUE = {op: operation for _, table in TABLES for op, operation in table.items()}
#: The ops whose declared effects hold `fetches` (S2): they reach the network. parts.py --describe says `network`.
NETWORK = tuple(op for op, operation in CATALOGUE.items() if FETCHES in operation.effects)
#: The outside builder of each area whose CLIs hand their own (P1402): a frontend that is not the CLI hands
#: `outside_builder_for` to CatalogueRunner. Every other area takes the core's bare one, as its CLIs do.
OUTSIDE_BUILDERS = {"sourcing.research": build_research_outside_world, "firmware": build_tool_outside_world,
                    "bench": build_project_outside_world}
#: The area of each op, the later table winning as in CATALOGUE.
AREA_OF = {op: area for area, table in TABLES for op in table}


def outside_builder_for(op):
    """The four-argument outside builder of `op`'s area, the core's bare one for any other op."""
    return OUTSIDE_BUILDERS.get(AREA_OF.get(op), build_bare_outside_world)
# --- end MVP ---
