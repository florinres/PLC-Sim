"""Graphical front end for importing and managing TIA Portal PLC blocks."""
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tools.import_simaticml_v18 import (
    TiaImportError,
    create_lad_fc_in_open_tia,
    delete_block_from_open_tia,
    import_into_open_tia,
    list_blocks_in_open_tia,
)


class TiaToolsWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PLC-Sim - TIA Portal V18")
        self.resize(760, 680)

        central = QWidget(self)
        layout = QVBoxLayout(central)

        connection_group = QGroupBox("Proiect și PLC")
        connection_form = QFormLayout(connection_group)
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Lasă gol dacă este deschis un singur proiect")
        self.plc_name = QLineEdit("PLC_1")
        connection_form.addRow("Proiect:", self.project_name)
        connection_form.addRow("PLC:", self.plc_name)
        layout.addWidget(connection_group)

        import_group = QGroupBox("Bloc LAD")
        import_layout = QVBoxLayout(import_group)
        file_row = QHBoxLayout()
        self.xml_path = QLineEdit()
        self.xml_path.setPlaceholderText("Selectează un fișier SimaticML XML")
        browse_button = QPushButton("Alege fișier...")
        browse_button.clicked.connect(self._browse_xml)
        file_row.addWidget(self.xml_path)
        file_row.addWidget(browse_button)
        import_layout.addLayout(file_row)

        self.new_block_name = QLineEdit("FC_LAD_1")
        import_layout.addWidget(QLabel("Nume pentru FC LAD nou:"))
        import_layout.addWidget(self.new_block_name)

        action_row = QHBoxLayout()
        import_button = QPushButton("Încarcă XML în TIA Portal")
        import_button.clicked.connect(self._import_xml)
        create_button = QPushButton("Creează FC LAD gol")
        create_button.clicked.connect(self._create_empty_fc)
        action_row.addWidget(import_button)
        action_row.addWidget(create_button)
        import_layout.addLayout(action_row)
        layout.addWidget(import_group)

        blocks_group = QGroupBox("Blocuri în Program blocks")
        blocks_layout = QVBoxLayout(blocks_group)
        self.block_list = QListWidget()
        self.block_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        blocks_layout.addWidget(self.block_list)
        block_action_row = QHBoxLayout()
        refresh_button = QPushButton("Reîncarcă lista")
        refresh_button.clicked.connect(self._refresh_blocks)
        self.delete_button = QPushButton("Șterge blocul selectat...")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_selected_block)
        self.block_list.itemSelectionChanged.connect(
            lambda: self.delete_button.setEnabled(self.block_list.currentItem() is not None)
        )
        block_action_row.addWidget(refresh_button)
        block_action_row.addWidget(self.delete_button)
        blocks_layout.addLayout(block_action_row)
        layout.addWidget(blocks_group, 1)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(300)
        self.log.setPlaceholderText("Rezultatele operațiilor vor apărea aici.")
        layout.addWidget(self.log)

        self.setCentralWidget(central)
        self.statusBar().showMessage(
            "Deschide proiectul țintă în TIA Portal V18, apoi reîncarcă lista de blocuri."
        )

    def _target(self):
        plc_name = self.plc_name.text().strip()
        if not plc_name:
            raise TiaImportError("Completează numele PLC-ului.")
        project_name = self.project_name.text().strip() or None
        return plc_name, project_name

    def _browse_xml(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Alege fișierul SimaticML",
            "",
            "SimaticML XML (*.xml);;Toate fișierele (*.*)",
        )
        if path:
            self.xml_path.setText(path)

    def _show_error(self, title, error):
        self.statusBar().showMessage(f"Eroare: {error}")
        QMessageBox.critical(self, title, str(error))

    def _import_xml(self):
        xml_path = self.xml_path.text().strip()
        if not xml_path:
            QMessageBox.warning(self, "Lipsește fișierul", "Alege mai întâi fișierul XML.")
            return

        try:
            plc_name, project_name = self._target()
            project, plc, imported = import_into_open_tia(
                xml_path, plc_name=plc_name, project_selector=project_name
            )
        except (TiaImportError, OSError) as ex:
            self._show_error("Import eșuat", ex)
            return

        message = f"Import reușit în proiectul „{project}”, PLC „{plc}”: {', '.join(imported)}."
        self._show_success(message)
        self._refresh_blocks()

    def _create_empty_fc(self):
        block_name = self.new_block_name.text().strip()
        if not block_name:
            QMessageBox.warning(self, "Lipsește numele", "Introdu numele noului bloc FC.")
            return

        try:
            plc_name, project_name = self._target()
            project, plc, created = create_lad_fc_in_open_tia(
                block_name, plc_name=plc_name, project_selector=project_name
            )
        except (TiaImportError, OSError) as ex:
            self._show_error("Crearea blocului a eșuat", ex)
            return

        message = f"Bloc creat în proiectul „{project}”, PLC „{plc}”: {', '.join(created)}."
        self._show_success(message)
        self._refresh_blocks()

    def _refresh_blocks(self):
        try:
            plc_name, project_name = self._target()
            project, plc, blocks = list_blocks_in_open_tia(
                plc_name=plc_name, project_selector=project_name
            )
        except (TiaImportError, OSError) as ex:
            self._show_error("Nu s-a putut citi lista blocurilor", ex)
            return

        self.block_list.clear()
        for name, number, language in blocks:
            item = QListWidgetItem(f"{name}   [{number}]   {language}")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.block_list.addItem(item)
        self.statusBar().showMessage(
            f"{len(blocks)} blocuri în PLC „{plc}”, proiect „{project}”."
        )
        self.log.appendPlainText(f"Listă actualizată: {len(blocks)} blocuri.")

    def _delete_selected_block(self):
        selected = self.block_list.currentItem()
        if selected is None:
            QMessageBox.warning(self, "Niciun bloc selectat", "Selectează blocul de șters.")
            return

        block_name = str(selected.data(Qt.ItemDataRole.UserRole))
        confirmation = QMessageBox.question(
            self,
            "Confirmă ștergerea",
            f"Ștergi definitiv blocul „{block_name}” din PLC-ul selectat?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            plc_name, project_name = self._target()
            project, plc, deleted = delete_block_from_open_tia(
                block_name, plc_name=plc_name, project_selector=project_name
            )
        except (TiaImportError, OSError) as ex:
            self._show_error("Ștergerea blocului a eșuat", ex)
            return

        self._show_success(
            f"Blocul „{deleted}” a fost șters din PLC „{plc}”, proiect „{project}”."
        )
        self._refresh_blocks()

    def _show_success(self, message):
        self.statusBar().showMessage(message)
        self.log.appendPlainText(message)


def main():
    app = QApplication(sys.argv)
    window = TiaToolsWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
