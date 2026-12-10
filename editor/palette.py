from PySide6.QtCore import QMimeData, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QGraphicsScene, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core.library import COMPONENT_TYPES
from editor.items import ComponentItem

ROLE = Qt.ItemDataRole.UserRole
ICON = QSize(128, 58)


def make_icon(ctype):
    """Previzualizare desenată chiar cu codul de desen al componentei."""
    scene = QGraphicsScene()
    item = ComponentItem("preview", ctype, "", preview=True)
    scene.addItem(item)
    pix = QPixmap(ICON)
    pix.fill(QColor("#f8fafc"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    scene.render(p, QRectF(4, 4, ICON.width() - 8, ICON.height() - 8),
                 QRectF(0, 0, item.w, item.h), Qt.AspectRatioMode.KeepAspectRatio)
    p.end()
    return QIcon(pix)


class _Tree(QTreeWidget):
    def startDrag(self, actions):
        item = self.currentItem()
        ctype = item.data(0, ROLE) if item else None
        if not ctype:
            return
        mime = QMimeData()
        mime.setText(ctype)
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(item.icon(0).pixmap(ICON))
        drag.exec(Qt.DropAction.CopyAction)


class Palette(QWidget):
    """Paletă pe categorii, cu căutare. Tragere pe canvas sau dublu-click = adaugă în centru."""
    add_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("Bibliotecă componente")
        title.setObjectName("paletteTitle")
        layout.addWidget(title)

        hint = QLabel("Trage o componentă pe canvas sau dublu-click pentru a o adăuga.")
        hint.setObjectName("paletteHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Caută componente...")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)

        self.tree = _Tree()
        self.tree.setHeaderHidden(True)
        self.tree.setDragEnabled(True)
        self.tree.setIconSize(ICON)
        self.tree.setIndentation(16)
        self.tree.setUniformRowHeights(True)
        self.tree.itemDoubleClicked.connect(self._double_clicked)
        layout.addWidget(self.tree)

        groups = {}
        for ctype, spec in COMPONENT_TYPES.items():
            g = groups.get(spec["group"])
            if g is None:
                g = QTreeWidgetItem(self.tree, [spec["group"]])
                g.setFlags(Qt.ItemFlag.ItemIsEnabled)
                f = g.font(0); f.setBold(True); g.setFont(0, f)
                g.setForeground(0, QColor("#1e3a5f"))
                groups[spec["group"]] = g
            child = QTreeWidgetItem(g, [spec["label"]])
            child.setIcon(0, make_icon(ctype))
            child.setData(0, ROLE, ctype)
            child.setToolTip(0, f"{spec['label']}  [{ctype}]")
            child.setSizeHint(0, QSize(0, 66))
        self.tree.expandAll()
        self.setStyleSheet("""
            Palette {
                background: #f8fafc;
            }
            QLabel#paletteTitle {
                color: #0f172a;
                font-size: 16px;
                font-weight: 700;
            }
            QLabel#paletteHint {
                color: #64748b;
                font-size: 11px;
            }
            QLineEdit {
                background: white;
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                padding: 8px 10px;
            }
            QLineEdit:focus {
                border: 2px solid #2563eb;
            }
            QTreeWidget {
                background: transparent;
                border: none;
                outline: none;
            }
            QTreeWidget::item {
                border-bottom: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 4px;
                color: #334155;
            }
            QTreeWidget::item:hover {
                background: #e0efff;
                color: #1d4ed8;
            }
            QTreeWidget::item:selected {
                background: #dbeafe;
                color: #1e40af;
            }
        """)

    def _double_clicked(self, item, column):
        ctype = item.data(0, ROLE)
        if ctype:
            self.add_requested.emit(ctype)

    def _filter(self, text):
        t = text.strip().lower()
        for gi in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(gi)
            any_visible = False
            for ci in range(group.childCount()):
                child = group.child(ci)
                hay = f"{child.text(0)} {child.data(0, ROLE)} {group.text(0)}".lower()
                visible = not t or t in hay
                child.setHidden(not visible)
                any_visible = any_visible or visible
            group.setHidden(not any_visible)
            if t and any_visible:
                group.setExpanded(True)