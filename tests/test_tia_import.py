import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from unittest.mock import Mock, patch

from core.simaticml import generate_simaticml
from core.io import load_circuit
from tools.import_simaticml_v18 import (
    TiaImportError,
    create_empty_lad_fc_xml,
    create_lad_fc_in_open_tia,
    delete_block_from_open_tia,
    list_blocks_in_open_tia,
    read_simaticml_fc,
)


def _target_stub(project, plc, import_options_type=None, file_info_type=None):
    return SimpleNamespace(
        tia=None,
        project=project,
        plc=plc,
        import_options_type=import_options_type,
        file_info_type=file_info_type,
        resolver=None,
    )


class SimaticMLImportValidationTests(unittest.TestCase):
    def test_reads_generated_v18_fc_name(self):
        circuit = load_circuit("circuits/exemplu_export_v18.json")
        xml = generate_simaticml(circuit)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "sample.xml"
            path.write_text(xml, encoding="utf-8")

            self.assertEqual("PLC_Sim", read_simaticml_fc(path))

    def test_rejects_non_v18_xml(self):
        xml = (
            '<Document><Engineering version="V17"/>'
            '<SW.Blocks.FC><AttributeList><Name>Block</Name></AttributeList>'
            '</SW.Blocks.FC></Document>'
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "old.xml"
            path.write_text(xml, encoding="utf-8")

            with self.assertRaisesRegex(TiaImportError, "Este necesar SimaticML V18"):
                read_simaticml_fc(path)

    def test_rejects_non_fc_xml(self):
        xml = '<Document><Engineering version="V18"/><SW.Blocks.FB /></Document>'
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "fb.xml"
            path.write_text(xml, encoding="utf-8")

            with self.assertRaisesRegex(TiaImportError, "nu conține un bloc FC"):
                read_simaticml_fc(path)

    def test_creates_empty_lad_fc_xml(self):
        xml = create_empty_lad_fc_xml("FC_LAD_1", 3)
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "empty.xml"
            path.write_text(xml, encoding="utf-8")

            self.assertEqual("FC_LAD_1", read_simaticml_fc(path))

        root = ET.fromstring(xml)
        self.assertEqual("3", root.findtext("SW.Blocks.FC/AttributeList/Number"))
        self.assertEqual(
            "LAD", root.findtext("SW.Blocks.FC/AttributeList/ProgrammingLanguage")
        )
        flgnet = root.find(".//{*}FlgNet")
        self.assertIsNotNone(flgnet)
        self.assertEqual([], list(flgnet.find("{*}Parts")))
        self.assertEqual([], list(flgnet.find("{*}Wires")))

    def test_rejects_empty_lad_fc_name(self):
        with self.assertRaisesRegex(TiaImportError, "Numele blocului nu poate fi gol"):
            create_empty_lad_fc_xml("   ", 1)

    def test_create_fc_imports_with_next_block_number(self):
        class FakeBlocks:
            def __init__(self):
                self.items = [
                    SimpleNamespace(Name="OB1", Number=1, ProgrammingLanguage="LAD"),
                    SimpleNamespace(Name="FC_3", Number=3, ProgrammingLanguage="LAD"),
                ]
                self.import_options = None

            def __iter__(self):
                return iter(self.items)

            def Find(self, name):
                return next((block for block in self.items if block.Name == name), None)

            def Import(self, file_info, options):
                self.import_options = options
                root = ET.parse(file_info).getroot()
                name = root.findtext("SW.Blocks.FC/AttributeList/Name")
                number = int(root.findtext("SW.Blocks.FC/AttributeList/Number"))
                block = SimpleNamespace(
                    Name=name,
                    Number=number,
                    ProgrammingLanguage="LAD",
                )
                self.items.append(block)
                return [block]

        blocks = FakeBlocks()
        plc = SimpleNamespace(
            Name="PLC_1",
            BlockGroup=SimpleNamespace(Blocks=blocks),
        )
        project = SimpleNamespace(Name="Project1")
        import_options = SimpleNamespace()
        setattr(import_options, "None", "no-import-options")
        with patch(
            "tools.import_simaticml_v18._open_tia_target",
            return_value=_target_stub(
                project, plc, import_options, lambda path: path
            ),
        ):
            result = create_lad_fc_in_open_tia("FC_LAD_4")

        self.assertEqual(("Project1", "PLC_1", ["FC_LAD_4"]), result)
        self.assertEqual(4, blocks.Find("FC_LAD_4").Number)
        self.assertEqual("no-import-options", blocks.import_options)

    def test_create_fc_refuses_to_replace_an_existing_block(self):
        blocks = Mock()
        blocks.Find.return_value = object()
        plc = SimpleNamespace(
            Name="PLC_1",
            BlockGroup=SimpleNamespace(Blocks=blocks),
        )
        project = SimpleNamespace(Name="Project1")
        with patch(
            "tools.import_simaticml_v18._open_tia_target",
            return_value=_target_stub(project, plc),
        ):
            with self.assertRaisesRegex(TiaImportError, "există deja"):
                create_lad_fc_in_open_tia("FC_LAD_1")

        blocks.Import.assert_not_called()

    def test_lists_open_plc_blocks(self):
        blocks = [
            SimpleNamespace(Name="FC_A", Number=2, ProgrammingLanguage="LAD"),
            SimpleNamespace(Name="FC_B", Number=1, ProgrammingLanguage="SCL"),
        ]
        plc = SimpleNamespace(
            Name="PLC_1",
            BlockGroup=SimpleNamespace(Blocks=blocks),
        )
        project = SimpleNamespace(Name="Project1")
        with patch(
            "tools.import_simaticml_v18._open_tia_target",
            return_value=_target_stub(project, plc),
        ):
            result = list_blocks_in_open_tia()

        self.assertEqual(
            ("Project1", "PLC_1", [("FC_B", 1, "SCL"), ("FC_A", 2, "LAD")]),
            result,
        )

    def test_deletes_only_the_requested_block(self):
        block = Mock()
        blocks = Mock()
        blocks.Find.side_effect = [block, None]
        plc = SimpleNamespace(
            Name="PLC_1",
            BlockGroup=SimpleNamespace(Blocks=blocks),
        )
        project = SimpleNamespace(Name="Project1")
        with patch(
            "tools.import_simaticml_v18._open_tia_target",
            return_value=_target_stub(project, plc),
        ):
            result = delete_block_from_open_tia("FC_A")

        self.assertEqual(("Project1", "PLC_1", "FC_A"), result)
        block.Delete.assert_called_once_with()
        self.assertEqual(["FC_A", "FC_A"], [call.args[0] for call in blocks.Find.call_args_list])

    def test_rejects_deleting_a_missing_block(self):
        blocks = Mock()
        blocks.Find.return_value = None
        plc = SimpleNamespace(
            Name="PLC_1",
            BlockGroup=SimpleNamespace(Blocks=blocks),
        )
        project = SimpleNamespace(Name="Project1")
        with patch(
            "tools.import_simaticml_v18._open_tia_target",
            return_value=_target_stub(project, plc),
        ):
            with self.assertRaisesRegex(TiaImportError, "nu există"):
                delete_block_from_open_tia("Missing")


if __name__ == "__main__":
    unittest.main()
