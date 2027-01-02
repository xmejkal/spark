"""
P8: the floating-input rule against the connectivity spark's own generator emits.

Three projects in a row: a pin wired by a pin-to-pin trace — which names no net — was reported
as connecting to nothing, and the finding named neither component nor pin (I10).
"""
# story: story-check-my-own-design

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.checks import check, rules_check  # noqa: E402
from spark.checks.compare_operation import CompareDesign  # noqa: E402
from spark.design import loader, power_rails  # noqa: E402
import compare_design  # noqa: E402
from spark.design import built_circuit  # noqa: E402
from stale_project import stale_circuit  # noqa: E402


def circuit(components, pin_to_pin=(), to_net=(), resistors=()):
    """
    circuit.json the way tscircuit writes it: components with ports, pin-to-pin traces that name
    no net, and traces to a named net. `components` = {name: [pins]}; a trace endpoint is "Name.PIN".
    """
    elements, port_ids = [], {}
    for index, (name, pins) in enumerate(components.items()):
        cid = "source_component_%d" % index
        elements.append({"type": "source_component", "source_component_id": cid, "name": name,
                         "ftype": "simple_resistor" if name in resistors else "simple_chip"})
        for pin_index, pin in enumerate(pins):
            pid = "source_port_%d_%d" % (index, pin_index)
            port_ids["%s.%s" % (name, pin)] = pid
            elements.append({"type": "source_port", "source_port_id": pid, "source_component_id": cid, "name": pin, "pin_number": pin_index + 1})
    nets = {}
    for trace_index, ends in enumerate(pin_to_pin):
        elements.append({"type": "source_trace", "source_trace_id": "source_trace_p%d" % trace_index,
                         "connected_source_port_ids": [port_ids[end] for end in ends], "connected_source_net_ids": [],
                         "display_name": " to ".join(ends)})
    for trace_index, (net_name, end) in enumerate(to_net):
        if net_name not in nets:
            nets[net_name] = "source_net_%d" % len(nets)
            elements.append({"type": "source_net", "source_net_id": nets[net_name], "name": net_name,
                             "is_power": net_name == "V33", "is_ground": net_name == "GND"})
        elements.append({"type": "source_trace", "source_trace_id": "source_trace_n%d" % trace_index,
                         "connected_source_port_ids": [port_ids[end]], "connected_source_net_ids": [nets[net_name]],
                         "display_name": "%s to net.%s" % (end, net_name)})
    return elements


