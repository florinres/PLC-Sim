"""Export the editor's ladder diagram as a printable electrical schematic PDF."""

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen


def export_circuit_pdf(scene, path):
    selected_items = scene.selectedItems()
    for item in selected_items:
        item.setSelected(False)

    painter = QPainter()
    try:
        source_rect = scene.itemsBoundingRect()
        if source_rect.isNull() or source_rect.isEmpty():
            raise ValueError("Circuitul nu conține elemente de exportat.")
        source_rect.adjust(-30, -30, 30, 30)

        writer = QPdfWriter(str(path))
        writer.setTitle("Schema electrică echivalentă LAD")
        writer.setCreator("PLC-Sim")
        writer.setResolution(150)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setPageOrientation(QPageLayout.Orientation.Landscape)
        writer.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter)
        if not painter.begin(writer):
            raise OSError(f"Nu s-a putut crea fișierul PDF: {path}")

        page_rect = QRectF(writer.pageLayout().paintRectPixels(writer.resolution()))
        title_rect = QRectF(page_rect.left(), page_rect.top(), page_rect.width(), 34)
        painter.setPen(QColor("#172b4d"))
        painter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignVCenter, "Schema electrică echivalentă LAD")
        painter.setPen(QPen(QColor("#cbd5e1"), 1))
        painter.drawLine(
            page_rect.left(), title_rect.bottom() + 4,
            page_rect.right(), title_rect.bottom() + 4,
        )

        content_rect = page_rect.adjusted(0, 44, 0, 0)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scene.render(painter, content_rect, source_rect, Qt.AspectRatioMode.KeepAspectRatio)
    finally:
        if painter.isActive():
            painter.end()
        for item in selected_items:
            if item.scene() is scene:
                item.setSelected(True)
