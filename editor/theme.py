"""Shared visual theme for the editor and simulator windows."""

APP_STYLESHEET = """
    QWidget {
        color: #172033;
        font-family: "Segoe UI";
        font-size: 9pt;
    }
    QMainWindow, QDockWidget {
        background: #edf2f8;
    }
    QToolBar {
        background: #ffffff;
        border: none;
        border-bottom: 1px solid #cbd5e1;
        padding: 7px 10px;
        spacing: 7px;
    }
    QToolBar::separator {
        background: #dce4ef;
        width: 1px;
        margin: 4px 7px;
    }
    QToolButton {
        color: #172033;
        background: #f8fafc;
        border: 1px solid #b8c5d6;
        border-radius: 7px;
        padding: 8px 11px;
        font-weight: 600;
    }
    QToolButton:hover {
        color: #123b70;
        background: #dbeafe;
        border-color: #3b82f6;
    }
    QToolButton:pressed {
        color: #102f59;
        background: #bfdbfe;
        border-color: #2563eb;
    }
    QToolButton:checked {
        color: #14532d;
        background: #dcfce7;
        border-color: #4ade80;
    }
    QToolButton:disabled {
        color: #64748b;
        background: #f1f5f9;
        border-color: #e2e8f0;
    }
    QToolBar QToolButton#qt_toolbar_ext_button {
        padding: 0;
        color: #172033;
        background: #e2e8f0;
        border: 1px solid #b8c5d6;
        border-radius: 4px;
    }
    QToolBar QToolButton#qt_toolbar_ext_button:hover {
        background: #dbeafe;
        border-color: #3b82f6;
    }
    QToolButton#editComponentButton {
        color: #ffffff;
        background: #1d4ed8;
        border-color: #1e40af;
        font-weight: 700;
    }
    QToolButton#editComponentButton:hover {
        color: #ffffff;
        background: #1e40af;
        border-color: #1e3a8a;
    }
    QToolButton#editComponentButton:pressed {
        color: #ffffff;
        background: #1e3a8a;
        border-color: #172554;
    }
    QLabel#toolbarSectionTitle {
        color: #172b4d;
        font-weight: 700;
        padding: 0 4px;
    }
    QDockWidget {
        border: 1px solid #dce4ef;
    }
    QDockWidget::title {
        color: #ffffff;
        background: #172b4d;
        padding: 10px 12px;
        font-weight: 600;
    }
    QLineEdit, QComboBox, QSpinBox {
        color: #172033;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 7px;
        padding: 6px 9px;
        selection-background-color: #bfdbfe;
    }
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
        border: 2px solid #4f8fe8;
    }
    QComboBox::drop-down {
        background: #e2e8f0;
        border-left: 1px solid #475569;
        border-top-right-radius: 4px;
        border-bottom-right-radius: 4px;
        width: 30px;
    }
    QToolBar QLabel#wireStyleLabel {
        color: #172b4d;
        font-weight: 700;
    }
    QToolBar QComboBox {
        color: #0f172a;
        background: #ffffff;
        border: 2px solid #475569;
        border-radius: 6px;
        padding: 6px 34px 6px 10px;
        font-weight: 700;
    }
    QToolBar QComboBox:hover {
        border-color: #1d4ed8;
    }
    QToolBar QComboBox:focus {
        border: 2px solid #1d4ed8;
    }
    QToolBar QComboBox QAbstractItemView {
        color: #0f172a;
        background: #ffffff;
        selection-color: #ffffff;
        selection-background-color: #1d4ed8;
        border: 1px solid #475569;
    }
    QTableWidget {
        color: #273449;
        background: #ffffff;
        alternate-background-color: #f5f8fc;
        border: none;
        gridline-color: #e5ebf2;
        selection-background-color: #dceaff;
        selection-color: #173d73;
    }
    QTableWidget::item {
        padding: 7px;
    }
    QHeaderView::section {
        color: #475569;
        background: #f1f5f9;
        border: none;
        border-bottom: 1px solid #dce4ef;
        padding: 8px;
        font-weight: 600;
    }
    QStatusBar {
        color: #526176;
        background: #ffffff;
        border-top: 1px solid #dce4ef;
        padding: 5px 8px;
    }
    QStatusBar[running="true"] {
        color: #166534;
        background: #effaf2;
    }
    QDialog {
        background: #f8fafc;
    }
    QPushButton {
        color: #273449;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 7px;
        padding: 7px 13px;
    }
    QPushButton:hover {
        background: #edf5ff;
        border-color: #a9c8ef;
    }
    QPushButton:default {
        color: #ffffff;
        background: #2563eb;
        border-color: #2563eb;
    }
    QScrollBar:vertical {
        width: 10px;
        background: transparent;
        margin: 2px;
    }
    QScrollBar::handle:vertical {
        min-height: 28px;
        background: #cbd5e1;
        border-radius: 5px;
    }
    QScrollBar::handle:vertical:hover {
        background: #94a3b8;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
        height: 0;
        background: none;
    }
    QToolTip {
        color: #f8fafc;
        background: #172b4d;
        border: 1px solid #31486b;
        padding: 5px 7px;
    }
"""


def apply_theme(app):
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