class APinWiredPinToPinIsNotFloatingTest(unittest.TestCase):
    def test_a_pin_to_pin_trace_counts_as_a_connection(self):
        # B13: the fixture carries the pull-down a "must not float" input needs; P8's point —
        # a pin-to-pin trace is a net, unnamed — is the connectivity asserted below.
        netlist = rules_check.Netlist(circuit(
            {"Mcu": ["D3", "GND"], "Valve1": ["SIGNAL", "VCC", "GND"], "Rpd": ["pin1", "pin2"]},
            pin_to_pin=[("Mcu.D3", "Valve1.SIGNAL"), ("Valve1.SIGNAL", "Rpd.pin1")],
            to_net=[("V33", "Valve1.VCC"), ("GND", "Valve1.GND"), ("GND", "Mcu.GND"), ("GND", "Rpd.pin2")],
            resistors=("Rpd",)))
        self.assertEqual(rules_check.check_floating_inputs(netlist, [("Valve1", "SIGNAL")]), [])
        self.assertTrue(netlist.nets_of("Valve1", "SIGNAL"), "the trace is a net, unnamed")
        self.assertTrue(netlist.nets_of("Valve1", "SIGNAL") & netlist.nets_of("Mcu", "D3"), "both ends share the wire")

    def test_a_pin_joined_only_to_a_gpio_floats_all_the_same(self):
        # B13: the quickstart's buttons read [ok] with no pull resistor at all.
        netlist = rules_check.Netlist(circuit(
            {"Mcu": ["D3"], "BtnOpen": ["A", "B"]},
            pin_to_pin=[("Mcu.D3", "BtnOpen.A")], to_net=[("GND", "BtnOpen.B")]))
        failures = rules_check.check_floating_inputs(netlist, [("BtnOpen", "A")])
        self.assertEqual([f.subject for f in failures], ["BtnOpen.A"])
        self.assertIn("no resistor to a rail", failures[0].detail)

    def test_a_pad_is_named_by_its_silkscreen_not_its_footprint_number(self):
        # On the quickstart the finding read "joined to Mcu.pin20" — nothing printed on the board says pin20.
        elements = circuit({"Mcu": ["pin20"], "BtnOpen": ["A", "B"]},
                           pin_to_pin=[("Mcu.pin20", "BtnOpen.A")], to_net=[("GND", "BtnOpen.B")])
        for element in elements:
            if element["type"] == "source_port" and element["name"] == "pin20":
                element["port_hints"] = ["pin20", "D11", "20"]
        failures = rules_check.check_floating_inputs(rules_check.Netlist(elements), [("BtnOpen", "A")])
        self.assertIn("Mcu.D11", failures[0].detail)

    def test_the_records_supply_nets_reach_the_check_and_the_rules_files_rails_do_not(self):
        # P2116 reverses the old pin: the build writes every named net as a rail, signal nets too.
        elements = circuit({"Mcu": ["D3"], "Drv": ["IN"], "Rpu": ["pin1", "pin2"]},
                           pin_to_pin=[("Mcu.D3", "Drv.IN"), ("Drv.IN", "Rpu.pin1")], to_net=[("MOTOR6V", "Rpu.pin2")], resistors=("Rpu",))
        rules = {"must_not_float": [["Drv", "IN"]], "physics": {"rails": {"MOTOR6V": {}}}}
        self.assertEqual(rules_check.run(elements, rules, supply_nets={"MOTOR6V"}), [])
        self.assertEqual([f.subject for f in rules_check.run(elements, rules)], ["Drv.IN"])

    def test_a_series_resistor_is_not_a_pull(self):
        netlist = rules_check.Netlist(circuit(
            {"Mcu": ["D3"], "Rs": ["pin1", "pin2"], "Led": ["A", "K"]},
            pin_to_pin=[("Mcu.D3", "Rs.pin1"), ("Rs.pin2", "Led.A")], to_net=[("GND", "Led.K")], resistors=("Rs",)))
        self.assertTrue(rules_check.check_floating_inputs(netlist, [("Led", "A")]))

    def test_a_supply_named_only_by_the_records_counts(self):
        # tscircuit flags neither power nor ground on MOTOR6V; a part record's power pin sits on it (P2116, was the rules rails).
        netlist = rules_check.Netlist(circuit(
            {"Mcu": ["D3"], "Drv": ["IN"], "Rpu": ["pin1", "pin2"]},
            pin_to_pin=[("Mcu.D3", "Drv.IN"), ("Drv.IN", "Rpu.pin1")], to_net=[("MOTOR6V", "Rpu.pin2")], resistors=("Rpu",)))
        self.assertTrue(rules_check.check_floating_inputs(netlist, [("Drv", "IN")]))
        self.assertEqual(rules_check.check_floating_inputs(netlist, [("Drv", "IN")], supply_nets={"MOTOR6V"}), [])

    def test_a_pin_on_no_trace_at_all_is_still_reported_by_name(self):
        netlist = rules_check.Netlist(circuit(
            {"Mcu": ["D3"], "Valve1": ["SIGNAL", "GND"]}, to_net=[("GND", "Valve1.GND")]))
        failures = rules_check.check_floating_inputs(netlist, [("Valve1", "SIGNAL")])
        self.assertEqual([f.subject for f in failures], ["Valve1.SIGNAL"])

    def test_two_traces_of_one_wire_share_their_connectivity_key(self):
        elements = circuit({"Mcu": ["D3"], "A": ["IN"], "B": ["IN"]}, pin_to_pin=[("Mcu.D3", "A.IN"), ("Mcu.D3", "B.IN")])
        for element in elements:
            if element["type"] == "source_trace":
                element["subcircuit_connectivity_map_key"] = "wire_7"
        netlist = rules_check.Netlist(elements)
        self.assertEqual(netlist.nets_of("A", "IN"), netlist.nets_of("B", "IN"), "one wire, one net")


class TheFindingNamesItsPinTest(unittest.TestCase):
    def test_check_all_prints_the_component_and_the_pin(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "c.json").write_text(json.dumps(circuit({"Mcu": ["D3"], "Valve1": ["SIGNAL", "GND"]}, to_net=[("GND", "Valve1.GND")])))
        (tmp / "r.json").write_text(json.dumps({"must_not_float": [["Valve1", "SIGNAL"]]}))
        chosen = next(c for c in check.CHECKS if c.name == "rules-vs-netlist")
        result = chosen.run({"circuit": str(tmp / "c.json"), "rules": str(tmp / "r.json")})
        self.assertEqual(result["status"], check.PROBLEMS)
        self.assertIn("Valve1.SIGNAL", result["problems"][0], result["problems"])


