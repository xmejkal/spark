"""
Proof that the physics check bites, and that its refusals are not passes.

Every other check in this plugin compares a design to itself. This one does arithmetic, which
means it has a failure mode the others do not: it can be confidently wrong. So the tests below
do two things. They give it designs that violate physics and assert it says so — and they pin
the arithmetic itself against numbers that can be checked by hand, because a check whose formula
is wrong is worse than no check at all.

The rise-time constant is the example. A plausible-looking `ln(1/(1-0.7)) = 1.204` overstates an
I2C rise by 42%, and that error was made on the project this plugin came from: it turned a
pull-up that was fine into one that looked twice over spec. The correct constant is
`ln(0.7/0.3) = 0.847`, because the specification measures between 0.3 and 0.7 of the supply and
not from zero. That is asserted here so it cannot drift back.

    python3 -m unittest discover -s tests
"""
# story: story-check-the-design

import contextlib
import io
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.checks import build_check, physics_check  # noqa: E402
from spark.checks import physics_board  # noqa: E402
from platform_base.core.outcomes import status_of  # noqa: E402
import check_physics  # noqa: E402
from spark.checks.physics_operation import CheckPhysics  # noqa: E402
from spark.design import built_circuit  # noqa: E402
from stale_project import stale_circuit  # noqa: E402


def component(name, ftype, **fields):
    return dict({"type": "source_component", "source_component_id": name,
                 "name": name, "ftype": ftype}, **fields)


def net(name, **fields):
    return dict({"type": "source_net", "source_net_id": name, "name": name}, **fields)


def port(component_name, pin):
    return {"type": "source_port", "source_port_id": "%s.%s" % (component_name, pin),
            "source_component_id": component_name, "name": pin}


def trace(net_name, endpoints, widths=None, trace_id="t1"):
    """A source trace, plus the routed copper for it if `widths` is given."""
    elements = [{"type": "source_trace", "source_trace_id": trace_id,
                 "connected_source_net_ids": [net_name],
                 "connected_source_port_ids": list(endpoints)}]
    if widths is not None:
        route = [{"x": 0, "y": 0}]
        route += [{"x": index + 1, "y": 0, "width": width}
                  for index, width in enumerate(widths)]
        elements.append({"type": "pcb_trace", "pcb_trace_id": "pcb_" + trace_id,
                         "source_trace_id": trace_id, "route": route})
    return elements


def pcb_component(name, footprint):
    return {"type": "pcb_component", "pcb_component_id": "pcb_" + name,
            "source_component_id": name, "footprinter_string": footprint}


class TheArithmeticItself(unittest.TestCase):
    """The formulas, pinned against values that can be checked by hand."""

    def test_the_i2c_rise_constant_is_measured_between_0_3_and_0_7_of_the_supply(self):
        # NOT ln(1/(1-0.7)) = 1.204, which measures from zero and overstates every rise by 42%.
        self.assertAlmostEqual(physics_check.I2C_RISE_CONSTANT, math.log(0.7 / 0.3), places=6)
        self.assertAlmostEqual(physics_check.I2C_RISE_CONSTANT, 0.8473, places=3)

    def test_trace_capacity_and_required_width_are_inverses(self):
        for current in (0.25, 1.0, 2.5):
            width = physics_check.width_for_current_mm(current, 10)
            self.assertAlmostEqual(
                physics_check.trace_current_capacity_a(width, 10), current, places=4,
                msg="width_for_current_mm(%s) does not carry %s A" % (current, current))

    def test_a_wider_trace_carries_more_and_a_hotter_one_carries_more(self):
        self.assertGreater(physics_check.trace_current_capacity_a(1.0, 10),
                           physics_check.trace_current_capacity_a(0.15, 10))
        self.assertGreater(physics_check.trace_current_capacity_a(0.5, 20),
                           physics_check.trace_current_capacity_a(0.5, 10))

    def test_the_default_trace_width_carries_well_under_an_amp(self):
        # 0.15 mm is what an autorouter leaves you if nobody says otherwise, and the whole point
        # of this check is that it is not a motor supply. IPC-2221 puts it near 0.6 A.
        self.assertLess(physics_check.trace_current_capacity_a(0.15, 10), 0.7)


class TraceCurrentTest(unittest.TestCase):
    def _board(self, widths, current, **rail):
        circuit = [net("MOTOR6V"), port("Load", "VCC"), component("Load", "simple_chip")]
        circuit += trace("MOTOR6V", ["Load.VCC"], widths)
        rules = {"physics": {"rails": {"MOTOR6V": dict({"max_current_a": current}, **rail)}}}
        return physics_check.run(circuit, rules)

    def test_a_rail_thinner_than_its_current_is_caught(self):
        findings = self._board([0.15], 1.5)
        self.assertEqual([f.rule for f in findings], ["trace-current"])
        self.assertEqual(findings[0].severity, "problem")
        self.assertIn("1.50 A", findings[0].detail)

    def test_a_rail_wide_enough_says_nothing(self):
        self.assertEqual(self._board([1.0], 1.5), [])

    def test_the_narrowest_segment_on_THAT_net_decides_it(self):
        # Per net, not per board. An early version compared every rail against the board's
        # globally narrowest trace, so widening the motor loop while leaving signals thin
        # reported the motor rail as thin — it was measuring a different net entirely.
        findings = self._board([1.0, 1.0, 0.15, 1.0], 1.5)
        self.assertEqual(len(findings), 1, "a thin segment on the net must still be caught")
        self.assertIn("0.15 mm", findings[0].detail)


class ARefusalIsNotAPass(unittest.TestCase):
    """
    The property that matters most: not knowing must never look like being fine.

    A project whose worst risk is an unmeasured number should be told that. These assert the
    check reports it, and — separately — that reporting it does not fail the build, because a
    gate that is permanently red for a measurement nobody has taken gets switched off.
    """

    def test_an_unmeasured_rail_is_reported_rather_than_assumed_safe(self):
        circuit = [net("MOTOR6V")] + trace("MOTOR6V", [], [0.15])
        findings = physics_check.run(
            circuit, {"physics": {"rails": {"MOTOR6V": {"max_current_a": None}}}})
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "needs-measurement")
        self.assertIn("nothing here can be verified", findings[0].detail)

    def test_a_rail_with_no_copper_at_all_is_still_reported_per_rail(self):
        # Nothing routed used to abandon the whole check, which preempted every rule below it.
        findings = physics_check.run(
            [net("MOTOR6V")], {"physics": {"rails": {"MOTOR6V": {"max_current_a": 1.0}}}})
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "needs-measurement")
        self.assertIn("no routed trace of its own", findings[0].detail)

    def test_an_unmeasured_rail_does_not_fail_the_build(self):
        circuit = [net("MOTOR6V")] + trace("MOTOR6V", [], [0.15])
        findings = physics_check.run(
            circuit, {"physics": {"rails": {"MOTOR6V": {"max_current_a": None}}}})
        self.assertEqual([f for f in findings if f.severity == "problem"], [])

    def test_a_rail_served_by_a_pour_is_recorded_as_unchecked_not_as_clean(self):
        circuit = [net("GND")]
        findings = physics_check.run(circuit, {"physics": {"rails": {
            "GND": {"max_current_a": 1.5, "served_by_pour": True}}}})
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "needs-measurement")
        self.assertIn("pour", findings[0].detail)


