"""Dialog for importing an electrical schematic and generating a motor starter rung."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
                               QMessageBox, QVBoxLayout)


class SchemaImportDialog(QDialog):
    def __init__(self, parent, image_path):
        super().__init__(parent)
        self.setWindowTitle("Importă schema electrică și generează LAD")
        self.setMinimumWidth(660)

        path = Path(image_path)
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            raise ValueError(f"Imaginea nu poate fi deschisă: {path}")

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Tipar acceptat: protecție termică NC, STOP NC, START NO, automenținere și bobină."
        ))
        layout.addWidget(QLabel(
            "Imaginea este folosită ca reper; verifică adresele înainte de generare."
        ))
        layout.addWidget(QLabel(f"Schema încărcată: {path.name}"))

        preview = QLabel()
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(620, 360)
        preview.setStyleSheet("background: #ffffff; border: 1px solid #cbd5e1;")
        preview.setPixmap(pixmap.scaled(
            preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))
        layout.addWidget(preview)

        form = QFormLayout()
        self.overload_edit = self._address_edit("I0.2")
        self.stop_edit = self._address_edit("I0.0")
        self.start_edit = self._address_edit("I0.1")
        self.motor_edit = self._address_edit("Q0.0")
        form.addRow("Releu termic F1 (NC)", self.overload_edit)
        form.addRow("Buton STOP S0 (NC)", self.stop_edit)
        form.addRow("Buton START S1 (NO)", self.start_edit)
        form.addRow("Bobină KM1 (ieșire)", self.motor_edit)
        layout.addLayout(form)
        layout.addWidget(QLabel(
            "Contactul NO de automenținere va folosi aceeași adresă ca bobina."
        ))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Generează LAD")
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _address_edit(value):
        edit = QLineEdit(value)
        edit.setPlaceholderText("ex. I0.0 sau %I0.0")
        return edit

    def _accept_if_valid(self):
        tags = self.tags()
        normalized = [value.strip().removeprefix("%") for value in tags]
        if any(not value for value in normalized):
            QMessageBox.warning(self, "Adrese incomplete", "Completează toate adresele.")
            return
        if len(set(normalized)) != len(normalized):
            QMessageBox.warning(
                self, "Adrese duplicate",
                "Fiecare componentă trebuie să aibă o adresă unică.",
            )
            return
        self.accept()

    def tags(self):
        return (
            self.overload_edit.text(),
            self.stop_edit.text(),
            self.start_edit.text(),
            self.motor_edit.text(),
        )