class ABusLineNamedByItsPinTest(unittest.TestCase):
    """
    P45. spark's own generator wires every signal PIN TO PIN, so no net is ever called SDA.

    A rule naming the net could only ever answer "no net of that name" on a board this tool
    produced — which is why `i2c_buses` stayed empty and unusable on every generated project.
    A line may now be written `Component.PIN`, and the pull-up is looked for on whatever net
    that pin is actually on.
    """

    @staticmethod
    def circuit(*, pull_up=True):
        elements = [
            {"type": "source_component", "source_component_id": "c_m", "name": "Mcu"},
            {"type": "source_component", "source_component_id": "c_s", "name": "Sensor"},
            {"type": "source_net", "source_net_id": "n_v33", "name": "V33", "is_power": True},
            {"type": "source_port", "source_port_id": "p_m", "source_component_id": "c_m",
             "name": "pin9", "port_hints": ["pin9", "SDA", "9"]},
            {"type": "source_port", "source_port_id": "p_s", "source_component_id": "c_s", "name": "SDA"},
            # the signal, pin to pin and naming no net — which is how spark wires everything
            {"type": "source_trace", "source_trace_id": "t1", "subcircuit_connectivity_map_key": "k",
             "connected_source_port_ids": ["p_m", "p_s"], "connected_source_net_ids": []},
        ]
        if pull_up:
            elements += [
                {"type": "source_component", "source_component_id": "c_r", "name": "SensorPullupSDA",
                 "ftype": "simple_resistor", "resistance": 4700},
                {"type": "source_port", "source_port_id": "p_r1", "source_component_id": "c_r", "name": "pin1"},
                {"type": "source_port", "source_port_id": "p_r2", "source_component_id": "c_r", "name": "pin2"},
                {"type": "source_trace", "source_trace_id": "t2", "subcircuit_connectivity_map_key": "k",
                 "connected_source_port_ids": ["p_r1", "p_s"], "connected_source_net_ids": []},
                {"type": "source_trace", "source_trace_id": "t3",
                 "connected_source_port_ids": ["p_r2"], "connected_source_net_ids": ["n_v33"]},
            ]
        return elements

    def failures(self, buses, **kwargs):
        netlist = rules_check.Netlist(self.circuit(**kwargs))
        return rules_check.check_i2c_pullups(netlist, buses)

    def test_a_pulled_up_line_named_by_a_pin_passes(self):
        self.assertEqual(self.failures(["Sensor.SDA"]), [])

    def test_the_host_pins_silkscreen_name_finds_the_same_line(self):
        # The pad is called pin9 in the netlist; SDA is the only name anyone writes down.
        self.assertEqual(self.failures(["Mcu.SDA"]), [])

    def test_an_unpulled_line_named_by_a_pin_still_fails(self):
        # The rule has to be able to fail, or seeding it is decoration.
        failures = self.failures(["Sensor.SDA"], pull_up=False)
        self.assertEqual([f.rule for f in failures], ["i2c-pullups"])
        self.assertIn("nothing pulls it up", failures[0].detail)

    def test_a_name_that_is_neither_a_net_nor_a_pin_is_said(self):
        failures = self.failures(["Sensor.SCL"])
        self.assertIn("nothing of that name", failures[0].detail)

    def test_a_pin_on_more_than_one_net_is_searched_on_all_of_them(self):
        # A pad can sit on a NAMED net and be joined pin-to-pin to something else at the same
        # time — which is exactly the smart bin's shape, where SDA is a net and the pull-up
        # reaches the sensor's pad. Searching only the first net found the named one and missed
        # the resistor.
        circuit = self.circuit() + [
            {"type": "source_net", "source_net_id": "n_sda", "name": "SDA"},
            {"type": "source_trace", "source_trace_id": "t5",
             "connected_source_port_ids": ["p_s"], "connected_source_net_ids": ["n_sda"]},
        ]
        netlist = rules_check.Netlist(circuit)
        self.assertGreater(len(netlist.nets_of("Sensor", "SDA")), 1, "the fixture must span two nets")
        self.assertEqual(rules_check.check_i2c_pullups(netlist, ["Sensor.SDA"]), [])

    def test_a_net_name_still_works(self):
        # Both forms, because a hand-written board.tsx names its nets and the smart bin's does.
        circuit = self.circuit() + [
            {"type": "source_net", "source_net_id": "n_bus", "name": "SCL"},
            {"type": "source_port", "source_port_id": "p_s2", "source_component_id": "c_s", "name": "SCL"},
            {"type": "source_trace", "source_trace_id": "t4",
             "connected_source_port_ids": ["p_s2"], "connected_source_net_ids": ["n_bus"]},
        ]
        failures = rules_check.check_i2c_pullups(rules_check.Netlist(circuit), ["SCL"])
        self.assertIn("nothing pulls it up", failures[0].detail)



class EachRefusalHasItsCodeTest(unittest.TestCase):
    """P693: each could-not-run of compare carries its code (check_codes) in its reason, and the reason is the same str."""

    def test_each_reason_has_its_code(self):
        root = Path(tempfile.mkdtemp())
        circuit, rules = root / "circuit.json", root / "rules.json"
        steps = [(lambda: None, "no_circuit"),
                 (lambda: circuit.write_text("not json"), "no_rules_file"),
                 (lambda: rules.write_text("[]"), "rules_refused"),
                 (lambda: rules.write_text("{}"), "circuit_not_json"),
                 (lambda: circuit.write_text("[]"), "no_rule_stated")]
        fixes = {"no_circuit": "give the path of the built circuit, usually dist/board/circuit.json, or build the board first with /spark:build",
                 "no_rules_file": "give --rules the path of a rules file, or write .spark/rules.json with /spark:init",
                 "no_rule_stated": "ask the person which I2C lines and which pins must not float, name them in i2c_buses and must_not_float "
                                   "in the rules file, then run again"}
        for make, code in steps:
            make()
            with self.subTest(code=code):
                result = rules_check.compare(circuit, rules)
                self.assertEqual((result["status"], result["reason"].code), ("could-not-run", code))
                # P935 PR 4: three refusals carry the fix of their code; the other two carry none
                self.assertEqual(result.get("fix"), fixes.get(code))
        self.assertEqual(json.loads(json.dumps(result))["reason"], result["reason"], "the JSON holds the sentence alone")


