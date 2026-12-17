import unittest

from core.model import Circuit, Component
from core.validation import duplicate_output_tags


class DuplicateOutputTagTests(unittest.TestCase):
    def test_reused_contact_tags_are_allowed(self):
        circuit = Circuit(components=[
            Component("contact1", "NO", 0, 0, "I0.0"),
            Component("contact2", "NC", 0, 40, "I0.0"),
        ])

        self.assertEqual({}, duplicate_output_tags(circuit))

    def test_duplicate_output_tags_are_reported(self):
        circuit = Circuit(components=[
            Component("coil1", "COIL", 0, 0, "Q0.0"),
            Component("lamp1", "LAMP", 0, 40, "Q0.0"),
        ])

        self.assertEqual({"Q0.0": ["coil1", "lamp1"]}, duplicate_output_tags(circuit))

    def test_contact_reference_does_not_conflict_with_output_tag(self):
        circuit = Circuit(components=[
            Component("contact1", "NO", 0, 0, "Q0.0"),
            Component("coil1", "COIL", 0, 40, "Q0.0"),
        ])

        self.assertEqual({}, duplicate_output_tags(circuit))


if __name__ == "__main__":
    unittest.main()
