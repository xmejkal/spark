"""spark's MCP server (P1302): a thin frontend over the core's CatalogueRunner. The scripts of the repository go on
`sys.path` here, as parts.py does, so every module of the package imports `spark`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