class AStaleBuildIsRefusedTest(unittest.TestCase):
    def test_a_stale_build_is_could_not_run_with_read_built_s_sentence_and_code(self):
        with stale_circuit() as circuit:
            sentence = built_circuit.build_refusal(circuit)
            result = CompareDesign().run(str(circuit), outside=None).data
            self.assertEqual((result["status"], str(result["reason"]), result["reason"].code),
                             ("could-not-run", str(sentence), "built_from_other_requirements"))
            self.assertEqual(compare_design.main([str(circuit)]), 2)


if __name__ == "__main__":
    unittest.main()


# --- MVP ---
class ARulesFileThatIsRefusedIsCouldNotRunTest(unittest.TestCase):
    """P455: the raw read was an AttributeError for a list top level and an OSError for a file nobody can read; P454 adds a rule below its lowest."""

    def refused(self, text, unreadable=False):
        import os
        root = Path(tempfile.mkdtemp())
        (root / "circuit.json").write_text(json.dumps(circuit({"Btn": ["A", "B"]})))
        rules = root / "rules.json"
        rules.write_text(text)
        if unreadable:
            if os.geteuid() == 0:
                self.skipTest("root reads any file")
            rules.chmod(0)
        self.addCleanup(rules.chmod, 0o644)
        return root / "circuit.json", rules

    def test_a_list_top_level_and_a_rule_below_its_lowest_say_why(self):
        for text, sentence in (("[]", "%s: (top level) is not an object"),
                               ('{"fabrication": {"drill_step_mm": 0}}',
                                "%s: fabrication.drill_step_mm must be above 0; write a larger number, or remove the key to use the default")):
            with self.subTest(text=text):
                circuit_path, rules = self.refused(text)
                result = rules_check.compare(circuit_path, rules)
                self.assertEqual((result["status"], result["reason"]), ("could-not-run", sentence % rules))

    def test_a_file_nobody_can_read_names_the_file(self):
        circuit_path, rules = self.refused("{}", unreadable=True)
        result = rules_check.compare(circuit_path, rules)
        self.assertEqual(result["status"], "could-not-run")
        self.assertTrue(result["reason"].startswith("%s could not be read" % rules), result)

    def test_main_exits_2_with_the_reason_as_data(self):
        import contextlib
        import io
        circuit_path, rules = self.refused("[]")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = compare_design.main([str(circuit_path), "--rules", str(rules), "--json"])
        self.assertEqual((code, json.loads(out.getvalue())["reason"]), (compare_design.EXIT_FOR["could-not-run"], "%s: (top level) is not an object" % rules))


