"""
The ends per point of a built circuit, named as a person finds them on the bench (P1380): `spark.design.circuit_ends`,
read from the design's records alone, with no breadboard.

    python3 -m unittest tests.test_circuit_ends
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import wiring_steps  # noqa: E402
from spark.design import circuit_ends  # noqa: E402


class TheOldNamesTest(unittest.TestCase):
    def test_the_old_names_are_the_same_objects(self):
        for name in ("End", "Point", "printed_label", "pad_word", "joined_as_one"):
            with self.subTest(name=name):
                self.assertIs(getattr(wiring_steps, name), getattr(circuit_ends, name))


class TheEndsOfAPointTest(unittest.TestCase):
    def test_a_point_s_ends_are_named_by_the_design_alone(self):
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        circuit = [{"type": "source_component", "source_component_id": "mcu", "name": "Mcu"},
                   {"type": "source_port", "source_port_id": "d3", "source_component_id": "mcu", "name": "pin4",
                    "port_hints": ["pin4", "D3", "4"]}]
        for n in range(1, 5):
            circuit += [{"type": "source_component", "source_component_id": "c%d" % n, "name": "Part%d" % n},
                        {"type": "source_port", "source_port_id": "p%d" % n, "source_component_id": "c%d" % n, "name": "A"}]
        circuit.append({"type": "source_trace", "connected_source_port_ids": ["d3", "p1", "p2", "p3", "p4"]})
        ends = circuit_ends.CircuitEnds(board, [], {}, "Mcu")
        (point,) = circuit_ends.points(circuit)
        self.assertEqual([one.name for one in ends.of(point)],
                         ["board D3", "Part1 A", "Part2 A", "Part3 A", "Part4 A"])
