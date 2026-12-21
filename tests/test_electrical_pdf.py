import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from editor.canvas import CircuitScene
from editor.pdf_export import export_circuit_pdf


class ElectricalPdfExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_exports_diagram_to_pdf_and_restores_selection(self):
        scene = CircuitScene()
        left = scene.add_component("RAIL_L", QPointF(0, 0), avoid_overlap=False)
        contact = scene.add_component("NO", QPointF(120, 40), tag="I0.0", avoid_overlap=False)
        coil = scene.add_component("COIL", QPointF(280, 40), tag="Q0.0", avoid_overlap=False)
        right = scene.add_component("RAIL_R", QPointF(440, 0), avoid_overlap=False)
        scene.connect_ports(left.ports["out"], contact.ports["in"])
        scene.connect_ports(contact.ports["out"], coil.ports["in"])
        scene.connect_ports(coil.ports["out"], right.ports["in"])
        contact.setSelected(True)

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "schema.pdf"
            export_circuit_pdf(scene, path)

            content = path.read_bytes()

        self.assertTrue(content.startswith(b"%PDF-"))
        self.assertIn(b"/Type /Page", content)
        self.assertTrue(contact.isSelected())

    def test_empty_scene_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "nu conține elemente"):
            export_circuit_pdf(CircuitScene(), Path("empty.pdf"))


if __name__ == "__main__":
    unittest.main()