class AnInputPulledToASignalNetTest(unittest.TestCase):
    """P2116: Mcu.D3 joined to Drv.IN, and a resistor R from Drv.IN to the net under test."""

    @staticmethod
    def pulled_to(net, flag=None):
        elements = circuit({"Mcu": ["D3"], "Drv": ["IN"], "R": ["pin1", "pin2"]},
                           pin_to_pin=[("Mcu.D3", "Drv.IN"), ("Drv.IN", "R.pin1")], to_net=[(net, "R.pin2")], resistors=("R",))
        for element in elements:
            if flag and element.get("name") == net:
                element[flag] = True
        return elements

    def floats(self, elements, supply_nets=(), voltages=None, rules=None):
        return [(f.rule, f.subject, f.detail.split(" and ")[0].split(" at ")[0])
                for f in rules_check.run(elements, rules or {"must_not_float": [["Drv", "IN"]]}, supply_nets, voltages)]

    def test_an_input_pulled_to_a_signal_net_floats(self):
        # fails today: the build names SPEAKER_P a rail in the rules file, so the pin reads as held.
        rules = {"must_not_float": [["Drv", "IN"]], "physics": {"rails": {"SPEAKER_P": {}}}}
        self.assertEqual(self.floats(self.pulled_to("SPEAKER_P"), supply_nets={"V33"}, rules=rules),
                         [("floating-input", "Drv.IN", "joined to Mcu.D3, R.pin1")])

    def test_a_pull_down_to_a_ground_tscircuit_does_not_flag_holds(self):
        self.assertEqual(self.floats(self.pulled_to("GROUND")), [])

    def test_a_net_tscircuit_flags_as_power_holds_as_before(self):
        self.assertEqual(self.floats(self.pulled_to("V33", flag="is_power")), [])

    def test_an_input_pulled_to_a_flagged_signal_net_floats_once_the_records_name_supplies(self):
        # P2134, fails today: VSDA is flagged by its leading V, and the records name only V33.
        self.assertEqual(self.floats(self.pulled_to("VSDA", flag="is_power"), supply_nets={"V33"}),
                         [("floating-input", "Drv.IN", "joined to Mcu.D3, R.pin1")])

    def test_a_pin_on_two_nets_holds_by_either(self):
        elements = circuit({"Mcu": ["D3"], "Drv": ["IN"], "R": ["pin1", "pin2"]},
                           to_net=[("SIG_A", "Drv.IN"), ("SIG_B", "Drv.IN"), ("SIG_B", "R.pin1"), ("V33", "R.pin2"), ("SIG_A", "Mcu.D3")],
                           resistors=("R",))
        next(e for e in elements if e.get("name") == "V33")["is_power"] = True
        self.assertEqual(self.floats(elements), [])

    def test_a_lone_run_reads_no_records_so_an_unflagged_supply_does_not_hold(self):
        # P2116's change to compare_design alone: a false refusal, never a silent pass.
        self.assertEqual(self.floats(self.pulled_to("MOTOR6V")), [("floating-input", "Drv.IN", "joined to Mcu.D3, R.pin1")])

    def test_a_watched_pin_pulled_up_to_5v_is_refused(self):
        # fails today: the pin reads as held and no voltage is read.
        self.assertEqual(self.floats(self.pulled_to("V5V", flag="is_power"), voltages=(3.3, XIAO_VOLTS)),
                         [("floating-input", "Drv.IN", "pulled up to V5V")])
        self.assertEqual(self.floats(self.pulled_to("V33", flag="is_power"), voltages=(3.3, XIAO_VOLTS)), [])

    def test_a_watched_pin_wired_straight_to_5v_is_refused(self):
        # P2116's PR refuter: no resistor at all, so no far end, and 5 V sat on the GPIO in silence.
        elements = circuit({"Mcu": ["D3"], "Drv": ["IN"]}, to_net=[("V5V", "Mcu.D3"), ("V5V", "Drv.IN")])
        next(e for e in elements if e.get("name") == "V5V")["is_power"] = True
        self.assertEqual(self.floats(elements, voltages=(3.3, XIAO_VOLTS)), [("floating-input", "Drv.IN", "pulled up to V5V")])

    def test_a_watched_pin_pulled_to_a_net_with_no_voltage_is_unchecked(self):
        rules = {"must_not_float": [["Drv", "IN"], ["Mcu", "D3"]], "pulled_by_firmware": [["Mcu", "D3"]]}
        said = rules_check.unknown_pull_up_voltages(self.pulled_to("VCC", flag="is_power"), rules, (), (3.3, XIAO_VOLTS))
        self.assertEqual([(f.rule, f.subject) for f in said], [("floating-input", "Drv.IN")])
        self.assertIn("pulled up to VCC, whose voltage was not compared", said[0].detail)


class APinTheFirmwarePullsUpTest(unittest.TestCase):
    """P204: the board's internal pull-up holds the button, set by the firmware. A netlist can show only that it is wired."""

    def failures(self, wired):
        elements = circuit({"Mcu": ["D3"], "Btn": ["A", "B"]},
                           pin_to_pin=[("Mcu.D3", "Btn.A")] if wired else [], to_net=[("GND", "Btn.B")])
        return rules_check.run(elements, {"pulled_by_firmware": [["Btn", "A"]]})

    def test_a_wired_pin_the_firmware_pulls_up_holds(self):
        self.assertEqual(self.failures(wired=True), [])

    def test_a_rule_written_before_the_firmware_pulled_it_does_not_fail_it(self):
        # A project initialised before P204 still lists the pin under must_not_float; init --force adds, never removes.
        elements = circuit({"Mcu": ["D3"], "Btn": ["A", "B"]}, pin_to_pin=[("Mcu.D3", "Btn.A")], to_net=[("GND", "Btn.B")])
        rules = {"must_not_float": [["Btn", "A"]], "pulled_by_firmware": [["Btn", "A"]]}
        self.assertEqual(rules_check.run(elements, rules), [])

    def test_a_pin_the_firmware_pulls_up_still_must_be_wired(self):
        self.assertEqual([(f.subject, f.detail) for f in self.failures(wired=False)], [("Btn.A", "connects to nothing")])


