"""
P35: one walk over a built netlist, and the circuit that proved there were three.

Before this library, `compare_design.Netlist`, `check_physics.Board` and `check_spine`'s ground
walk each read `circuit.json` their own way. On one circuit they gave three different answers, and
one of the three was a false problem that stops a good board's build. The first test here is that
circuit; it is the reason this file exists.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.design import netlist  # noqa: E402


def circuit(*, key="k1", name_the_trace=False):
    """
    U1.GND wired pin-to-pin to U2.GND — how spark's own generator wires every signal — and
    U2.GND also sitting on the named net GND.
    """
    trace = {"type": "source_trace", "source_trace_id": "t1",
             "connected_source_port_ids": ["p1", "p2"],
             "connected_source_net_ids": ["n_gnd"] if name_the_trace else []}
    if key:
        trace["subcircuit_connectivity_map_key"] = key
    return [
        {"type": "source_net", "source_net_id": "n_gnd", "name": "GND", "is_power": True},
        {"type": "source_component", "source_component_id": "c1", "name": "U1", "ftype": "simple_chip"},
        {"type": "source_component", "source_component_id": "c2", "name": "U2", "ftype": "simple_chip"},
        {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1", "name": "GND"},
        {"type": "source_port", "source_port_id": "p2", "source_component_id": "c2", "name": "GND"},
        trace,
        {"type": "source_trace", "source_trace_id": "t2", "connected_source_port_ids": ["p2"],
         "connected_source_net_ids": ["n_gnd"]},
    ]


class ATraceThatNamesNoNetIsStillAConnectionTest(unittest.TestCase):
    def test_both_ends_of_a_pin_to_pin_trace_sit_on_one_net(self):
        n = netlist.Netlist(circuit())
        self.assertEqual(n.nets_of("U1", "GND"), {"trace:k1"})
        self.assertEqual(n.nets_of("U1", "GND"), n.nets_of("U2", "GND") & {"trace:k1"})

    def test_the_several_traces_of_one_wire_share_its_key(self):
        elements = circuit()
        elements.append({"type": "source_trace", "source_trace_id": "t3",
                         "connected_source_port_ids": ["p1"], "connected_source_net_ids": [],
                         "subcircuit_connectivity_map_key": "k1"})
        self.assertEqual(netlist.Netlist(elements).nets_of("U1", "GND"), {"trace:k1"},
                         "one wire is one net, however many traces draw it")

    def test_without_a_key_the_trace_stands_for_itself(self):
        self.assertEqual(netlist.Netlist(circuit(key=None)).nets_of("U1", "GND"), {"trace:t1"})

    def test_a_pin_on_no_trace_at_all_sits_on_nothing(self):
        elements = [e for e in circuit() if e.get("source_trace_id") != "t1"]
        self.assertEqual(netlist.Netlist(elements).nets_of("U1", "GND"), set())


class MembershipIsNotTransitiveTest(unittest.TestCase):
    """
    U1 reaches GND only through U2's pin. All three walkers treated that as two nets, and this
    library keeps that: making it transitive is a change with its own consequences, not a
    tidy-up. The test exists so the day someone changes it, they change it on purpose.
    """

    def test_the_named_net_holds_only_the_pin_that_names_it(self):
        self.assertEqual(netlist.Netlist(circuit()).components_on("GND"), ["U2"])


class WhatTheRulesAskItTest(unittest.TestCase):
    def setUp(self):
        self.n = netlist.Netlist(circuit())

    def test_a_net_is_found_by_name_and_a_missing_one_is_none(self):
        self.assertEqual(self.n.net_named("GND"), "n_gnd")
        self.assertIsNone(self.n.net_named("V33"))

    def test_it_lists_the_names_that_exist(self):
        self.assertEqual(self.n.net_names(), ["GND"])

    def test_power_nets_are_the_ones_that_say_so(self):
        self.assertEqual(self.n.power_nets(), {"n_gnd"})

    def test_a_component_is_found_by_name_under_either_word(self):
        self.assertEqual(self.n.component("U1")["source_component_id"], "c1")
        self.assertIs(netlist.Netlist.named, netlist.Netlist.component, "one question, two vocabularies")
        self.assertIsNone(self.n.component("U9"))

    def test_components_on_a_net_nobody_named_is_empty_not_an_error(self):
        self.assertEqual(self.n.components_on("V33"), [])


class TheSupplyNetsArePowerNetsTest(unittest.TestCase):
    def test_the_records_name_the_supplies_and_the_flag_is_the_guess_without_them(self):
        # P1898, fails without the argument: on the motor fixture tscircuit flags V33 and leaves MOTOR6V unflagged.
        motor = netlist.Netlist(json.loads((ROOT / "tests/data/breadboard/motor/dist/board/circuit.json").read_text()))
        self.assertEqual(motor.power_nets(), {motor.net_named("V33")})
        self.assertEqual(motor.power_nets({"MOTOR6V", "V33", "V5V"}), {motor.net_named("V33"), motor.net_named("MOTOR6V")})

    def test_a_signal_net_tscircuit_flags_as_power_is_no_supply_once_the_records_name_supplies(self):
        # P2134, fails today: VSDA is flagged by its leading V, and the records name only V33.
        elements = circuit()
        elements.append({"type": "source_net", "source_net_id": "n_vsda", "name": "VSDA", "is_power": True})
        elements.append({"type": "source_net", "source_net_id": "n_v33", "name": "V33"})
        n = netlist.Netlist(elements)
        self.assertEqual(n.power_nets({"V33"}), {"n_v33"})
        self.assertEqual(n.power_nets(), {"n_gnd", "n_vsda"}, "with no records, tscircuit's flag stays the guess")

    def test_a_net_tscircuit_flags_as_ground_is_never_a_supply(self):
        # guard: GND stays out of the power nets even when a caller names it.
        motor = netlist.Netlist(json.loads((ROOT / "tests/data/breadboard/motor/dist/board/circuit.json").read_text()))
        self.assertNotIn(motor.net_named("GND"), motor.power_nets({"GND"}))


class AMalformedElementIsNotATracebackTest(unittest.TestCase):
    def test_an_element_without_a_type_is_skipped(self):
        # One of the three walkers indexed `e["type"]`, so a circuit element without one was a
        # traceback rather than a finding.
        elements = circuit() + [{"source_component_id": "c9"}, {}]
        self.assertEqual(netlist.Netlist(elements).components_on("GND"), ["U2"])

    def test_a_trace_naming_a_port_that_does_not_exist_is_skipped(self):
        elements = circuit()
        elements.append({"type": "source_trace", "source_trace_id": "t4",
                         "connected_source_port_ids": ["p_missing"], "connected_source_net_ids": ["n_gnd"]})
        self.assertEqual(netlist.Netlist(elements).components_on("GND"), ["U2"])

    def test_an_empty_circuit_walks_to_nothing(self):
        n = netlist.Netlist([])
        self.assertEqual((n.members, n.net_names(), n.components_on("GND")), ({}, [], []))


class APadHasOneIdentityAndSeveralSpellingsTest(unittest.TestCase):
    """
    A port answers to its name AND to every hint the builder recorded.

    tscircuit names a port after the label only when the component was built from `pinLabels`.
    A component built from a FOOTPRINT — which is what every microcontroller module in this
    plugin is — gets ports called `pin17`, `pin32`, and the silkscreen label survives only in
    `port_hints`. That label is the one name a board file, a rule or a person ever uses, so
    keying membership on `name` alone made every rule about the processor's own pads miss.

    Both directions reproduced on the irrigation controller, 2026-09-30, on a CORRECT board:
    `compare_design` with `must_not_float: [["Mcu", "D11"]]` answered "connects to nothing"
    while `board.tsx` wires D11 to a valve, and P29's supply walk called the 3.3 V pad unfed.
    """

    @staticmethod
    def circuit_with_a_footprint_module():
        return [
            {"type": "source_component", "source_component_id": "c1", "name": "Mcu"},
            {"type": "source_net", "source_net_id": "n1", "name": "V33"},
            {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1",
             "name": "pin17", "port_hints": ["pin17", "3V3", "17"]},
            {"type": "source_trace", "source_trace_id": "t1",
             "connected_source_port_ids": ["p1"], "connected_source_net_ids": ["n1"]},
        ]

    def setUp(self):
        self.n = netlist.Netlist(self.circuit_with_a_footprint_module())
        self.rail = self.n.net_named("V33")

    def test_the_silkscreen_label_finds_the_pad(self):
        self.assertEqual(self.n.nets_of("Mcu", "3V3"), {self.rail})

    def test_so_does_the_name_the_builder_gave_it(self):
        self.assertEqual(self.n.nets_of("Mcu", "pin17"), {self.rail})

    def test_and_so_does_the_pin_number(self):
        self.assertEqual(self.n.nets_of("Mcu", "17"), {self.rail})

    def test_a_pad_that_answers_to_nothing_of_the_sort_is_still_unwired(self):
        # The alias index must not turn every lookup into a hit; that would make the floating-pin
        # rule unable to fail, which is worse than the false alarm it replaced.
        self.assertEqual(self.n.nets_of("Mcu", "D11"), set())

    def test_a_port_with_no_hints_keeps_its_one_name(self):
        self.assertEqual(netlist.Netlist.names_of({"name": "VCC"}), {"VCC"})

    def test_the_rules_checker_stops_calling_a_wired_pad_floating(self):
        # The false alarm itself, through the caller that raised it.
        from spark.checks import rules_check
        n = rules_check.Netlist(self.circuit_with_a_footprint_module())
        self.assertTrue(n.nets_of("Mcu", "3V3"), "a wired pad read as floating again")


class TheTwoCallersShareIt(unittest.TestCase):
    def test_the_rules_checker_and_the_physics_checker_answer_alike(self):
        from spark.checks import physics_board
        from spark.checks import rules_check
        elements = circuit()
        self.assertIs(rules_check.Netlist, netlist.Netlist)
        self.assertTrue(issubclass(physics_board.Board, netlist.Netlist))
        self.assertEqual(rules_check.Netlist(elements).nets_of("U1", "GND"),
                         physics_board.Board(elements).nets_of("U1", "GND"))


if __name__ == "__main__":
    unittest.main()