class CapacitorVoltageTest(unittest.TestCase):
    """
    The mechanism by which a 220uF 4V tantalum landed on a 6.4V battery rail: nothing in the
    design stated a voltage at all, so the part was chosen by whatever a supplier matched.
    """

    def _rail_with_cap(self, rating, volts=6.4, chemistry="tantalum"):
        fields = {} if rating is None else {"max_voltage_rating": rating}
        circuit = [net("MOTOR6V"), component("Bulk", "simple_capacitor", **fields),
                   port("Bulk", "pin1")]
        circuit += trace("MOTOR6V", ["Bulk.pin1"])
        findings = physics_check.run(circuit, {"physics": {"rails": {"MOTOR6V": {
            "nominal_volts": volts, "capacitor_chemistry": chemistry}}}})
        return [f for f in findings if f.rule == "capacitor-voltage"]

    def test_a_capacitor_with_no_stated_rating_is_caught(self):
        findings = self._rail_with_cap(None)
        self.assertEqual([f.rule for f in findings], ["capacitor-voltage"])
        self.assertIn("no stated voltage rating", findings[0].detail)

    def test_a_capacitor_rated_below_the_rail_is_caught(self):
        findings = self._rail_with_cap(4.0)
        self.assertEqual(len(findings), 1)
        self.assertIn("rated 4.0 V on a 6.4 V rail", findings[0].detail)

    def test_a_properly_derated_capacitor_says_nothing(self):
        self.assertEqual(self._rail_with_cap(25.0), [])

    def test_a_tantalum_is_derated_harder_than_a_ceramic(self):
        # A tantalum above its rating fails SHORT, which across a battery pack is a fire.
        self.assertGreater(physics_check.VOLTAGE_DERATING["tantalum"],
                           physics_check.VOLTAGE_DERATING["ceramic"])
        self.assertEqual(self._rail_with_cap(10.0, chemistry="ceramic"), [])
        self.assertEqual(len(self._rail_with_cap(10.0, chemistry="tantalum")), 1)


class ResistorPowerTest(unittest.TestCase):
    """
    A netlist records neither the current through a resistor nor the voltage across it.

    The rule used to compute I^2 * R with the RAIL's maximum current for every resistor on that
    rail. For a shunt that is exactly right — a shunt is in series with the rail — and these
    tests only ever exercised a shunt, which is why the arithmetic looked sound. For a 100k
    pull-up on the same rail it claims 225 kW.

    It never fired on a real board anyway: `footprint_of` read a field the engine had moved and
    returned None for all 28 components, and the package table was keyed `0603` while the engine
    emits `res0603`. Three independent faults, and being broken is the only reason nobody noticed
    the arithmetic was wrong for everything but the case under test.

    The design current is now stated by the design, because that is a thing a person knows and a
    netlist does not — and a resistor with no stated current is reported as unassessed rather
    than passed.
    """

    def _shunt(self, ohms, footprint, current, state_it=True):
        circuit = [net("MOTOR6V"), component("Shunt", "simple_resistor", resistance=ohms),
                   port("Shunt", "pin1"),
                   # cad_component, which is where the engine actually puts the footprint. The
                   # old fixture used pcb_component with a bare "0805" and so described a netlist
                   # the engine had stopped emitting.
                   {"type": "cad_component", "source_component_id": "Shunt",
                    "footprinter_string": footprint}]
        circuit += trace("MOTOR6V", ["Shunt.pin1"], [1.0])
        rail = {"max_current_a": current}
        if state_it:
            rail["resistor_currents"] = {"Shunt": current}
        return physics_check.run(circuit, {"physics": {"rails": {"MOTOR6V": rail}}})

    def test_a_shunt_beyond_its_package_rating_is_caught(self):
        findings = [f for f in self._shunt(0.33, "res0805", 2.0) if f.rule == "resistor-power"]
        self.assertEqual(len(findings), 1, findings)
        self.assertEqual(findings[0].severity, "problem")
        self.assertIn("0805", findings[0].detail)

    def test_the_same_job_in_a_bigger_package_at_a_lower_value_is_fine(self):
        # The change that made this measurement stop mattering: 0.1R in a 2512 is 0.40 W at 2 A.
        self.assertEqual(
            [f for f in self._shunt(0.1, "res2512", 2.0) if f.rule == "resistor-power"], [])

    def test_a_resistor_with_no_stated_current_is_reported_not_passed(self):
        findings = [f for f in self._shunt(0.33, "res0805", 2.0, state_it=False)
                    if f.rule == "resistor-power"]
        self.assertEqual(len(findings), 1, findings)
        self.assertEqual(findings[0].severity, "could-not-run")
        self.assertIn("could not be assessed", findings[0].detail)

    def test_the_footprint_is_read_from_where_the_engine_puts_it(self):
        # The defect that made every one of these rules inert on a real board. Measured against
        # the reference board before the fix: 0 of 28 components resolved.
        circuit = [component("R1", "simple_resistor", resistance=100),
                   {"type": "cad_component", "source_component_id": "R1",
                    "footprinter_string": "res0603"}]
        self.assertEqual(physics_board.Board(circuit).footprint_of("R1"), "res0603")

    def test_the_package_table_matches_what_the_engine_emits(self):
        # Keyed "0603" and matched with startswith against "res0603", which can never be true.
        self.assertEqual(physics_check.package_of("res0603"), "0603")
        self.assertIn(physics_check.package_of("res0603"), physics_check.PACKAGE_POWER_W)


def rail_held_at(volts, verified=True, who="Mcu.3V3"):
    """One rail as `power_rails.rail_loads` returns it, with the voltage its supply's record states."""
    rail = summed(0.355, rating=1.5, who=who)
    rail["supply"]["volts"] = {"value": volts, "verified": verified, "why": "io_volts"}
    return rail