class APullUpToASupplyNetTest(unittest.TestCase):
    """P1898: Mcu.SDA joined pin to pin to Sensor.SDA, and a resistor Rpu from Sensor.SDA to the net under test."""

    @staticmethod
    def board(net, flagged=()):
        elements = circuit({"Mcu": ["SDA"], "Sensor": ["SDA"], "Rpu": ["pin1", "pin2"]},
                           pin_to_pin=[("Mcu.SDA", "Sensor.SDA"), ("Sensor.SDA", "Rpu.pin1")],
                           to_net=[(net, "Rpu.pin2")], resistors=("Rpu",))
        for element in elements:
            if element.get("name") in flagged:
                element["is_power"] = True
        return elements

    def test_a_pull_up_to_a_supply_the_records_name_counts(self):
        # fails today: MOTOR6V is not flagged and `run` takes no supply_nets.
        elements = self.board("MOTOR6V")
        rules = {"i2c_buses": ["Sensor.SDA"]}
        self.assertEqual(rules_check.run(elements, rules, supply_nets={"MOTOR6V"}), [])
        self.assertIn("nothing pulls it up", rules_check.run(elements, rules)[0].detail)

    def test_a_pull_up_to_a_signal_net_tscircuit_flags_as_power_is_none_once_the_records_name_supplies(self):
        # P2134, fails today: VSDA is flagged by its leading V, and the records name only V33.
        failures = rules_check.run(self.board("VSDA", flagged=("VSDA",)), {"i2c_buses": ["Sensor.SDA"]}, supply_nets={"V33"})
        self.assertIn("nothing pulls it up", failures[0].detail)

    def test_a_resistor_to_a_named_signal_net_is_no_pull_up(self):
        # guard: passes today. MOTOR_SENSE is a rail of the rules file, but no record's power pin sits on it.
        failures = rules_check.run(self.board("MOTOR_SENSE"), {"i2c_buses": ["Sensor.SDA"]}, supply_nets={"V33"})
        self.assertIn("nothing pulls it up", failures[0].detail)

    def test_a_pull_down_to_a_flagged_ground_is_no_pull_up_even_if_named(self):
        # guard: today's code gives the same verdict; the call errors today only because the argument is new.
        failures = rules_check.run(self.board("GND"), {"i2c_buses": ["Sensor.SDA"]}, supply_nets={"GND"})
        self.assertIn("nothing pulls it up", failures[0].detail)

    def test_a_series_resistor_on_a_line_tscircuit_takes_for_power_is_no_pull_up(self):
        """
        Fails today: the series resistor counts and the line passes. The fixture: (1) the line's own net is named VSDA,
        which tscircuit flags as power by its leading V, so `is_power` is set on it; (2) the one resistor runs from VSDA
        to a net that holds only its other pin and Dev.IN, so it is in series; (3) no other resistor is on the line.
        """
        elements = circuit({"Mcu": ["SDA"], "Sensor": ["SDA"], "Rs": ["pin1", "pin2"], "Dev": ["IN"]},
                           pin_to_pin=[("Rs.pin2", "Dev.IN")], to_net=[("VSDA", "Mcu.SDA"), ("VSDA", "Sensor.SDA"), ("VSDA", "Rs.pin1")],
                           resistors=("Rs",))
        for element in elements:
            if element.get("name") == "VSDA":
                element["is_power"] = True
        failures = rules_check.check_i2c_pullups(rules_check.Netlist(elements), ["VSDA"])
        self.assertIn("nothing pulls it up", failures[0].detail)

    def test_a_pull_up_to_an_unflagged_supply_with_no_voltage_is_named_as_unchecked(self):
        # P1898's line, in P2115's words: MOTOR6V's voltage is stated by no record.
        rules = {"i2c_buses": ["Sensor.SDA"]}
        said = rules_check.unknown_pull_up_voltages(self.board("MOTOR6V"), rules, {"MOTOR6V"}, (3.3, LOGIC_RAIL))
        self.assertEqual([f.rule for f in said], ["i2c-pullups"])
        self.assertIn("pulled up to MOTOR6V, whose voltage was not compared", said[0].detail)
        self.assertEqual(rules_check.unknown_pull_up_voltages(self.board("V33"), rules, {"V33"}, (3.3, LOGIC_RAIL)), [])


#: The voltages of the XIAO's records (`power_rails.supply_volts`): its 3V3 pad holds V33, its 5V pad expects 5 V.
LOGIC_RAIL = {"V33": {"held": 3.3, "expected": None, "unverified": []}}
XIAO_VOLTS = dict(LOGIC_RAIL, V5V={"held": None, "expected": 5.0, "unverified": ["Mcu.5V's vbus_volts"]})


