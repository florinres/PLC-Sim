"""Graphical front end for importing and managing TIA Portal PLC blocks."""
<<<<<<< HEAD
import json
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
=======
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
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
<<<<<<< HEAD
)

ROOT_DIRECTORY = Path(__file__).resolve().parents[2]

=======
    create_lad_fc_in_open_tia,
    delete_block_from_open_tia,
    import_into_open_tia,
    list_blocks_in_open_tia,
)

>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

class TiaToolsWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PLC-Sim - TIA Portal V18")
        self.resize(760, 680)
<<<<<<< HEAD
        self._busy = False
        self._pending_action = None
        self._refresh_after_operation = False
        self._stdout = bytearray()
        self._stderr = bytearray()
        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._collect_stdout)
        self._process.readyReadStandardError.connect(self._collect_stderr)
        self._process.finished.connect(self._process_finished)
        self._process.errorOccurred.connect(self._process_error)
=======
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

        central = QWidget(self)
        layout = QVBoxLayout(central)

        connection_group = QGroupBox("Proiect și PLC")
        connection_form = QFormLayout(connection_group)
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Lasă gol dacă este deschis un singur proiect")
<<<<<<< HEAD
        self.project_name.textChanged.connect(self._project_changed)
        project_row = QHBoxLayout()
        project_row.addWidget(self.project_name)
        self.load_plcs_button = QPushButton("Încarcă PLC-uri")
        self.load_plcs_button.clicked.connect(self._refresh_plcs)
        project_row.addWidget(self.load_plcs_button)
        self.plc_name = QComboBox()
        self.plc_name.setEditable(False)
        self.plc_name.setPlaceholderText("Încarcă PLC-urile proiectului")
        self.plc_name.currentIndexChanged.connect(self._plc_changed)
        connection_form.addRow("Proiect:", project_row)
=======
        self.plc_name = QLineEdit("PLC_1")
        connection_form.addRow("Proiect:", self.project_name)
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
        connection_form.addRow("PLC:", self.plc_name)
        layout.addWidget(connection_group)

        import_group = QGroupBox("Bloc LAD")
        import_layout = QVBoxLayout(import_group)
        file_row = QHBoxLayout()
        self.xml_path = QLineEdit()
        self.xml_path.setPlaceholderText("Selectează un fișier SimaticML XML")
<<<<<<< HEAD
        self.browse_button = QPushButton("Alege fișier...")
        self.browse_button.clicked.connect(self._browse_xml)
        file_row.addWidget(self.xml_path)
        file_row.addWidget(self.browse_button)
        import_layout.addLayout(file_row)
        self.overwrite_check = QCheckBox(
            "Suprascrie blocul existent cu același nume la import"
        )
        self.overwrite_check.setToolTip(
            "Se aplică doar la importul XML; crearea unui FC nou refuză numele existente."
        )
        import_layout.addWidget(self.overwrite_check)
=======
        browse_button = QPushButton("Alege fișier...")
        browse_button.clicked.connect(self._browse_xml)
        file_row.addWidget(self.xml_path)
        file_row.addWidget(browse_button)
        import_layout.addLayout(file_row)
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

        self.new_block_name = QLineEdit("FC_LAD_1")
        import_layout.addWidget(QLabel("Nume pentru FC LAD nou:"))
        import_layout.addWidget(self.new_block_name)

        action_row = QHBoxLayout()
<<<<<<< HEAD
        self.import_button = QPushButton("Încarcă XML în TIA Portal")
        self.import_button.clicked.connect(self._import_xml)
        self.create_button = QPushButton("Creează FC LAD gol")
        self.create_button.clicked.connect(self._create_empty_fc)
        action_row.addWidget(self.import_button)
        action_row.addWidget(self.create_button)
=======
        import_button = QPushButton("Încarcă XML în TIA Portal")
        import_button.clicked.connect(self._import_xml)
        create_button = QPushButton("Creează FC LAD gol")
        create_button.clicked.connect(self._create_empty_fc)
        action_row.addWidget(import_button)
        action_row.addWidget(create_button)
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
        import_layout.addLayout(action_row)
        layout.addWidget(import_group)

        blocks_group = QGroupBox("Blocuri în Program blocks")
        blocks_layout = QVBoxLayout(blocks_group)
        self.block_list = QListWidget()
        self.block_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        blocks_layout.addWidget(self.block_list)
        block_action_row = QHBoxLayout()
<<<<<<< HEAD
        self.refresh_button = QPushButton("Reîncarcă lista")
        self.refresh_button.clicked.connect(self._refresh_blocks)
        self.delete_button = QPushButton("Șterge blocul selectat...")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_selected_block)
        self.block_list.itemSelectionChanged.connect(self._update_delete_button)
        block_action_row.addWidget(self.refresh_button)