class TheWholeRailAcrossAResistorTest(unittest.TestCase):
    """
    P197. A netlist cannot say what a resistor dissipates, but no resistor sees more than the span
    between the highest and the lowest voltage on the board's nets. So V^2 / R at that span is an
    upper bound, and a resistor whose package survives it at half its rating is safe whatever the
    topology. The bound only clears: a resistor above it is still could-not-run, because for a
    shunt the bound is absurd, not a finding.
    """

    def _judge(self, ohms, rails, loads=None, footprint="res0603", more=(), bus_nets=()):
        circuit = [net("V33"), component("Pullup", "simple_resistor", resistance=ohms),
                   port("Pullup", "pin1"),
                   {"type": "cad_component", "source_component_id": "Pullup",
                    "footprinter_string": footprint}]
        circuit += trace("V33", ["Pullup.pin1"], [0.25])
        circuit += list(more)
        board = physics_board.Board(circuit)
        return physics_check.check_resistor_power(board, rails, loads, bus_nets)

    def severities(self, findings):
        return [f.severity for f in findings]

    def test_a_10k_pull_up_on_a_rail_the_record_holds_at_3v3_is_cleared(self):
        # 3.3^2 / 10k = 1.09 mW against half an 0603's 0.1 W.
        self.assertEqual(self._judge(10_000, {"V33": {}, "GND": {}}, {"V33": rail_held_at(3.3)}), [])

    def test_a_bound_resting_on_an_unverified_voltage_says_what_it_rests_on(self):
        findings = self._judge(10_000, {"V33": {}}, {"V33": rail_held_at(3.3, verified=False)})
        self.assertEqual(self.severities(findings), ["needs-measurement"])
        self.assertIn("Pullup", findings[0].detail)
        self.assertIn("Mcu.3V3: io_volts", findings[0].detail)

    def test_a_voltage_the_rules_state_is_enough_once_the_records_are_read(self):
        self.assertEqual(self._judge(10_000, {"V33": {"nominal_volts": 3.3}}, {}), [])

    def test_without_the_records_nothing_clears_by_the_bound(self):
        # Without the records, nothing says which supplies the board has, so the bound does not run at all.
        findings = self._judge(10_000, {"V33": {"nominal_volts": 3.3}}, None)
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def test_a_voltage_the_rules_state_beats_the_record(self):
        # 6.4^2 / 330 = 0.124 W stays unassessed; the record's 3.3 V (0.033 W) would have cleared it.
        findings = self._judge(330, {"V33": {"nominal_volts": 6.4}}, {"V33": rail_held_at(3.3)})
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def test_a_resistor_above_the_bound_stays_unassessed_never_a_problem(self):
        # 1 ohm at 3.3 V is 10.9 W, which says nothing about a shunt that never sees the whole rail.
        findings = self._judge(1, {"V33": {}}, {"V33": rail_held_at(3.3)})
        self.assertEqual(self.severities(findings), ["could-not-run"])
        self.assertIn("could not be assessed: Pullup", findings[0].detail)

    def test_the_bound_clears_only_at_half_the_rating(self):
        # 120 ohm at 3.3 V is 0.091 W: under an 0603's 0.1 W, over the half the bound allows.
        findings = self._judge(120, {"V33": {}}, {"V33": rail_held_at(3.3)})
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def test_a_stated_current_is_judged_by_it_even_where_the_bound_would_clear(self):
        # 0.1 A through 10k is 100 W, whatever the 3.3 V bound says.
        rails = {"V33": {"resistor_currents": {"Pullup": 0.1}}}
        findings = self._judge(10_000, rails, {"V33": rail_held_at(3.3)})
        self.assertEqual(self.severities(findings), ["problem"])

    def test_a_rail_whose_voltage_nobody_states_leaves_it_unassessed_and_is_named(self):
        findings = self._judge(10_000, {"V33": {}}, {"V33": summed(0.355, rating=1.5)})
        self.assertEqual(self.severities(findings), ["could-not-run"])
        self.assertIn("no voltage is stated for V33", findings[0].detail)
        self.assertIn("state nominal_volts for V33", findings[0].fix)

    def test_another_rail_of_unknown_voltage_leaves_it_unassessed(self):
        # The pull-up's far end could sit on a net at MOTOR6V, so 3.3 V bounds nothing.
        rails = {"V33": {}, "MOTOR6V": {"nominal_volts": None}}
        findings = self._judge(10_000, rails, {"V33": rail_held_at(3.3)}, more=[net("MOTOR6V")])  # P140: a net of this board
        self.assertEqual(self.severities(findings), ["could-not-run"])
        self.assertIn("MOTOR6V", findings[0].fix)

    def test_a_named_net_neither_the_rules_nor_the_records_know_blocks_the_bound(self):
        more = [net("V12"), port("Load", "VIN")] + trace("V12", ["Load.VIN"], [0.25], trace_id="t2")
        findings = self._judge(10_000, {"V33": {}}, {"V33": rail_held_at(3.3)}, more=more)
        self.assertEqual(self.severities(findings), ["could-not-run"])
        self.assertIn("V12", findings[0].detail)

    def test_an_i2c_line_needs_no_voltage_of_its_own(self):
        more = [net("SDA"), port("Sensor", "SDA")] + trace("SDA", ["Sensor.SDA"], [0.25], trace_id="t2")
        self.assertEqual(self._judge(10_000, {"V33": {}}, {"V33": rail_held_at(3.3)}, more=more,
                                     bus_nets=["SDA"]), [])

    def test_a_negative_rail_widens_the_span(self):
        # 1k across 3.3 V is 0.011 W and clears; across 3.3 V to -5 V it is 0.069 W, over half the rating.
        rails = {"V33": {}, "VNEG": {"nominal_volts": -5}}
        findings = self._judge(1_000, rails, {"V33": rail_held_at(3.3)}, more=[net("VNEG")])  # P140: a net of this board
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def test_a_board_with_no_voltage_but_ground_bounds_nothing(self):
        circuit = [net("GND"), component("Shunt", "simple_resistor", resistance=1), port("Shunt", "pin1"),
                   {"type": "cad_component", "source_component_id": "Shunt", "footprinter_string": "res0603"}]
        circuit += trace("GND", ["Shunt.pin1"], [0.25])
        findings = physics_check.check_resistor_power(physics_board.Board(circuit), {"GND": {}}, {})
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def test_a_resistor_between_two_rails_is_judged_once(self):
        more = [net("GND"), port("Pullup", "pin2")] + trace("GND", ["Pullup.pin2"], [0.25], trace_id="t2")
        findings = self._judge(1, {"V33": {}, "GND": {}}, {"V33": rail_held_at(3.3)}, more=more)
        self.assertEqual([f.subject for f in findings], ["1 resistor(s)"])
        self.assertIn("could not be assessed: Pullup.", findings[0].detail)

    def test_a_voltage_that_is_not_a_number_is_no_voltage(self):
        findings = self._judge(10_000, {"V33": {"nominal_volts": "3V3"}}, {})
        self.assertEqual(self.severities(findings), ["could-not-run"])

    def _off_rail(self, ohms, rails):
        # An LED's series resistor: between a GPIO and the LED, on a trace that names no net.
        more = [component("Series", "simple_resistor", resistance=ohms), port("Series", "pin1"),
                port("Led", "A"),
                {"type": "cad_component", "source_component_id": "Series", "footprinter_string": "res0603"}]
        more += trace(None, ["Series.pin1", "Led.A"], trace_id="t3")
        findings = self._judge(10_000, rails, {"V33": rail_held_at(3.3)}, more=more)
        return [f for f in findings if "Series" in f.detail or f.subject == "Series"]

    def test_a_resistor_on_no_rail_is_assessed_and_cleared_by_the_bound(self):
        # The PO, 2026-10-12: every resistor. 330 ohm at 3.3 V is 33 mW, under half an 0603's 0.1 W.
        self.assertEqual(self._off_rail(330, {"V33": {}}), [])

    def test_a_resistor_on_no_rail_the_bound_cannot_clear_is_could_not_run(self):
        # 100 ohm at 3.3 V is 0.109 W. Before P197 it was on no line at all, under an `ok`.
        findings = self._off_rail(100, {"V33": {}})
        self.assertEqual(self.severities(findings), ["could-not-run"])
        self.assertIn("Series", findings[0].detail)

    def test_a_current_stated_under_any_rail_judges_a_resistor_on_no_rail(self):
        findings = self._off_rail(100, {"V33": {"resistor_currents": {"Series": 0.5}}})
        self.assertEqual(self.severities(findings), ["problem"])

    def test_a_rail_only_the_records_know_does_not_block_the_bound(self):
        # The FireBeetle's VCC pad is a 5 V rail in its record; a design that wires nothing to it has no such net.
        loads = {"V33": rail_held_at(3.3), "V5V": summed(0.355, rating=None)}
        self.assertEqual(self._judge(10_000, {"V33": {}}, loads), [])