class APullUpAboveTheLogicVoltageTest(unittest.TestCase):
    """P2115: the voltage of the net a pull-up reaches, from the records, against the board's power.io_volts."""
    RULES = {"i2c_buses": ["Sensor.SDA"]}

    def said(self, net, voltages, supply_nets=()):
        elements = APullUpToASupplyNetTest.board(net, flagged=(net,))
        return ([(f.detail, f.fix) for f in rules_check.run(elements, self.RULES, supply_nets, voltages)],
                [f.detail for f in rules_check.unknown_pull_up_voltages(elements, self.RULES, supply_nets, voltages)])

    def test_a_pull_up_to_5v_is_refused_in_one_sentence(self):
        # fails today: V5V is flagged as power, so the line passes.
        refused, unknown = self.said("V5V", (3.3, XIAO_VOLTS))
        self.assertEqual(refused, [("pulled up to V5V at 5 V, above the board's 3.3 V logic, so 5 V reaches the pin "
                                    "(no record verifies it: Mcu.5V's vbus_volts)", "move the pull-up to V33, the board's 3.3 V rail")])
        self.assertEqual(unknown, [])

    def test_a_pull_up_to_the_logic_rail_passes(self):
        self.assertEqual(self.said("V33", (3.3, XIAO_VOLTS)), ([], []))

    def test_a_flagged_net_with_no_voltage_is_unchecked_never_passed(self):
        # fails today: a net tscircuit flags as power, whose voltage no record states, gets no line.
        refused, unknown = self.said("VCC", (3.3, XIAO_VOLTS))
        self.assertEqual(refused, [])
        self.assertEqual(unknown, ["pulled up to VCC, whose voltage was not compared with the board's logic voltage: "
                                   "no record states its voltage"])

    def test_an_input_s_figure_alone_never_passes_a_net(self):
        refused, unknown = self.said("V5V", (3.3, {"V5V": {"held": None, "expected": 3.3, "unverified": []}}))
        self.assertEqual(refused, [])
        self.assertIn("pulled up to V5V", unknown[0])

    def test_no_logic_voltage_or_no_design_is_unchecked(self):
        for net, voltages, why in (("V5V", (None, XIAO_VOLTS), "the board's record states no power.io_volts"),
                                   ("V33", (None, XIAO_VOLTS), "the board's record states no power.io_volts"),
                                   ("V33", (None, None), "no requirements file of the project describes this circuit")):
            with self.subTest(net=net, why=why):
                refused, unknown = self.said(net, voltages)
                self.assertEqual(refused, [])
                self.assertTrue(unknown[0].endswith(why), unknown)

    def test_no_project_compares_nothing_as_before(self):
        self.assertEqual(self.said("V5V", None), ([], []))

    def test_one_line_pulled_to_a_known_and_an_unknown_net_gets_both(self):
        elements = circuit({"Mcu": ["SDA"], "Sensor": ["SDA"], "Ra": ["pin1", "pin2"], "Rb": ["pin1", "pin2"]},
                           pin_to_pin=[("Mcu.SDA", "Sensor.SDA"), ("Sensor.SDA", "Ra.pin1"), ("Sensor.SDA", "Rb.pin1")],
                           to_net=[("V5V", "Ra.pin2"), ("MOTOR6V", "Rb.pin2")], resistors=("Ra", "Rb"))
        next(e for e in elements if e.get("name") == "V5V")["is_power"] = True
        refused = rules_check.run(elements, self.RULES, {"MOTOR6V", "V5V"}, (3.3, XIAO_VOLTS))
        unknown = rules_check.unknown_pull_up_voltages(elements, self.RULES, {"MOTOR6V", "V5V"}, (3.3, XIAO_VOLTS))
        self.assertEqual([f.detail.split(" at ")[0] for f in refused], ["pulled up to V5V"])
        self.assertEqual([f.detail.split(",")[0] for f in unknown], ["pulled up to MOTOR6V"])


def led_board_with_a_pull_up_to_5v(component, pin, rules):
    """check_all's inputs for the button and LED board on the library XIAO, with `component.pin` pulled up through a
    4.7 kohm resistor to a V5V net that tscircuit flags as power, and `rules` as its rules file (P2115, P2116)."""
    project = ROOT / "tests/data/breadboard/button-light-xiao-library"
    elements = json.loads((project / "dist/board/circuit.json").read_text())
    added = circuit({component: [pin], "Rpu": ["pin1", "pin2"]}, pin_to_pin=[("%s.%s" % (component, pin), "Rpu.pin1")], resistors=("Rpu",))
    elements += json.loads(re.sub(r"source_(component|port)_(\d)", r"added_\1_\2", json.dumps(added)))
    next(e for e in elements if e.get("name") == "Rpu")["resistance"] = 4700
    elements += [{"type": "source_net", "source_net_id": "net_v5v", "name": "V5V", "is_power": True},
                 {"type": "source_trace", "source_trace_id": "t_rpu", "connected_source_port_ids": ["added_port_1_1"],
                  "connected_source_net_ids": ["net_v5v"]}]
    folder = Path(tempfile.mkdtemp())
    (folder / "circuit.json").write_text(json.dumps(elements))
    (folder / "rules.json").write_text(json.dumps(rules))
    return {"circuit": str(folder / "circuit.json"), "rules": str(folder / "rules.json"), "project": str(project)}


