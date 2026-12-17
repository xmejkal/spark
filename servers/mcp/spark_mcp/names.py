"""spark's names for what comes from platform-base (`tools/platform_copy.py`): the Keychain item `spark-mcp`, `SPARK_MCP_TOKEN` and the
command line that a sentence names."""

from spark_mcp.token_store import AppNames

NAMES = AppNames("spark", "python -m spark_mcp")
ENV_NAME = NAMES.token_variable
