import unittest
from xml.etree import ElementTree as ET

from core.model import Circuit, Component, Wire
from core.simaticml import SimaticMLExportError, generate_simaticml


def component(component_id, component_type, tag="", x=0, y=0):
    return Component(component_id, component_type, x, y, tag)


def wire(source, source_port, destination, destination_port):
    return Wire((source, source_port), (destination, destination_port))


def elements_named(root, name):
    return [element for element in root.iter() if element.tag.split("}")[-1] == name]


class SimaticMLExportTests(unittest.TestCase):
    def test_linear_rung_exports_v18_fc_and_interface_aliases(self):
        circuit = Circuit(
            components=[
                component("left", "RAIL_L"),
                component("start", "NO", "I0.0", x=100),
                component("stop", "NC", "I0.1", x=200),
                component("motor", "COIL", "Q0.0", x=300),
                component("right", "RAIL_R", x=400),
            ],
            wires=[
                wire("left", "out", "start", "in"),
                wire("start", "out", "stop", "in"),
                wire("stop", "out", "motor", "in"),
                wire("motor", "out", "right", "in"),
            ],
        )

        root = ET.fromstring(generate_simaticml(circuit))

        self.assertEqual("V18", elements_named(root, "Engineering")[0].get("version"))
        self.assertEqual("LAD", elements_named(root, "ProgrammingLanguage")[0].text)
        namespaces = {
            element.tag.split("}")[0].lstrip("{")
            for element in elements_named(root, "FlgNet") + elements_named(root, "Sections")
        }
        self.assertEqual({
            "http://www.siemens.com/automation/Openness/SW/Interface/v5",
            "http://www.siemens.com/automation/Openness/SW/NetworkSource/FlgNet/v4",
        }, namespaces)
        self.assertEqual(
            ["Contact", "Contact", "Coil"],
            [part.get("Name") for part in elements_named(root, "Part")],
        )
        coil = next(
            part for part in elements_named(root, "Part")
            if part.get("Name") == "Coil"
        )
        self.assertFalse(any(
            any(
                connection.tag.split("}")[-1] == "NameCon"
                and connection.get("UId") == coil.get("UId")
                and connection.get("Name") == "out"
                for connection in wire
            )
            and any(connection.tag.split("}")[-1] == "Powerrail" for connection in wire)
            for wire in elements_named(root, "Wire")
        ))
        self.assertTrue(any(
            any(connection.tag.split("}")[-1] == "Powerrail" for connection in wire)
            and any(
                connection.tag.split("}")[-1] == "NameCon"
                and connection.get("Name") == "in"
                for connection in wire
            )
            for wire in elements_named(root, "Wire")
        ))
        members = {member.get("Name") for member in elements_named(root, "Member")}
        self.assertEqual({"I0_0", "I0_1", "Q0_0", "Ret_Val"}, members)
        self.assertTrue(any(
            negated.get("Name") == "operand"
            for negated in elements_named(root, "Negated")
        ))
        document_ids = [
            element.get("ID") for element in root.iter() if element.get("ID") is not None
        ]
        self.assertEqual(len(document_ids), len(set(document_ids)))

        flgnet = elements_named(root, "FlgNet")[0]
        defining_uids = [
            element.get("UId")
            for element in flgnet.iter()
            if element.tag.split("}")[-1] in ("Access", "Part", "Wire")
        ]
        self.assertEqual(len(defining_uids), len(set(defining_uids)))

    def test_parallel_contacts_export_as_or_gate(self):
        circuit = Circuit(
            components=[
                component("left", "RAIL_L"),
                component("first", "NO", "I0.0", x=100),
                component("second", "NO", "I0.1", x=100, y=80),
                component("coil", "COIL", "Q0.0", x=240, y=40),
                component("right", "RAIL_R", x=340),
            ],
            wires=[
                wire("left", "out", "first", "in"),
                wire("left", "out", "second", "in"),
                wire("first", "out", "coil", "in"),
                wire("second", "out", "coil", "in"),
                wire("coil", "out", "right", "in"),
            ],
        )

        root = ET.fromstring(generate_simaticml(circuit))

        gates = [part for part in elements_named(root, "Part") if part.get("Name") == "O"]
        self.assertEqual(1, len(gates))
        cardinality = elements_named(gates[0], "TemplateValue")
        self.assertEqual("2", cardinality[0].text)

    def test_unsupported_components_fail_with_actionable_error(self):
        circuit = Circuit(components=[
            component("timer1", "TON", "T1"),
        ])

        with self.assertRaisesRegex(SimaticMLExportError, "timer1 \\(TON\\)"):
            generate_simaticml(circuit)

    def test_tag_alias_collisions_are_rejected(self):
        circuit = Circuit(components=[
            component("left", "RAIL_L"),
            component("input1", "NO", "I0.0"),
            component("input2", "NO", "I0_0"),
            component("coil", "COIL", "Q0.0"),
            component("right", "RAIL_R"),
        ])

        with self.assertRaisesRegex(SimaticMLExportError, "același nume de pin"):
            generate_simaticml(circuit)


if __name__ == "__main__":
    unittest.main()