class ASupplyNetTest(unittest.TestCase):
    def test_a_side_of_a_driven_pair_and_a_ground_are_no_supply(self):
        # P1898, fails today (no function): the motor's rail is a supply; ground, a speaker's two sides and their pair are not.
        board = loader.load(ROOT / "tests/data/breadboard/button-light/requirements.json").board
        parts = [{"name": "Motor", "power": [{"pin": "VCC", "rail": "motor", "direction": "in"}]},
                 {"name": "Motor", "power": [{"pin": "GND", "rail": "ground", "direction": "in"}]},
                 {"name": "Amp", "power": [{"pin": "OUT_P", "rail": "speaker", "direction": "out", "polarity": "+"}]},
                 {"name": "Terminal", "power": [{"pin": "SPK_P", "rail": "speaker", "direction": "in", "polarity": "+"}]}]
        design = loader.Design(None, None, None, board, parts, None, None)
        supplies = power_rails.supply_nets(design)
        self.assertIn("MOTOR6V", supplies)
        self.assertTrue({"GND", "SPEAKER_P", "SPEAKER"}.isdisjoint(supplies))
        self.assertEqual(power_rails.supply_nets(None), ())

    def test_check_all_refuses_a_watched_pin_pulled_up_to_5v(self):
        # P2116, fails today: the pin reads as held by V5V and no voltage is read.
        inputs = led_board_with_a_pull_up_to_5v("Drv", "IN", {"must_not_float": [["Drv", "IN"]]})
        said = next(c for c in check.CHECKS if c.name == "rules-vs-netlist").run(inputs)
        self.assertEqual(said["problems"], ["[floating-input] Drv.IN: pulled up to V5V at 5 V, above the board's 3.3 V logic, "
                                            "so 5 V reaches the pin (no record verifies it: Mcu.5V's vbus_volts)"], said)

    def test_the_xiao_records_give_its_rails_voltages(self):
        # P2115, fails today (no function): the 3V3 pad holds V33 at io_volts, the 5V pad expects vbus_volts, unverified.
        board = json.loads((ROOT / "boards/xiao-esp32-c6.json").read_text())
        design = loader.Design(None, None, None, board, [], None, None)
        self.assertEqual(power_rails.supply_volts(design), XIAO_VOLTS)
        self.assertEqual(power_rails.logic_volts(design), 3.3)
        self.assertEqual((power_rails.supply_volts(None), power_rails.logic_volts(None)), (None, None))
        sensor = {"name": "Sensor", "facts": {"vin_volts": {"value": 5.0, "verified": True}},
                  "power": [{"pin": "VIN", "rail": "logic", "direction": "in", "volts": "vin_volts"}]}
        on_one_net = power_rails.supply_volts(loader.Design(None, None, None, board, [sensor], None, None))["V33"]
        self.assertEqual(on_one_net, {"held": 3.3, "expected": 5.0, "unverified": []})

    def test_check_all_refuses_a_pull_up_to_5v_on_the_led_board(self):
        # P2115's "Value proven by", fails today: the button and LED board on the library XIAO, an I2C sensor pulled up to V5V.
        inputs = led_board_with_a_pull_up_to_5v("Sensor", "SDA", {"i2c_buses": ["Sensor.SDA"]})
        rules_vs_netlist = next(c for c in check.CHECKS if c.name == "rules-vs-netlist")
        without_project = rules_vs_netlist.run(dict(inputs, project=None))
        self.assertEqual((without_project["problems"], without_project["unchecked"]), ([], []), without_project)
        said = rules_vs_netlist.run(inputs)
        self.assertEqual(said["problems"], ["[i2c-pullups] Sensor.SDA: pulled up to V5V at 5 V, above the board's 3.3 V logic, "
                                            "so 5 V reaches the pin (no record verifies it: Mcu.5V's vbus_volts)"], said)

    def test_check_all_times_the_pull_up_and_says_its_voltage_is_unread(self):
        # P1898, fails today: rules says "nothing pulls it up" and physics has no line for Sensor.SDA.
        motor = ROOT / "tests/data/breadboard/motor"
        elements = json.loads((motor / "dist/board/circuit.json").read_text())
        net_id = next(e["source_net_id"] for e in elements if e.get("name") == "MOTOR6V")
        added = circuit({"Sensor": ["SDA"], "Rpu": ["pin1", "pin2"]}, pin_to_pin=[("Sensor.SDA", "Rpu.pin1")], resistors=("Rpu",))
        elements += json.loads(re.sub(r"source_(component|port)_(\d)", r"added_\1_\2", json.dumps(added)))
        next(e for e in elements if e.get("name") == "Rpu")["resistance"] = 10000
        elements.append({"type": "source_trace", "source_trace_id": "t_rpu", "connected_source_port_ids": ["added_port_1_1"],  # Rpu.pin2
                         "connected_source_net_ids": [net_id]})
        folder = Path(tempfile.mkdtemp())
        (folder / "circuit.json").write_text(json.dumps(elements))
        (folder / "rules.json").write_text(json.dumps({"i2c_buses": ["Sensor.SDA"], "physics": {
            "i2c_hz": 400000, "i2c_bus_capacitance_pf": 100, "rails": {}}}))
        inputs = {"circuit": str(folder / "circuit.json"), "rules": str(folder / "rules.json"), "project": str(motor)}
        results = {c.name: c.run(inputs) for c in check.CHECKS if c.name in ("rules-vs-netlist", "physics")}
        self.assertEqual(results["rules-vs-netlist"]["status"], "could-not-run", results)
        self.assertEqual(results["rules-vs-netlist"]["problems"], [])
        self.assertIn("MOTOR6V", "".join(results["rules-vs-netlist"]["unchecked"]))
        self.assertIn("847 ns", "".join(results["physics"]["problems"]), results["physics"])