class AnEmptyRulesFileIsNotACleanBoardTest(unittest.TestCase):
    """
    `spark init` writes `rails: {}` and `i2c_hz: null` on purpose — it guesses nothing. So the
    default state of every new project was the state in which three of this tool's four rules did
    not run, and `check_all` rendered the silence as `[ok  ] physics`.

    `commands/init.md` promises the opposite in as many words: "a check reading a null reports it
    as unverifiable rather than passing it."
    """

    def test_no_rails_stated_is_reported_not_passed(self):
        findings = physics_check.run([net("V33")], {"physics": {"rails": {}}})
        rails = [f for f in findings if f.rule == "rails-not-stated"]
        self.assertEqual(len(rails), 1, findings)
        self.assertEqual(rails[0].severity, "could-not-run")
        self.assertIn("three of this tool's five rules", rails[0].detail)

    def test_a_board_with_an_i2c_bus_and_no_clock_is_reported(self):
        findings = physics_check.run([net("SDA"), net("SCL")], {"physics": {"rails": {}}})
        i2c = [f for f in findings if f.rule == "i2c-rise-time"]
        self.assertEqual(len(i2c), 1, findings)
        self.assertEqual(i2c[0].severity, "could-not-run")

    def test_a_board_with_no_bus_is_not_nagged_about_i2c(self):
        # The first version of this fix asked every board about I2C, including boards with none
        # — while its own remedy text said an empty list should stop it asking. A check that
        # nags about what is not there is how a check earns a reputation for noise.
        findings = physics_check.run([net("V33")], {"physics": {"rails": {}}})
        self.assertEqual([f for f in findings if f.rule == "i2c-rise-time"], [])


class ANamedBusWaitsForItsBusSpeedTest(unittest.TestCase):
    """
    P1981: the rules name a bus (`i2c_buses`), and the bus speed or the capacitance is null. The firmware sets the bus
    speed after the design checks run, so the rise time waits on a `?` line, not on a `could-not-run` that nothing can change.
    """

    def _run(self, **physics):
        circuit = [net("SDA"), net("V33", is_power=True),
                   component("Pullup0", "simple_resistor", resistance=4_700), port("Pullup0", "pin1"), port("Pullup0", "pin2")]
        circuit += trace("SDA", ["Pullup0.pin1"], trace_id="t0") + trace("V33", ["Pullup0.pin2"], trace_id="f0")
        findings = physics_check.run(circuit, {"i2c_buses": ["SDA"], "physics": dict({"rails": {}}, **physics)})
        return [f for f in findings if f.rule == "i2c-rise-time"]

    def test_a_null_bus_speed_and_capacitance_wait_on_a_question_mark_line(self):
        findings = self._run(i2c_hz=None, i2c_bus_capacitance_pf=None)
        self.assertEqual([f.severity for f in findings], ["needs-measurement"], findings)
        for text in ("waits for", "physics.i2c_hz", "physics.i2c_bus_capacitance_pf"):
            self.assertIn(text, findings[0].detail)
        self.assertEqual(findings[0].fix, "decide the bus speed with the person now and find the bus capacitance (the bus parts' "
                         "datasheets and the wiring), and state it in .spark/rules.json. Then run the design checks again")

    def test_a_stated_bus_speed_with_a_null_capacitance_waits_for_the_capacitance_only(self):
        findings = self._run(i2c_hz=400_000, i2c_bus_capacitance_pf=None)
        self.assertEqual([f.severity for f in findings], ["needs-measurement"], findings)
        self.assertIn("waits for physics.i2c_bus_capacitance_pf", findings[0].detail)
        self.assertNotIn("physics.i2c_hz", findings[0].detail)
        self.assertNotIn("bus speed", findings[0].fix)
        self.assertIn("find the bus capacitance", findings[0].fix)

    def test_an_absent_capacitance_key_is_taken_as_50_pf_P107(self):
        # 4.7 kohm at 50 pF rises in 199 ns, inside the 300 ns of 400 kHz; at 100 pF it would rise in 398 ns.
        findings = self._run(i2c_hz=400_000)
        self.assertEqual(findings, [])
        self.assertEqual([f.severity for f in self._run(i2c_hz=400_000, i2c_bus_capacitance_pf=100)], ["problem"])

    def test_the_line_reaches_the_check_as_unmeasured_and_the_status_stays_ok(self):
        from spark.checks import check
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "circuit.json").write_text(json.dumps([net("SDA"), net("V33", is_power=True)]))
        (folder / "rules.json").write_text(json.dumps(
            {"i2c_buses": ["SDA"], "physics": {"rails": {"V33": {"nominal_volts": 3.3, "max_current_a": 0.5}}}}))
        chosen = next(c for c in check.CHECKS if c.name == "physics")
        result = chosen.run({"circuit": str(folder / "circuit.json"), "rules": str(folder / "rules.json")})
        self.assertEqual(result["status"], "ok", result)
        self.assertIn("waits for physics.i2c_hz", json.dumps(result["unmeasured"]), result)
        self.assertEqual(result["unchecked"], [], result)


