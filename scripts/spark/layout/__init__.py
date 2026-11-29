"""
The layout area (P1378): what every board of holes shares, its holes, their groups and the claims of one plan. Its
library imports `spark.core` only, and the kinds of board (`spark.breadboard`, later `spark.perfboard`) import it, never
the other way. This file imports nothing, because an `__init__` that imports its modules made the cycles of wave 5.
"""
