"""spark's names for what comes from platform-base (`tools/platform_copy.py`): the Keychain item `spark-mcp`, `SPARK_MCP_TOKEN` and the
command line that a sentence names."""

from platform_base.server.token_store import AppNames

NAMES = AppNames("spark", "python -m spark_mcp")