=======
        refresh_button = QPushButton("Reîncarcă lista")
        refresh_button.clicked.connect(self._refresh_blocks)
        self.delete_button = QPushButton("Șterge blocul selectat...")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_selected_block)
        self.block_list.itemSelectionChanged.connect(
            lambda: self.delete_button.setEnabled(self.block_list.currentItem() is not None)
        )
        block_action_row.addWidget(refresh_button)
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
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
<<<<<<< HEAD
            "Deschide proiectul în TIA Portal V18 și încarcă PLC-urile proiectului."
        )

    def _target(self):
        plc_name = self.plc_name.currentData()
        if not plc_name:
            raise TiaImportError("Încarcă PLC-urile proiectului și selectează un PLC.")
        project_name = self.project_name.text().strip() or None
        return str(plc_name), project_name

    def _project_changed(self):
        if self._busy:
            return
        self.plc_name.clear()
        self.block_list.clear()
        self._update_delete_button()
        self.statusBar().showMessage(
            "Proiectul s-a schimbat; încarcă din nou lista PLC-urilor."
        )

    def _plc_changed(self, index):
        if index >= 0 and not self._busy:
            self.block_list.clear()
            self._update_delete_button()
            self._refresh_blocks()

    def _target_arguments(self):
        plc_name, project_name = self._target()
        arguments = ["--plc", plc_name]
        if project_name:
            arguments.extend(("--project", project_name))
        return arguments
=======
            "Deschide proiectul țintă în TIA Portal V18, apoi reîncarcă lista de blocuri."
        )

    def _target(self):
        plc_name = self.plc_name.text().strip()
        if not plc_name:
            raise TiaImportError("Completează numele PLC-ului.")
        project_name = self.project_name.text().strip() or None
        return plc_name, project_name
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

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

