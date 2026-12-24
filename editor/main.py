"""Aplicația 1: editorul de circuite LAD.  Rulare:  python -m editor.main"""
import sys
from pathlib import Path

from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDockWidget, QFileDialog, QLabel,
                               QMainWindow, QMessageBox, QStyle, QToolBar, QToolButton)

from core.electrical_import import build_motor_start_stop_circuit
from core.io import load_circuit, save_circuit
from core.simaticml import SimaticMLExportError, generate_simaticml
from editor.canvas import CircuitScene, CircuitView
from editor.items import ComponentItem, WIRE_STYLE_LABELS, WireItem
from editor.palette import Palette
from editor.pdf_export import export_circuit_pdf
from editor.schema_import import SchemaImportDialog
from editor.theme import apply_theme

CIRCUITS_DIR = Path(__file__).resolve().parents[1] / "circuits"
ICON_PATH = Path(__file__).resolve().parent / "resources" / "icon.png"

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.path = None
        self.scene = CircuitScene()
        self.view = CircuitView(self.scene)
        self.setCentralWidget(self.view)

        dock = QDockWidget("Bibliotecă componente", self)
        dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        palette = Palette()
        palette.add_requested.connect(self.add_component_at_center)
        dock.setWidget(palette)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

        self._create_toolbar("Fișier", [
            ("Nou", QKeySequence.StandardKey.New, self.new, QStyle.StandardPixmap.SP_FileIcon),
            ("Deschide", QKeySequence.StandardKey.Open, self.open, QStyle.StandardPixmap.SP_DirOpenIcon),
            ("Salvează", QKeySequence.StandardKey.Save, self.save, QStyle.StandardPixmap.SP_DialogSaveButton),
            ("Salvează ca...", QKeySequence.StandardKey.SaveAs, self.save_as,
             QStyle.StandardPixmap.SP_DialogSaveButton),
        ])
        import_bar = self._create_toolbar("Import")
        import_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon),
            "Importă schema electrică", self,
        )
        import_action.setToolTip(
            "Încarcă schema electrică și generează o diagramă LAD pentru comandă motor"
        )
        import_action.setStatusTip("Importă o imagine de schemă electrică și generează LAD")
        import_action.triggered.connect(self.import_electrical_schema)
        import_bar.addAction(import_action)
        import_button = import_bar.widgetForAction(import_action)
        if import_button is not None:
            import_button.setObjectName("importElectricalSchemaButton")
        self._create_toolbar("Export", [
            ("Exportă SimaticML V18", QKeySequence(), self.export_simaticml,
             QStyle.StandardPixmap.SP_DialogSaveButton),
            ("Exportă schema electrică (PDF)", QKeySequence(), self.export_electrical_pdf,
             QStyle.StandardPixmap.SP_DialogSaveButton),
        ])
        edit_bar = self._create_toolbar("Editare", [
            ("Anulează", QKeySequence.StandardKey.Undo, self.scene.undo,
             QStyle.StandardPixmap.SP_ArrowBack),
            ("Refă", QKeySequence.StandardKey.Redo, self.scene.redo,
             QStyle.StandardPixmap.SP_ArrowForward),
            ("Taie", QKeySequence.StandardKey.Cut, self.scene.cut_selection,
             QStyle.StandardPixmap.SP_DialogDiscardButton),
            ("Copiază", QKeySequence.StandardKey.Copy, self.scene.copy_selection,
             QStyle.StandardPixmap.SP_FileDialogDetailedView),
            ("Lipește", QKeySequence.StandardKey.Paste, self.scene.paste,
             QStyle.StandardPixmap.SP_FileDialogInfoView),
            ("Duplică", QKeySequence("Ctrl+D"), self.scene.duplicate_selection,
             QStyle.StandardPixmap.SP_FileDialogNewFolder),
            ("Șterge", QKeySequence.StandardKey.Delete, self.scene.delete_selected,
             QStyle.StandardPixmap.SP_TrashIcon),
        ])
        edit_action = QAction(self.style().standardIcon(
            QStyle.StandardPixmap.SP_ArrowDown), "Editează componenta", self)
        edit_action.setToolTip(
            "Selectează o componentă pe canvas, apoi apasă aici pentru a-i modifica proprietățile."
        )
        edit_action.setStatusTip("Modifică adresa sau parametrii componentei selectate")
        edit_action.triggered.connect(self._edit_selected_component)
        edit_bar.insertAction(edit_bar.actions()[0], edit_action)
        edit_button = edit_bar.widgetForAction(edit_action)
        if edit_button is not None:
            edit_button.setObjectName("editComponentButton")
        self._create_toolbar("Vizualizare", [
            ("Mărește", QKeySequence("Ctrl+="), lambda: self.view.zoom(1.15),
             QStyle.StandardPixmap.SP_ArrowUp),
            ("Micșorează", QKeySequence("Ctrl+-"), lambda: self.view.zoom(1 / 1.15),
             QStyle.StandardPixmap.SP_ArrowDown),
            ("Potrivește", QKeySequence("Ctrl+0"), self.view.fit_all,
             QStyle.StandardPixmap.SP_DialogResetButton),
        ])
        self._create_toolbar("Aliniere", [
            ("Stânga", QKeySequence("Ctrl+Shift+Left"), lambda: self.scene.align_selected("left"),
             QStyle.StandardPixmap.SP_ArrowLeft),
            ("Centru", QKeySequence("Ctrl+Shift+C"), lambda: self.scene.align_selected("center"),
             QStyle.StandardPixmap.SP_DialogApplyButton),
            ("Dreapta", QKeySequence("Ctrl+Shift+Right"), lambda: self.scene.align_selected("right"),
             QStyle.StandardPixmap.SP_ArrowRight),
            ("Sus", QKeySequence("Ctrl+Shift+Up"), lambda: self.scene.align_selected("top"),
             QStyle.StandardPixmap.SP_ArrowUp),
            ("Mijloc", QKeySequence("Ctrl+Shift+M"), lambda: self.scene.align_selected("middle"),
             QStyle.StandardPixmap.SP_DialogApplyButton),
            ("Jos", QKeySequence("Ctrl+Shift+Down"), lambda: self.scene.align_selected("bottom"),
             QStyle.StandardPixmap.SP_ArrowDown),
            ("Distribuie orizontal", QKeySequence("Ctrl+Alt+H"),
             lambda: self.scene.distribute_selected("horizontal"),
             QStyle.StandardPixmap.SP_ArrowForward),
            ("Distribuie vertical", QKeySequence("Ctrl+Alt+V"),
             lambda: self.scene.distribute_selected("vertical"),
             QStyle.StandardPixmap.SP_ArrowDown),
        ])

        tools_bar = self._create_toolbar("Instrumente")
        validate_action = QAction(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogHelpButton),
                                  "Validează circuitul", self)
        validate_action.setStatusTip("Verifică porturi, șine, adrese duplicate și bucle")
        validate_action.triggered.connect(self.validate_circuit)
        tools_bar.addAction(validate_action)
        self.minimap_action = QAction(self.style().standardIcon(
            QStyle.StandardPixmap.SP_FileDialogDetailedView), "Minihartă", self)
        self.minimap_action.setCheckable(True)
        self.minimap_action.setChecked(True)
        self.minimap_action.setStatusTip("Arată sau ascunde miniatura pentru navigare")
        self.minimap_action.toggled.connect(self.view.toggle_minimap)
        tools_bar.addAction(self.minimap_action)

        wire_bar = self._create_toolbar("Fir")
        wire_label = QLabel("Tip fir")
        wire_label.setObjectName("wireStyleLabel")
        wire_bar.addWidget(wire_label)
        self.wire_style = QComboBox()
        self.wire_style.setMinimumWidth(180)
        for style, label in WIRE_STYLE_LABELS.items():
            self.wire_style.addItem(label, style)
        self.wire_style.setToolTip("Tipul firului pentru conexiunile noi și pentru firele selectate")
        self.wire_style.currentIndexChanged.connect(self._change_wire_style)
        wire_bar.addWidget(self.wire_style)
        self.scene.selectionChanged.connect(self._sync_wire_style)

        self.statusBar().showMessage(
            "Selectează componenta și apasă „Editează componenta” sau dublu-click pe ea • "
            "Trage porturi pentru fir • Dublu-click pe fir adaugă un punct")
        self.resize(1100, 700)
        self._update_title()

    def _create_toolbar(self, title, actions=()):
        bar = QToolBar(title, self)
        bar.setObjectName(title)
        bar.setMovable(False)
        bar.setIconSize(bar.iconSize().expandedTo(bar.iconSize()))
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(bar)
        heading = QLabel(title)
        heading.setObjectName("toolbarSectionTitle")
        bar.addWidget(heading)
        bar.addSeparator()
        for text, key, fn, icon in actions:
            action = QAction(self.style().standardIcon(icon), text, self)
            action.setShortcut(key)
            action.setStatusTip(text)
            action.triggered.connect(fn)
            bar.addAction(action)
        extension_button = bar.findChild(QToolButton, "qt_toolbar_ext_button")
        if extension_button is not None:
            extension_button.setArrowType(Qt.ArrowType.DownArrow)
            extension_button.setToolTip("Afișează comenzile care nu încap în bară")
        return bar

    def _edit_selected_component(self):
        selected = [
            item for item in self.scene.selectedItems()
            if isinstance(item, ComponentItem)
        ]
        if len(selected) != 1 or not selected[0].editable:
            self.statusBar().showMessage(
                "Selectează o singură componentă cu adresă sau parametri de modificat.", 4000
            )
            return
        self.scene.edit_component(selected[0])

    def _change_wire_style(self, index):
        style = self.wire_style.itemData(index)
        if style:
            self.scene.set_wire_style(style)
            self.statusBar().showMessage(f"Stil fir activ: {WIRE_STYLE_LABELS[style]}", 2500)

    def _sync_wire_style(self):
        try:
            wires = [item for item in self.scene.selectedItems() if isinstance(item, WireItem)]
        except RuntimeError:
            return
        if not wires:
            return
        styles = {wire.style for wire in wires}
        self.wire_style.blockSignals(True)
        self.wire_style.setCurrentIndex(self.wire_style.findData(styles.pop()) if len(styles) == 1 else -1)
        self.wire_style.blockSignals(False)

    def _update_title(self):
        self.setWindowTitle(f"Editor LAD - {self.path.name if self.path else 'fără titlu'}")

    def add_component_at_center(self, ctype):
        self.scene.place(ctype, self.view.center_scene_pos())

    def validate_circuit(self):
        issues = self.scene.validate()
        if not issues:
            QMessageBox.information(self, "Validare circuit",
                                    "Circuitul nu conține probleme detectate.")
            return
        errors = sum(severity == "error" for severity, _ in issues)
        summary = f"{len(issues)} probleme detectate"
        if errors:
            summary += f" ({errors} erori)"
        details = "\n".join(f"{'Eroare' if severity == 'error' else 'Avertisment'}: {message}"
                            for severity, message in issues)
        message = QMessageBox(self)
        message.setWindowTitle("Validare circuit")
        message.setIcon(QMessageBox.Icon.Critical if errors else QMessageBox.Icon.Warning)
        message.setText(summary)
        message.setInformativeText("Remediază problemele înainte de simulare.")
        message.setDetailedText(details)
        message.exec()

    def new(self):
        self.scene.load_circuit(type(self.scene.to_circuit())())
        self.path = None
        self._update_title()

    def open(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Deschide", str(CIRCUITS_DIR), "Circuit (*.json)")
        if fn:
            try:
                self.scene.load_circuit(load_circuit(fn))
                self.path = Path(fn)
                self._update_title()
            except Exception as ex:
                QMessageBox.critical(self, "Eroare", str(ex))

    def import_electrical_schema(self):
        fn, _ = QFileDialog.getOpenFileName(
            self, "Încarcă schema electrică", str(CIRCUITS_DIR),
            "Imagini (*.png *.jpg *.jpeg *.bmp)",
        )
        if not fn:
            return

        try:
            dialog = SchemaImportDialog(self, fn)
        except ValueError as ex:
            QMessageBox.warning(self, "Schema electrică", str(ex))
            return
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        try:
            circuit = build_motor_start_stop_circuit(*dialog.tags())
        except ValueError as ex:
            QMessageBox.warning(self, "Nu se poate genera diagrama LAD", str(ex))
            return

        if self.scene.components():
            answer = QMessageBox.question(
                self, "Înlocuiește diagrama curentă",
                "Generarea va înlocui toate componentele de pe canvas. Continui?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self.scene.push_undo()
        self.scene.load_circuit(circuit)
        self.path = None
        self._update_title()
        self.view.fit_all()
        self.statusBar().showMessage("Diagrama LAD a fost generată din schema electrică.", 5000)

    def save(self):
        if self.path is None:
            return self.save_as()
        save_circuit(self.scene.to_circuit(), self.path)
        self.statusBar().showMessage(f"Salvat: {self.path}", 3000)

    def save_as(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Salvează", str(CIRCUITS_DIR / "circuit.json"), "Circuit (*.json)")
        if fn:
            self.path = Path(fn)
            self._update_title()
            self.save()

    def export_simaticml(self):
        fn, _ = QFileDialog.getSaveFileName(
            self, "Exportă SimaticML V18", str(CIRCUITS_DIR / "PLC_Sim.xml"),
            "SimaticML XML (*.xml)",
        )
        if not fn:
            return

        path = Path(fn)
        if not path.suffix:
            path = path.with_suffix(".xml")
        try:
            xml = generate_simaticml(self.scene.to_circuit())
        except SimaticMLExportError as ex:
            QMessageBox.warning(self, "Export SimaticML", str(ex))
            return
        try:
            path.write_text(xml, encoding="utf-8")
        except OSError as ex:
            QMessageBox.critical(self, "Eroare la export", str(ex))
            return
        QMessageBox.information(self, "Export SimaticML", f"Blocul a fost exportat în:\n{path}")

    def export_electrical_pdf(self):
        fn, _ = QFileDialog.getSaveFileName(
            self, "Exportă schema electrică", str(CIRCUITS_DIR / "PLC_Sim.pdf"),
            "PDF (*.pdf)",
        )
        if not fn:
            return

        path = Path(fn)
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(".pdf")
        try:
            export_circuit_pdf(self.scene, path)
        except (OSError, ValueError) as ex:
            QMessageBox.critical(self, "Eroare la export PDF", str(ex))
            return
        QMessageBox.information(self, "Export PDF", f"Schema a fost exportată în:\n{path}")


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    if not ICON_PATH.exists():
        raise FileNotFoundError(f"Icon not found: {ICON_PATH}")
    icon = QIcon(str(ICON_PATH))
    print("Icon loaded:", not icon.isNull(), ICON_PATH)
    app.setWindowIcon(icon)
    w = MainWindow()
    w.setWindowIcon(icon)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
