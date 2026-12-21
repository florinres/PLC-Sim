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
        border-bottom: 1px solid #dce4ef;
        padding: 6px 9px;
        spacing: 6px;
    }
    QToolBar::separator {
        background: #dce4ef;
        width: 1px;
        margin: 4px 7px;
    }
    QToolButton {
        color: #273449;
        background: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 7px 9px;
    }
    QToolButton:hover {
        background: #edf5ff;
        border-color: #c8dcf7;
    }
    QToolButton:pressed {
        background: #dceaff;
    }
    QToolButton:checked {
        color: #166534;
        background: #e8f7ed;
        border-color: #b8e3c4;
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
        border: none;
        width: 24px;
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
