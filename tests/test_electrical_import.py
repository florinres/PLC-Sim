import unittest

from core.electrical_import import build_motor_start_stop_circuit
from core.validation import duplicate_output_tags
from simulator.engine import Engine


class ElectricalSchematicImportTests(unittest.TestCase):
    def test_builds_motor_start_stop_ladder_with_holding_branch(self):
        circuit = build_motor_start_stop_circuit("%I0.2", "I0.0", "I0.1", "%Q0.0")
        components = {component.id: component for component in circuit.components}
        wires = {(wire.src, wire.dst) for wire in circuit.wires}

        self.assertEqual(components["overload"].type, "NC")
        self.assertEqual(components["overload"].tag, "I0.2")
        self.assertEqual(components["stop"].type, "NC")
        self.assertEqual(components["start"].type, "NO")
        self.assertEqual(components["motor"].type, "COIL")
        self.assertEqual(components["motor"].tag, "Q0.0")
        self.assertEqual(components["holding"].tag, "Q0.0")
        self.assertIn((("branch_start", "out"), ("start", "in")), wires)
        self.assertIn((("branch_start", "out"), ("holding", "in")), wires)
        self.assertIn((("start", "out"), ("branch_join", "in")), wires)
        self.assertIn((("holding", "out"), ("branch_join", "in")), wires)
        self.assertEqual(duplicate_output_tags(circuit), {})

    def test_rejects_missing_or_duplicate_addresses(self):
        with self.assertRaises(ValueError):
            build_motor_start_stop_circuit("I0.2", "", "I0.1", "Q0.0")
        with self.assertRaises(ValueError):
            build_motor_start_stop_circuit("I0.2", "I0.2", "I0.1", "Q0.0")

    def test_motor_stays_on_after_start_and_stops_with_stop_input(self):
        circuit = build_motor_start_stop_circuit("I0.2", "I0.0", "I0.1", "Q0.0")
        engine = Engine(circuit)

        engine.set_bool("I0.1", True)
        engine.scan(0.1)
        self.assertTrue(engine.vars["Q0.0"])

        engine.set_bool("I0.1", False)
        engine.scan(0.1)
        self.assertTrue(engine.vars["Q0.0"])

        engine.set_bool("I0.0", True)
        engine.scan(0.1)
        self.assertFalse(engine.vars["Q0.0"])


if __name__ == "__main__":
    unittest.main()
