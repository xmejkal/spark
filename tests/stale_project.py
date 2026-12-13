"""
A project whose build is stale (P2120): the button-and-LED project, built as `check_spine --keep` records it, with its
requirements edited after. Each lone check's test uses it, so the checks refuse the same project the same way.
"""

import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from spark.breadboard import sheet
from spark.design import built_circuit

ROOT = Path(__file__).resolve().parent.parent


@contextlib.contextmanager
def stale_circuit():
    """The path of the circuit of a stale build, with an empty store (no `store:` layer) for as long as it is held."""
    folder = Path(tempfile.mkdtemp())
    try:
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(folder / "store")}):
            project = folder / "xiao"
            shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light-xiao", project)
            sheet.record_built_from(project / "requirements.json", project / "dist" / "board" / "built-from.json")
            requirements = json.loads((project / "requirements.json").read_text())
            requirements["parts"] = requirements["parts"][:1]
            (project / "requirements.json").write_text(json.dumps(requirements))
            circuit = project / "dist" / "board" / "circuit.json"
            assert built_circuit.build_refusal(circuit), "the project is meant to be stale"
            yield circuit
    finally:
        shutil.rmtree(folder, True)