class I2cRiseTimeTest(unittest.TestCase):
    def _bus(self, ohms, bus_hz=400_000, capacitance_pf=100, series=()):
        # A pull-up has its other end on a power net (`rules_check.pull_ups_on`); a series resistor, on a plain one.
        circuit = [net("SDA"), net("V33", is_power=True), net("DEV")]
        for index, (value, far) in enumerate([(v, "V33") for v in ohms] + [(v, "DEV") for v in series]):
            name = "Pullup%d" % index
            circuit += [component(name, "simple_resistor", resistance=value), port(name, "pin1"), port(name, "pin2")]
            circuit += trace("SDA", ["%s.pin1" % name], trace_id="t%d" % index)
            circuit += trace(far, ["%s.pin2" % name], trace_id="f%d" % index)
        findings = physics_check.run(circuit, {"i2c_buses": ["SDA"], "physics": {
            "i2c_hz": bus_hz, "i2c_bus_capacitance_pf": capacitance_pf, "rails": {}}})
        return [f for f in findings if f.rule == "i2c-rise-time"]

    def test_a_pullup_too_weak_for_the_bus_speed_is_caught(self):
        findings = self._bus([10_000])
        self.assertEqual([f.rule for f in findings], ["i2c-rise-time"])
        self.assertIn("300 ns", findings[0].detail)

    def test_the_same_pullup_is_fine_at_a_slower_bus_speed(self):
        # Changing the bus speed is free; changing a resistor costs a board revision.
        self.assertEqual(self._bus([10_000], bus_hz=100_000), [])

    def test_parallel_pullups_pull_harder_and_are_combined(self):
        # Two 4.7k in parallel is 2.35k, which passes where one 4.7k would not.
        self.assertEqual(len(self._bus([4_700])), 1)
        self.assertEqual(self._bus([4_700, 4_700]), [])

    def test_a_pull_up_to_a_supply_the_records_name_is_timed(self):
        # P1898, fails today: MOTOR6V is not flagged as power, so the line has no pull-up and `[]` is the answer.
        circuit = [net("SDA"), net("MOTOR6V"), component("Rpu", "simple_resistor", resistance=10_000),
                   port("Rpu", "pin1"), port("Rpu", "pin2")]
        circuit += trace("SDA", ["Rpu.pin1"], trace_id="t0") + trace("MOTOR6V", ["Rpu.pin2"], trace_id="f0")
        findings = physics_check.run(circuit, {"i2c_buses": ["SDA"], "physics": {
            "i2c_hz": 400_000, "i2c_bus_capacitance_pf": 100, "rails": {}}}, supply_nets={"MOTOR6V"})
        timed = [f for f in findings if f.rule == "i2c-rise-time"]
        self.assertEqual(len(timed), 1)
        self.assertIn("847 ns", timed[0].detail)

    def test_a_series_resistor_does_not_count_as_a_pull_up(self):
        findings = self._bus([4_700], series=[4_700])
        self.assertEqual([f.rule for f in findings], ["i2c-rise-time"])
        self.assertIn("4700 ohm", findings[0].detail)

    def test_a_bus_line_in_pin_form_is_read_on_a_board_that_spark_generated_P122(self):
        # The generator wires pin to pin, so no net is named SDA: the line is `Component.PIN`.
        circuit = [net("V33", is_power=True), net("s"),
                   component("Vl6180xBreakout", "simple_chip"), port("Vl6180xBreakout", "SDA"),
                   component("R1", "simple_resistor", resistance=1_000_000), port("R1", "pin1"), port("R1", "pin2")]
        circuit += trace("s", ["Vl6180xBreakout.SDA", "R1.pin1"], trace_id="t0") + trace("V33", ["R1.pin2"], trace_id="t1")
        findings = physics_check.run(circuit, {"i2c_buses": ["Vl6180xBreakout.SDA"], "physics": {
            "i2c_hz": 400_000, "i2c_bus_capacitance_pf": 100, "rails": {}}})
        found = [f for f in findings if f.rule == "i2c-rise-time"]
        self.assertEqual([f.severity for f in found], ["problem"], found)
        self.assertIn("1000000 ohm", found[0].detail)

    def test_a_pull_up_with_no_usable_resistance_is_could_not_run(self):
        for value in (0, None):
            findings = self._bus([value])
            self.assertEqual([f.severity for f in findings], ["could-not-run"], value)
            self.assertIn("Pullup0", findings[0].detail)



class OneCopyOfPackageOfTest(unittest.TestCase):
    def test_package_of_is_check_footprints_own_function_not_a_copy(self):
        # Audit A7: loaded by file path, `check_footprints` was instantiated a second time and
        # `package_of` here was a different function object from the one every test of it runs.
        self.assertIs(physics_check.package_of, build_check.package_of)


class EachRuleHasANameTest(unittest.TestCase):
    """
    Audit B16: the four rules were reached only through `run`. Each is named here for the one
    property every rule in this plugin owes (W1): with nothing to look at, or a limit it does not
    know, it says so — a `could-not-run` or `needs-measurement` finding, never a silent pass.
    """

    def test_i2c_rise_time_with_a_bus_speed_it_has_no_limit_for_is_could_not_run(self):
        findings = physics_check.check_i2c_rise_time(physics_board.Board([]), {}, 123456, 100)
        self.assertEqual([f.severity for f in findings], ["could-not-run"])
        self.assertIn("no rise-time limit known", findings[0].detail)

    def test_trace_currents_with_no_rails_stated_finds_nothing_and_says_nothing(self):
        # Nothing was asked, so nothing is answered — `check_all` reports the unasked separately.
        self.assertEqual(physics_check.check_trace_currents(physics_board.Board([]), {}, 10), [])

    def test_trace_currents_for_a_rail_with_no_trace_does_not_pass_it(self):
        rails = {"X": {"max_current_a": 1.0}}
        findings = physics_check.check_trace_currents(physics_board.Board([]), rails, 10)
        self.assertTrue(findings, "a rail with a stated current and no copper was passed in silence")
        self.assertEqual(findings[0].severity, "not-examined")   # P140: it names the rail as missing, it did not fail it
        self.assertIn("not a net on this board (its nets: none)", findings[0].detail)

    def test_capacitor_voltages_with_no_rails_finds_nothing(self):
        self.assertEqual(physics_check.check_capacitor_voltages(physics_board.Board([]), {}), [])

    def test_resistor_power_with_no_resistors_finds_nothing(self):
        self.assertEqual(physics_check.check_resistor_power(physics_board.Board([]), {}), [])


