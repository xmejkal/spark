"""
The layout area (P1378): what every board of holes shares, its holes, their groups, the claims of one plan, its joins
and which groups they connect. Its library imports `platform_base.core` only, and the kinds of board (`spark.breadboard`,
later `spark.perfboard`) import it, never the other way. This file imports nothing, because an `__init__` that
imports its modules made the cycles of wave 5. Nothing of the layout, the perfboard or the breadboard imports
`spark.flow` (P2010, a test holds it): the steps they name are `records/next_steps`.
"""
