import unittest

from core.library import COMPONENT_TYPES
from core.model import Circuit, Component, Wire
from simulator.engine import Engine, SUPPORTED_LOGIC


def component(component_id, component_type, tag="", params=None, x=0, y=0):
    return Component(component_id, component_type, x, y, tag, params or {})


def wire(source, source_port, destination, destination_port):
    return Wire((source, source_port), (destination, destination_port))


class ComponentLibraryTests(unittest.TestCase):
    def test_every_library_logic_is_implemented(self):
        implemented = {spec["logic"] for spec in COMPONENT_TYPES.values()}
        self.assertEqual(set(), implemented - SUPPORTED_LOGIC)

    def test_library_has_extended_component_set(self):
        self.assertGreaterEqual(len(COMPONENT_TYPES), 120)
        self.assertIn("FLOW_NO", COMPONENT_TYPES)
        self.assertIn("AND4", COMPONENT_TYPES)
        self.assertIn("SQRT", COMPONENT_TYPES)


class AdvancedLogicTests(unittest.TestCase):
    def test_four_input_logic_gates(self):
        circuit = Circuit(
            components=[
                component("p1", "PWR_24V", x=0),
                component("p2", "PWR_24V", x=0, y=40),
                component("p3", "PWR_24V", x=0, y=80),
                component("p4", "PWR_24V", x=0, y=120),
                component("and4", "AND4", x=120),
                component("or4", "OR4", x=120, y=120),
                component("nand4", "NAND4", x=120, y=240),
            ],
            wires=[
                wire("p1", "out", "and4", "IN1"),
                wire("p2", "out", "and4", "IN2"),
                wire("p3", "out", "and4", "IN3"),
                wire("p4", "out", "and4", "IN4"),
                wire("p1", "out", "or4", "IN1"),
                wire("p1", "out", "nand4", "IN1"),
                wire("p2", "out", "nand4", "IN2"),
                wire("p3", "out", "nand4", "IN3"),
                wire("p4", "out", "nand4", "IN4"),
            ],
        )

        engine = Engine(circuit)

        self.assertTrue(engine.signals[("and4", "Q")])
        self.assertTrue(engine.signals[("or4", "Q")])
        self.assertFalse(engine.signals[("nand4", "Q")])

    def test_extended_math_operations(self):
        circuit = Circuit(
            components=[
                component("power", "PWR_24V"),
                component("sqrt", "SQRT", params={"IN": "9", "OUT": "MD0"}),
                component("pow", "POW", params={"IN1": "3", "IN2": "2", "OUT": "MD2"}),
                component("avg", "AVG", params={"IN1": "1", "IN2": "2", "IN3": "6", "OUT": "MD4"}),
                component("round", "ROUND", params={"IN": "2.6", "OUT": "MW0"}),
                component("add3", "ADD3", params={"IN1": "2", "IN2": "3", "IN3": "4", "OUT": "MW2"}),
                component("min3", "MIN3", params={"IN1": "8", "IN2": "3", "IN3": "5", "OUT": "MW4"}),
                component("max3", "MAX3", params={"IN1": "8", "IN2": "3", "IN3": "5", "OUT": "MW6"}),
                component("clamp", "CLAMP", params={"MIN": "0", "IN": "150", "MAX": "100", "OUT": "MW8"}),
            ],
            wires=[
                wire("power", "out", block, "EN")
                for block in ("sqrt", "pow", "avg", "round", "add3", "min3", "max3", "clamp")
            ],
        )

        engine = Engine(circuit)

        self.assertEqual(3, engine.vars["MD0"])
        self.assertEqual(9, engine.vars["MD2"])
        self.assertEqual(3, engine.vars["MD4"])
        self.assertEqual(3, engine.vars["MW0"])
        self.assertEqual(9, engine.vars["MW2"])
        self.assertEqual(3, engine.vars["MW4"])
        self.assertEqual(8, engine.vars["MW6"])
        self.assertEqual(100, engine.vars["MW8"])

    def test_negative_sqrt_disables_output(self):
        circuit = Circuit(
            components=[
                component("power", "PWR_24V"),
                component("sqrt", "SQRT", params={"IN": "-1", "OUT": "MD0"}),
            ],
            wires=[wire("power", "out", "sqrt", "EN")],
        )

        engine = Engine(circuit)

        self.assertFalse(engine.active["sqrt"])
        self.assertEqual(0, engine.vars["MD0"])

    def test_tonr_retains_time_until_reset(self):
        circuit = Circuit(
            components=[
                component("power", "PWR_24V"),
                component("reset", "NO", tag="R"),
                component("timer", "TONR", tag="T1", params={"PT": "T#200ms"}),
            ],
            wires=[
                wire("power", "out", "timer", "IN"),
                wire("power", "out", "reset", "in"),
                wire("reset", "out", "timer", "R"),
            ],
        )

        engine = Engine(circuit)
        engine.scan(0.1)
        engine.scan(0.1)
        self.assertTrue(engine.vars["T1.Q"])

        engine.set_bool("R", True)
        engine.scan(0.1)
        self.assertFalse(engine.vars["T1.Q"])
        self.assertEqual(0, engine.vars["T1.ET"])

    def test_word_operations_accept_plc_hex_literals(self):
        circuit = Circuit(
            components=[
                component("power", "PWR_24V"),
                component("and", "AND_W", params={"IN1": "MW0", "IN2": "16#00FF", "OUT": "MW2"}),
                component("or", "OR_W", params={"IN1": "MW0", "IN2": "16#0001", "OUT": "MW4"}),
            ],
            wires=[
                wire("power", "out", "and", "EN"),
                wire("power", "out", "or", "EN"),
            ],
        )

        engine = Engine(circuit)
        engine.set_var("MW0", "0x1234")
        engine.scan(0)

        self.assertEqual(0x34, engine.vars["MW2"])
        self.assertEqual(0x1235, engine.vars["MW4"])


class TraceTests(unittest.TestCase):
    def test_trace_reports_current_input_and_output_signals(self):
        circuit = Circuit(
            components=[
                component("power", "PWR_24V"),
                component("contact", "NO", tag="I0.0"),
                component("coil", "COIL", tag="Q0.0"),
            ],
            wires=[
                wire("power", "out", "contact", "in"),
                wire("contact", "out", "coil", "in"),
            ],
        )
        engine = Engine(circuit)

        initial = engine.trace_text("contact")
        self.assertIn("in=1 (power.out=1)", initial)
        self.assertIn("out=0", initial)
        self.assertIn("I0.0=0", initial)

        engine.set_bool("I0.0", True)
        engine.scan(0)
        updated = engine.trace_text("contact")
        self.assertIn("out=1", updated)
        self.assertIn("I0.0=1", updated)


if __name__ == "__main__":
    unittest.main()
