import tempfile
import unittest
from pathlib import Path

from core.simaticml import generate_simaticml
from core.io import load_circuit
from tools.import_simaticml_v18 import TiaImportError, read_simaticml_fc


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


if __name__ == "__main__":
    unittest.main()