class TheExitCodeFollowsTheFindingsTest(unittest.TestCase):
    """
    P34, and W12. Three mutations escaped this suite when the fix landed — the status built from
    `problems` alone, the exit code not following the status, and the renderer assuming every
    could-not-run carries a `reason` — because nothing here had ever called `main()`. A file whose
    docstring says an unchecked rail must never look like a passing one answered `status: ok`,
    exit 0, over findings that were every one of them could-not-run.
    """

    CIRCUIT = [
        {"type": "source_component", "source_component_id": "c1", "name": "U1", "ftype": "simple_chip"},
        {"type": "source_net", "source_net_id": "n1", "name": "V33"},
        {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1", "name": "VCC"},
        {"type": "source_trace", "source_trace_id": "t1",
         "connected_source_port_ids": ["p1"], "connected_source_net_ids": ["n1"]},
    ]

    def _run(self, rules, json_flag=False):
        import contextlib
        import io
        import json as json_module
        import tempfile
        root = Path(tempfile.mkdtemp())
        (root / "circuit.json").write_text(json_module.dumps(self.CIRCUIT))
        (root / "rules.json").write_text(json_module.dumps(rules))
        argv = [str(root / "circuit.json"), "--rules", str(root / "rules.json")]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_physics.main(argv + (["--json"] if json_flag else []))
        return code, out.getvalue()

    def test_a_run_whose_findings_are_all_could_not_run_says_so_and_exits_two(self):
        import json as json_module
        code, said = self._run({"physics": {}}, json_flag=True)
        payload = json_module.loads(said)
        self.assertEqual(payload["status"], "could-not-run", said)
        self.assertEqual(code, check_physics.EXIT_COULD_NOT_RUN)
        self.assertTrue(payload["findings"], "the fixture must produce a finding to be worth anything")
        self.assertEqual({f["severity"] for f in payload["findings"]}, {"could-not-run"})

    def test_the_human_output_renders_that_run_rather_than_raising(self):
        # The renderer read `reason` unconditionally, which only the early refusals carry.
        code, said = self._run({"physics": {}})
        self.assertEqual(code, check_physics.EXIT_COULD_NOT_RUN)
        self.assertIn("could-not-run", said)
        self.assertIn("rails", said)

    def test_a_rail_fully_stated_leaves_nothing_unchecked(self):
        code, said = self._run({"physics": {"rails": {"V33": {"nominal_volts": 3.3, "max_current_a": 0.5}}}},
                               json_flag=True)
        self.assertEqual(code, check_physics.EXIT_OK, said)


def summed(amps, missing=(), unverified=(), rating=3.0, rating_verified=True, who="Buck.VOUT"):
    """One rail as `power_rails.rail_loads` returns it."""
    return {"amps": amps, "complete": not missing, "missing": list(missing),
            "unverified": list(unverified),
            "supply": {"who": who, "amps": rating, "verified": rating_verified,
                       "why": "output_current_a"}}


class CanTheSupplyCarryItTest(unittest.TestCase):
    """
    P52. P29 answered *does a trace reach a supply*; nothing asked *can that supply carry what is
    on it*. Two SG90s at 700 mA stall on a 1 A regulator is the classic RC brown-out, and the
    figures were in the records the whole time.
    """

    def test_a_rail_drawing_more_than_its_source_is_rated_for_is_a_problem(self):
        findings = physics_check.check_rail_supply({"SERVO": summed(3.4)})
        self.assertEqual([f.severity for f in findings], ["problem"])
        self.assertIn("3.40 A", findings[0].detail)
        self.assertIn("3.00 A", findings[0].detail)
        self.assertIn("Buck.VOUT", findings[0].detail)

    def test_a_load_nobody_stated_is_named_and_the_rest_is_still_summed(self):
        findings = physics_check.check_rail_supply(
            {"V33": summed(0.37, missing=["Soil1.VCC: operating_current_ma is not stated"])})
        self.assertEqual([f.severity for f in findings], ["could-not-run"])
        self.assertIn("Soil1.VCC", findings[0].detail)
        self.assertIn("at least 370 mA", findings[0].detail, "under an amp, in milliamps")

    def test_an_open_rail_already_over_its_rating_is_still_a_problem(self):
        findings = physics_check.check_rail_supply(
            {"SERVO": summed(3.4, missing=["Mute.VCC: names no fact for its current"])})
        self.assertEqual(findings[0].severity, "problem", "the unknown can only make it worse")

    def test_a_source_with_no_stated_rating_cannot_be_judged(self):
        findings = physics_check.check_rail_supply({"SERVO": summed(0.7, rating=None)})
        self.assertEqual([f.severity for f in findings], ["could-not-run"])
        self.assertIn("Buck.VOUT", findings[0].detail)

    def test_a_sum_that_fits_on_figures_nobody_verified_says_what_it_rests_on(self):
        findings = physics_check.check_rail_supply(
            {"SERVO": summed(1.06, unverified=["Sg90Servo.VCC: stall_current_ma"],
                             rating_verified=False)})
        self.assertEqual([f.severity for f in findings], ["needs-measurement"])
        self.assertIn("Sg90Servo.VCC", findings[0].detail)
        self.assertIn("Buck.VOUT", findings[0].detail, "the rating is unverified too")
        self.assertIn("1.06 A of 3.00 A", findings[0].detail)

    def test_a_verified_sum_within_a_verified_rating_says_nothing(self):
        self.assertEqual(physics_check.check_rail_supply({"V5V": summed(0.4)}), [])

    def test_a_rail_with_no_single_source_is_left_to_the_generator_that_reports_it(self):
        rail = dict(summed(0.4), supply=None)
        self.assertEqual(physics_check.check_rail_supply({"MOTOR6V": rail}), [])

    def test_run_judges_the_records_when_it_is_given_them_and_not_otherwise(self):
        rules = {"physics": {"rails": {"SERVO": {"max_current_a": 1.0}}}}
        circuit = [net("SERVO")]
        with_records = physics_check.run(circuit, rules, loads={"SERVO": summed(3.4)})
        self.assertIn("rail-supply", [f.rule for f in with_records])
        self.assertNotIn("rail-supply", [f.rule for f in physics_check.run(circuit, rules)])


class ARailOfAnotherBoardIsNamedNotSizedTest(unittest.TestCase):
    """P140: the RC car's remote and car share one rules file. The remote's nets are GND and V33, so SERVO and TRACTION
    are no nets of it: each gets one not-examined line, never "carries up to" or "no voltage is stated"."""

    RAILS = {"GND": {}, "V33": {"max_current_a": 0.5, "nominal_volts": 3.3},
             "SERVO": {"max_current_a": 1.2}, "TRACTION": {"max_current_a": 2.9}}

    def test_the_remote_names_the_car_s_rails_as_not_its_nets(self):
        remote = [net("GND"), net("V33"), component("R1", "simple_resistor", resistance=10_000), port("R1", "pin1"),
                  {"type": "cad_component", "source_component_id": "R1", "footprinter_string": "res0603"}]
        remote += trace("V33", ["R1.pin1"], [0.25])
        findings = physics_check.run(remote, {"physics": {"rails": self.RAILS}}, loads={})
        theirs = [f for f in findings if f.subject in ("SERVO", "TRACTION")]
        self.assertEqual([(f.subject, f.severity) for f in theirs], [("SERVO", "not-examined"), ("TRACTION", "not-examined")])
        self.assertTrue(all("not a net on this board (its nets: GND, V33)" in f.detail for f in theirs), theirs)
        self.assertFalse([f for f in findings if "SERVO" in f.detail or "TRACTION" in f.detail], findings)

    def test_the_car_still_checks_both_widths(self):
        car = [net("GND"), net("SERVO"), net("TRACTION")]
        car += trace("SERVO", [], [0.44], trace_id="t1") + trace("TRACTION", [], [1.50], trace_id="t2")
        findings = physics_check.check_trace_currents(physics_board.Board(car), self.RAILS, 10)
        self.assertEqual([f.subject for f in findings if f.subject in ("SERVO", "TRACTION")], [])


class CurrentIsWrittenSoASmallOneIsReadableTest(unittest.TestCase):
    def test_under_an_amp_is_milliamps_and_over_is_amps(self):
        # "0.01 A" was a 15 mA flow meter on the irrigation board's first run.
        self.assertEqual(physics_check.current_text(0.015), "15 mA")
        self.assertEqual(physics_check.current_text(0.355), "355 mA")
        self.assertEqual(physics_check.current_text(3.4), "3.40 A")


class TheRecordsFillAnUnstatedRailTest(unittest.TestCase):
    """P52's second half: trace sizing stops asking for a number the records already hold."""

    def _judge(self, stated, loads):
        circuit = [net("SERVO"), port("Load", "VCC"), component("Load", "simple_chip")]
        circuit += trace("SERVO", ["Load.VCC"], [0.15])
        rails = {"SERVO": {"max_current_a": stated}}
        return physics_check.check_trace_currents(physics_board.Board(circuit), rails, 10, loads)

    def test_a_null_rail_is_judged_by_the_sum_its_records_give(self):
        findings = self._judge(None, {"SERVO": summed(1.5)})
        self.assertEqual([f.severity for f in findings], ["problem"])
        self.assertIn("1.50 A", findings[0].detail)
        self.assertIn("summed from the part records", findings[0].detail)

    def test_a_stated_current_beats_the_sum_because_a_measurement_beats_arithmetic(self):
        self.assertEqual(self._judge(0.1, {"SERVO": summed(1.5)}), [])

    def test_a_null_rail_whose_records_are_open_names_what_is_missing(self):
        findings = self._judge(None, {"SERVO": summed(0.2, missing=["Soil1.VCC: x is not stated"])})
        self.assertEqual([f.severity for f in findings], ["needs-measurement"])
        self.assertIn("Soil1.VCC", findings[0].detail)
        self.assertNotIn("x is not stated", findings[0].detail,
                         "who is open, not why — the supply finding beside it says why")


class AMisspeltSeverityIsNotASilentPassTest(unittest.TestCase):
    """
    P143. Severity was free text, so a rule that wrote "problems" for "problem" vanished: the
    rendered text only walked the three real words, the status counted only the real ones, and
    `check_all` filtered by literal strings. `status: ok`, exit 0, over a finding nobody could see.
    A finding whose severity is not one of the severities is now a could-not-run finding that names the
    rule and the bad word.
    """

    def _misspelt(self):
        return physics_check.Finding("rail-current", "V33", "too thin", severity="problems")

    def test_a_misspelt_severity_becomes_could_not_run_naming_the_rule_and_the_word(self):
        finding = self._misspelt()
        self.assertEqual(finding.severity, physics_check.COULD_NOT_RUN)
        self.assertIn("rail-current", finding.detail)
        self.assertIn("'problems'", finding.detail)

    def test_the_rendered_text_shows_the_misspelt_finding_under_could_not_run(self):
        result = {"status": "could-not-run", "design": "d",
                  "findings": [self._misspelt().as_data()]}
        rendered = physics_check.render(result)
        self.assertIn("1 could-not-run", rendered)
        self.assertIn("rail-current", rendered)

    def test_the_rendered_text_has_a_section_for_each_of_the_three_severities(self):
        findings = [physics_check.Finding("r%d" % i, "s", "d", severity=word).as_data()
                    for i, word in enumerate(("problem", "needs-measurement", "could-not-run"))]
        rendered = physics_check.render({"status": "problems", "design": "d", "findings": findings})
        for word in ("1 problem:", "1 needs-measurement:", "1 could-not-run:"):
            self.assertIn(word, rendered)

    def test_the_status_of_a_run_with_one_misspelt_finding_is_could_not_run_not_ok(self):
        import contextlib
        import io
        import json as json_module
        original = physics_check.run
        physics_check.run = lambda circuit, rules, loads=None, signals=None, supply_nets=(): [self._misspelt()]
        try:
            import tempfile
            root = Path(tempfile.mkdtemp())
            (root / "circuit.json").write_text("[]")
            (root / "rules.json").write_text("{}")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_physics.main([str(root / "circuit.json"), "--rules",
                                           str(root / "rules.json"), "--json"])
        finally:
            physics_check.run = original
        self.assertEqual(json_module.loads(out.getvalue())["status"], "could-not-run")
        self.assertEqual(code, check_physics.EXIT_COULD_NOT_RUN)

    # --- MVP ---
    def test_a_rules_file_that_is_refused_exits_could_not_run_with_the_sentence_not_a_traceback(self):
        # P455: the raw read was a traceback (exit 1) for a list top level and for a file nobody can read; P454 adds a rule below its lowest
        import contextlib
        import io
        import json as json_module
        import os
        import tempfile
        root = Path(tempfile.mkdtemp())
        (root / "circuit.json").write_text("[]")
        rules = root / "rules.json"
        for text, sentence in (("[]", "%s: (top level) is not an object" % rules),
                               ('{"fabrication": {"drill_step_mm": 0}}',
                                "%s: fabrication.drill_step_mm must be above 0; write a larger number, or remove the key to use the default" % rules),
                               ("{broken", None), ("chmod", None)):
            with self.subTest(text=text):
                rules.chmod(0o644) if rules.exists() else None
                rules.write_text("{}" if text == "chmod" else text)
                if text == "chmod":
                    if os.geteuid() == 0:
                        continue
                    rules.chmod(0)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = check_physics.main([str(root / "circuit.json"), "--rules", str(rules), "--json"])
                said = json_module.loads(out.getvalue())
                self.assertEqual((code, said["status"]), (check_physics.EXIT_COULD_NOT_RUN, "could-not-run"))
                if sentence:
                    self.assertEqual(said["reason"], sentence)
                else:
                    self.assertTrue(said["reason"].startswith("%s could not be read" % rules), said["reason"])
        rules.chmod(0o644)

    def test_check_all_lists_a_misspelt_finding_as_unchecked(self):
        import json as json_module
        import tempfile
        from spark.checks import check
        root = Path(tempfile.mkdtemp())
        (root / "circuit.json").write_text(json_module.dumps([net("V33")]))
        (root / "rules.json").write_text("{}")
        original = physics_check.run
        physics_check.run = lambda circuit, rules, loads=None, signals=None, supply_nets=(): [self._misspelt()]
        try:
            chosen = next(c for c in check.CHECKS if c.name == "physics")
            result = chosen.run({"circuit": str(root / "circuit.json"),
                                "rules": str(root / "rules.json")})
        finally:
            physics_check.run = original
        self.assertEqual(result["status"], "could-not-run", result)
        self.assertIn("rail-current", json_module.dumps(result["unchecked"]))

    def test_every_severity_written_at_a_call_site_is_one_of_the_severities(self):
        import re
        source = (ROOT / "scripts" / "spark" / "checks" / "physics_check.py").read_text()
        written = [m.group(2) for m in re.finditer(r"""severity=(["'])(.*?)\1""", source)]
        self.assertTrue(written, "the scan found no call site, so it checks nothing")
        for word in written:
            self.assertIn(word, ("problem", "needs-measurement", "could-not-run", "not-examined"))



class WhatNoRuleExaminedTest(unittest.TestCase):
    """P141. A bus line or an analogue input that no physics rule reads is named, so a pass does not read as covering it."""

    SIGNALS = [{"name": "I2S_BCLK", "bus": "i2s", "needs": []}, {"name": "I2S_LRC", "bus": "i2s", "needs": []},
               {"name": "SDA", "bus": "i2c", "needs": []}, {"name": "SOIL", "bus": None, "needs": ["adc"]},
               {"name": "LED", "bus": None, "needs": []}, {"name": "WAKE", "bus": None, "needs": ["wake"]},
               {"name": "SCL", "bus": "i2c", "needs": []}]

    def _run(self, signals, **rules):
        circuit = [net("V33"), net("GND")]
        return physics_check.run(circuit, dict(rules, physics={"rails": {"V33": {"nominal_volts": 3.3}}}), None, signals)

    def test_a_bus_line_and_an_analogue_input_no_rule_examined_are_named(self):
        noted = {f.subject: f.detail for f in self._run(self.SIGNALS) if f.severity == "not-examined"}
        self.assertEqual(sorted(noted), ["SOIL", "the I2C bus", "the I2S bus"])
        self.assertEqual(noted["the I2S bus"], "no physics rule examined I2S_BCLK, I2S_LRC, so a pass says nothing of them")
        self.assertEqual(noted["SOIL"], "no physics rule examined this analogue input, so a pass says nothing of it")
        self.assertNotIn("LED", " ".join(noted))
        self.assertNotIn("WAKE", " ".join(noted))  # a need that is not `adc`
        self.assertEqual({f.rule for f in self._run(self.SIGNALS) if f.severity == "not-examined"}, {"unexamined-signals"})

    def test_one_bus_line_says_of_it(self):
        found = self._run([{"name": "SDA", "bus": "i2c", "needs": []}])
        self.assertIn("examined SDA, so a pass says nothing of it", [f.detail for f in found if f.severity == "not-examined"][0])

    def test_an_i2c_bus_a_rule_reads_is_not_named(self):
        # check_i2c_rise_time reads `i2c_buses` by net name, so the note would be false for it
        noted = [f.subject for f in self._run(self.SIGNALS, i2c_buses=["SDA", "SCL"]) if f.severity == "not-examined"]
        self.assertEqual(sorted(noted), ["SOIL", "the I2S bus"])

    def test_a_note_never_changes_the_status(self):
        def answered(found):
            problems = [f for f in found if f.severity == "problem"]
            unchecked = [f for f in found if f.severity == "could-not-run"]
            return status_of(problems, unchecked), physics_check.render(
                {"status": "ok", "design": "d", "findings": [f.as_data() for f in found if f.severity != "not-examined"]})
        self.assertEqual(answered(self._run(self.SIGNALS)), answered(self._run(None)))
        noted = physics_check.Finding("unexamined-signals", "SOIL", "d", severity="not-examined")
        self.assertEqual(noted.severity, "not-examined")  # it does not become could-not-run

    def test_a_bus_that_is_no_text_is_skipped_not_a_crash(self):
        found = self._run([{"name": "X", "bus": ["i2c"], "needs": []}])
        self.assertEqual([f for f in found if f.severity == "not-examined"], [])

    def test_without_the_records_nothing_is_named(self):
        self.assertEqual([f for f in self._run(None) if f.severity == "not-examined"], [])


class EachRefusalHasItsCodeTest(unittest.TestCase):
    """P693: each reason nothing can run carries its code (check_codes), and its text is what it was."""

    def test_the_circuit_the_rules_and_a_refused_file_each_have_their_code(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        circuit, rules = root / "circuit.json", root / "rules.json"
        self.assertEqual(physics_check.rules_or_reason(circuit, rules)[1].code, "no_circuit")
        circuit.write_text("[]")
        _, missing = physics_check.rules_or_reason(circuit, rules)
        self.assertEqual((missing, missing.code), ("no rules at %s" % rules, "no_rules_file"))
        rules.write_text("[]")
        _, refused = physics_check.rules_or_reason(circuit, rules)
        self.assertEqual((refused, refused.code), ("%s: (top level) is not an object" % rules, "rules_refused"))


class ARailOfTheWrongShapeIsRefusedTest(unittest.TestCase):
    """P732: a rail that is no object, or a list of rails, stopped check_physics with a traceback and exit 1."""

    def test_a_rail_of_5_and_a_list_of_rails_are_rules_refused_and_exit_2(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        circuit, rules = root / "circuit.json", root / "rules.json"
        circuit.write_text(json.dumps([{"type": "source_net", "source_net_id": "V33", "name": "V33"}]))
        for rails in ({"V33": 5}, [1]):
            with self.subTest(rails=rails):
                rules.write_text(json.dumps({"physics": {"rails": rails}}))
                _, refused = physics_check.rules_or_reason(circuit, rules)
                self.assertEqual(refused.code, "rules_refused")
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(check_physics.main([str(circuit), "--rules", str(rules)]), 2)
                self.assertIn("is not an object", out.getvalue())


class TheFilesRunInTheLibraryTest(unittest.TestCase):
    """P783 PR 3: `physics_check.run_on_files` is the run the CLI prints. With no rules named it reads the project's
    `.spark/rules.json`, three folders up from `dist/board/circuit.json`; with none there it refuses with its code."""

    def test_no_rules_file_is_a_refusal_with_its_code_and_the_projects_file_is_found(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        circuit = root / "dist" / "board" / "circuit.json"
        circuit.parent.mkdir(parents=True)
        circuit.write_text("[]")
        refused = physics_check.run_on_files(circuit)
        self.assertEqual((refused["status"], refused["reason"].code), ("could-not-run", "no_rules_file"))
        self.assertEqual(str(refused["reason"]), "no rules at %s" % (root / ".spark" / "rules.json"))
        (root / ".spark").mkdir()
        (root / ".spark" / "rules.json").write_text("{}")
        ran = physics_check.run_on_files(circuit)
        self.assertEqual((ran["tool"], ran["design"]), ("check_physics", "circuit.json"))
        self.assertNotIn("reason", ran)


class AStaleBuildIsRefusedTest(unittest.TestCase):
    def test_a_stale_build_is_could_not_run_with_read_built_s_sentence(self):
        with stale_circuit() as circuit:
            sentence = built_circuit.build_refusal(circuit)
            result = CheckPhysics().run(str(circuit), outside=None).data
            self.assertEqual((result["status"], str(result["reason"]), result["reason"].code),
                             ("could-not-run", str(sentence), "built_from_other_requirements"))
            self.assertEqual(check_physics.main([str(circuit)]), 2)


if __name__ == "__main__":
    unittest.main()