<<<<<<< HEAD
    def _start_cli_action(self, action, arguments, refresh_after=False):
        if self._busy:
            QMessageBox.information(self, "Operație în curs", "Așteaptă terminarea operației curente.")
            return

        self._pending_action = action
        self._refresh_after_operation = refresh_after
        self._stdout.clear()
        self._stderr.clear()
        self._set_busy(True)
        if action == "list":
            self.log.appendPlainText("Citesc lista din TIA Portal separat de interfață.")
        elif action == "plcs":
            self.log.appendPlainText("Citesc PLC-urile proiectului din TIA Portal.")
        else:
            self.log.appendPlainText(
                "Rulez operația Openness separat; confirmă promptul TIA dacă apare."
            )
        self.statusBar().showMessage("Se așteaptă răspunsul TIA Portal...")
        self._process.setWorkingDirectory(str(ROOT_DIRECTORY))
        self._process.setProgram(sys.executable)
        self._process.setArguments(
            ["-X", "utf8", "-m", "tools.import_simaticml_v18", *arguments, "--json"]
        )
        self._process.start()

    def _collect_stdout(self):
        self._stdout.extend(bytes(self._process.readAllStandardOutput()))

    def _collect_stderr(self):
        self._stderr.extend(bytes(self._process.readAllStandardError()))

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._pending_action = None
            self._refresh_after_operation = False
            self._set_busy(False)
            self._show_error("Nu s-a putut porni operația", self._process.errorString())

    def _process_finished(self, exit_code, exit_status):
        self._collect_stdout()
        self._collect_stderr()
        action = self._pending_action
        refresh_after = self._refresh_after_operation
        self._pending_action = None
        self._refresh_after_operation = False

        if exit_code != 0 or exit_status == QProcess.ExitStatus.CrashExit:
            details = bytes(self._stderr).decode("utf-8", errors="replace").strip()
            if not details:
                details = bytes(self._stdout).decode("utf-8", errors="replace").strip()
            self._set_busy(False)
            self._show_error("Operația Openness a eșuat", details or "Procesul s-a închis cu eroare.")
            return

        try:
            result = json.loads(bytes(self._stdout).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as ex:
            self._set_busy(False)
            self._show_error("Răspuns TIA invalid", f"{ex}\n{bytes(self._stdout)!r}")
            return

        if not isinstance(result, dict):
            self._set_busy(False)
            self._show_error("Răspuns TIA invalid", "Procesul nu a returnat un obiect JSON.")
            return

        if action == "list":
            self._populate_blocks(result)
            self._set_busy(False)
            return
        if action == "plcs":
            has_selected_plc = self._populate_plcs(result)
            self._set_busy(False)
            if has_selected_plc:
                self._refresh_blocks()
            return
        if action == "import":
            message = (
                f"Import reușit în proiectul „{result['project']}”, "
                f"PLC „{result['plc']}”: {', '.join(result['blocks'])}."
            )
        elif action == "create":
            message = (
                f"Bloc creat în proiectul „{result['project']}”, "
                f"PLC „{result['plc']}”: {', '.join(result['blocks'])}."
            )
        elif action == "delete":
            message = (
                f"Blocul „{result['deleted']}” a fost șters din PLC "
                f"„{result['plc']}”, proiect „{result['project']}”."
            )
        else:
            self._set_busy(False)
            self._show_error("Răspuns TIA invalid", f"Operație necunoscută: {action}")
            return

        self._show_success(message)
        self._set_busy(False)
        if refresh_after:
            self._refresh_blocks()

    def _set_busy(self, busy):
        self._busy = busy
        for widget in (
            self.project_name,
            self.load_plcs_button,
            self.plc_name,
            self.xml_path,
            self.new_block_name,
            self.browse_button,
            self.import_button,
            self.overwrite_check,
            self.create_button,
            self.refresh_button,
            self.block_list,
        ):
            widget.setEnabled(not busy)
        self._update_delete_button()

    def _update_delete_button(self):
        self.delete_button.setEnabled(
            not self._busy and self.block_list.currentItem() is not None
        )

=======
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
    def _import_xml(self):
        xml_path = self.xml_path.text().strip()
        if not xml_path:
            QMessageBox.warning(self, "Lipsește fișierul", "Alege mai întâi fișierul XML.")
            return

        try:
<<<<<<< HEAD
            arguments = [xml_path, *self._target_arguments()]
        except TiaImportError as ex:
            self._show_error("Import eșuat", ex)
            return

        if self.overwrite_check.isChecked():
            arguments.append("--overwrite")
        self._start_cli_action("import", arguments, refresh_after=True)
=======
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
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

    def _create_empty_fc(self):
        block_name = self.new_block_name.text().strip()
        if not block_name:
            QMessageBox.warning(self, "Lipsește numele", "Introdu numele noului bloc FC.")
            return

        try:
<<<<<<< HEAD
            arguments = [
                "--create-empty-fc",
                "--name",
                block_name,
                *self._target_arguments(),
            ]
        except TiaImportError as ex:
            self._show_error("Crearea blocului a eșuat", ex)
            return

        self._start_cli_action("create", arguments, refresh_after=True)

    def _refresh_blocks(self):
        try:
            arguments = ["--list-blocks", *self._target_arguments()]
        except TiaImportError as ex:
            self._show_error("Nu s-a putut citi lista blocurilor", ex)
            return

        self._start_cli_action("list", arguments)

    def _refresh_plcs(self):
        arguments = ["--list-plcs"]
        project_name = self.project_name.text().strip()
        if project_name:
            arguments.extend(("--project", project_name))
        self._start_cli_action("plcs", arguments)

    def _populate_plcs(self, result):
        project = result.get("project")
        plcs = result.get("plcs")
        if (
            not isinstance(project, str)
            or not isinstance(plcs, list)
            or any(not isinstance(name, str) or not name for name in plcs)
        ):
            self._show_error(
                "Răspuns TIA invalid",
                "Proiectul sau lista PLC-urilor lipsește din răspuns.",
            )
            return False

        if not self.project_name.text().strip():
            self.project_name.setText(project)

        previous_plc = self.plc_name.currentData()
        self.plc_name.blockSignals(True)
        self.plc_name.clear()
        for name in plcs:
            self.plc_name.addItem(name, name)
        if previous_plc in plcs:
            self.plc_name.setCurrentIndex(self.plc_name.findData(previous_plc))
        elif len(plcs) == 1:
            self.plc_name.setCurrentIndex(0)
        else:
            self.plc_name.setCurrentIndex(-1)
        self.plc_name.blockSignals(False)

        if not plcs:
            self.statusBar().showMessage(
                f"Nu au fost găsite PLC-uri în proiectul „{project}”."
            )
            self.log.appendPlainText(f"Nu au fost găsite PLC-uri în „{project}”.")
            return False
        self.log.appendPlainText(
            f"PLC-uri disponibile în „{project}”: {', '.join(plcs)}."
        )
        if self.plc_name.currentData() is None:
            self.statusBar().showMessage(
                f"Selectează un PLC din lista proiectului „{project}”."
            )
            return False
        return True

    def _populate_blocks(self, result):
        project = result.get("project")
        plc = result.get("plc")
        blocks = result.get("blocks")
        if not isinstance(blocks, list):
            self._show_error("Răspuns TIA invalid", "Lista blocurilor lipsește din răspuns.")
            return

        self.block_list.clear()
        for block in blocks:
            name = block["name"]
            number = block["number"]
            language = block["language"]
=======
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
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689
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
<<<<<<< HEAD
            arguments = [
                "--delete-block",
                block_name,
                *self._target_arguments(),
            ]
        except TiaImportError as ex:
            self._show_error("Ștergerea blocului a eșuat", ex)
            return

        self._start_cli_action("delete", arguments, refresh_after=True)
=======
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
>>>>>>> 938abb7f8d031b50966e681f406edcb78b082689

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
