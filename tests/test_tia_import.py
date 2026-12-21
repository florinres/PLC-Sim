import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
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
<<<<<<< HEAD
    list_plcs_in_open_tia,
    main,
=======
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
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
<<<<<<< HEAD
        wires = flgnet.find("{*}Wires")
        self.assertIsNotNone(wires)
        wire, = list(wires)
        self.assertEqual("Wire", wire.tag.rsplit("}", 1)[-1])
        self.assertEqual("1", wire.get("UId"))
        self.assertEqual(
            ["Powerrail"], [child.tag.rsplit("}", 1)[-1] for child in wire]
        )
=======
        self.assertEqual([], list(flgnet.find("{*}Wires")))
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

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

<<<<<<< HEAD
    def test_lists_plc_software_in_open_project(self):
        class FakePlcSoftware:
            def __init__(self, name):
                self.Name = name

        class FakeSoftwareContainer:
            def __init__(self, software):
                self.Software = software

        class FakeServiceAccessor:
            def __init__(self, container):
                self.container = container

            def __getitem__(self, _service_type):
                return lambda: self.container

        class FakeDeviceItem:
            def __init__(self, software):
                self.DeviceItems = []
                self.GetService = FakeServiceAccessor(
                    FakeSoftwareContainer(software)
                )

        project = SimpleNamespace(
            Name="Project1",
            Devices=[
                SimpleNamespace(
                    Name="Device1",
                    DeviceItems=[
                        FakeDeviceItem(FakePlcSoftware("PLC_A")),
                        FakeDeviceItem(FakePlcSoftware("PLC_B")),
                    ],
                )
            ],
        )
        context = SimpleNamespace(
            project=project,
            software_container_type=FakeSoftwareContainer,
            plc_software_type=FakePlcSoftware,
        )
        with patch(
            "tools.import_simaticml_v18._open_tia_project",
            return_value=context,
        ):
            result = list_plcs_in_open_tia()

        self.assertEqual(("Project1", ["PLC_A", "PLC_B"]), result)

    def test_refuses_ambiguous_duplicate_plc_names(self):
        class FakePlcSoftware:
            def __init__(self, name):
                self.Name = name

        class FakeSoftwareContainer:
            def __init__(self, software):
                self.Software = software

        class FakeServiceAccessor:
            def __init__(self, software):
                self.software = software

            def __getitem__(self, _service_type):
                return lambda: FakeSoftwareContainer(self.software)

        class FakeDeviceItem:
            def __init__(self, software):
                self.DeviceItems = []
                self.GetService = FakeServiceAccessor(software)

        project = SimpleNamespace(
            Name="Project1",
            Devices=[
                SimpleNamespace(
                    Name="Device1",
                    DeviceItems=[FakeDeviceItem(FakePlcSoftware("PLC_A"))],
                ),
                SimpleNamespace(
                    Name="Device2",
                    DeviceItems=[FakeDeviceItem(FakePlcSoftware("PLC_A"))],
                ),
            ],
        )
        context = SimpleNamespace(
            project=project,
            software_container_type=FakeSoftwareContainer,
            plc_software_type=FakePlcSoftware,
        )
        with patch(
            "tools.import_simaticml_v18._open_tia_project",
            return_value=context,
        ):
            with self.assertRaisesRegex(TiaImportError, "Mai multe PLC-uri"):
                list_plcs_in_open_tia()

=======
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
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

<<<<<<< HEAD
    def test_cli_lists_blocks_as_json(self):
        output = io.StringIO()
        with patch(
            "tools.import_simaticml_v18.list_blocks_in_open_tia",
            return_value=("Project1", "PLC_1", [("FC_A", 4, "LAD")]),
        ):
            with redirect_stdout(output):
                result = main(["--list-blocks", "--json"])

        self.assertEqual(0, result)
        self.assertEqual(
            {
                "operation": "list",
                "project": "Project1",
                "plc": "PLC_1",
                "blocks": [{"name": "FC_A", "number": 4, "language": "LAD"}],
            },
            json.loads(output.getvalue()),
        )

    def test_cli_lists_plcs_as_json(self):
        output = io.StringIO()
        with patch(
            "tools.import_simaticml_v18.list_plcs_in_open_tia",
            return_value=("Project1", ["PLC_A", "PLC_B"]),
        ):
            with redirect_stdout(output):
                result = main(["--list-plcs", "--json"])

        self.assertEqual(0, result)
        self.assertEqual(
            {
                "operation": "plcs",
                "project": "Project1",
                "plcs": ["PLC_A", "PLC_B"],
            },
            json.loads(output.getvalue()),
        )

    def test_cli_deletes_named_block_as_json(self):
        output = io.StringIO()
        with patch(
            "tools.import_simaticml_v18.delete_block_from_open_tia",
            return_value=("Project1", "PLC_1", "FC_A"),
        ):
            with redirect_stdout(output):
                result = main(["--delete-block", "FC_A", "--json"])

        self.assertEqual(0, result)
        self.assertEqual(
            {
                "operation": "delete",
                "project": "Project1",
                "plc": "PLC_1",
                "deleted": "FC_A",
            },
            json.loads(output.getvalue()),
        )

=======
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

if __name__ == "__main__":
    unittest.main()
