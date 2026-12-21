from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QBrush, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene, QGraphicsView

from core.library import COMPONENT_TYPES


def project_point(x, y, z=0):
    return QPointF((x - y) * 0.68, (x + y) * 0.34 - z)


class PanelItem(QGraphicsItem):
    HEIGHT = 18
    PADDING = 50

    def __init__(self):
        super().__init__()
        self.circuit = None
        self.engine = None
        self._bounds = None
        self._board = QPolygonF()
        self._component_polygons = {}
        self._components_by_id = {}

    def set_circuit(self, circuit):
        self.prepareGeometryChange()
        self.circuit = circuit
        self._components_by_id = {component.id: component for component in circuit.components}
        if circuit.components:
            min_x = min(c.x for c in circuit.components) - self.PADDING
            min_y = min(c.y for c in circuit.components) - self.PADDING
            max_x = max(c.x + COMPONENT_TYPES[c.type]["w"] for c in circuit.components) + self.PADDING
            max_y = max(c.y + COMPONENT_TYPES[c.type]["h"] for c in circuit.components) + self.PADDING
        else:
            min_x, min_y, max_x, max_y = 0, 0, 500, 300

        self._board = QPolygonF([
            project_point(min_x, min_y),
            project_point(max_x, min_y),
            project_point(max_x, max_y),
            project_point(min_x, max_y),
        ])
        self._bounds = self._board.boundingRect().adjusted(-30, -45, 30, 30)
        self._component_polygons = {
            component.id: self._component_polygon(component)
            for component in circuit.components
        }
        self.update()

    def set_engine(self, engine):
        self.engine = engine
        self.update()

    def boundingRect(self):
        return self._bounds or QRectF(-100, -100, 200, 200)

    def component_at(self, point):
        if not self.circuit:
            return None
        components = sorted(
            self.circuit.components,
            key=lambda component: component.x + component.y,
            reverse=True,
        )
        for component in components:
            polygon = self._component_polygons[component.id]
            if polygon.containsPoint(point, Qt.FillRule.OddEvenFill):
                return component
        return None

    def _component_polygon(self, component):
        spec = COMPONENT_TYPES[component.type]
        x, y, w, h = component.x, component.y, spec["w"], spec["h"]
        return QPolygonF([
            project_point(x, y, self.HEIGHT),
            project_point(x + w, y, self.HEIGHT),
            project_point(x + w, y + h, self.HEIGHT),
            project_point(x, y + h, self.HEIGHT),
        ])

    @staticmethod
    def _draw_polygon(painter, points, color, outline=None):
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(outline or color, 1))
        painter.drawPolygon(QPolygonF(points))

    def _port_position(self, component_id, port_name):
        component = self._components_by_id[component_id]
        spec = COMPONENT_TYPES[component.type]
        outputs = dict(spec["outputs"])
        inputs = dict(spec["inputs"])
        if port_name in outputs:
            return project_point(component.x + spec["w"], component.y + outputs[port_name], self.HEIGHT + 5)
        if port_name in inputs:
            return project_point(component.x, component.y + inputs[port_name], self.HEIGHT + 5)
        raise KeyError(f"Port necunoscut: {component_id}.{port_name}")

    def paint(self, painter, option, widget=None):
        if not self.circuit:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_polygon(painter, self._board, QColor("#243447"), QColor("#64748b"))

        min_x = min((c.x for c in self.circuit.components), default=0)
        max_x = max((c.x + COMPONENT_TYPES[c.type]["w"] for c in self.circuit.components), default=500)
        min_y = min((c.y for c in self.circuit.components), default=0)
        max_y = max((c.y + COMPONENT_TYPES[c.type]["h"] for c in self.circuit.components), default=300)
        painter.setPen(QPen(QColor("#34495e"), 1))
        for x in range(int(min_x // 160) * 160, int(max_x) + 1, 160):
            painter.drawLine(project_point(x, min_y), project_point(x, max_y))
        for y in range(int(min_y // 120) * 120, int(max_y) + 1, 120):
            painter.drawLine(project_point(min_x, y), project_point(max_x, y))

        self._paint_wires(painter)
        self._paint_components(painter)

    def _paint_wires(self, painter):
        for wire in self.circuit.wires:
            start = self._port_position(*wire.src)
            end = self._port_position(*wire.dst)
            path = QPainterPath(start)
            for x, y in wire.points:
                path.lineTo(project_point(x, y, self.HEIGHT + 5))
            path.lineTo(end)

            active = bool(self.engine and self.engine.signals.get(tuple(wire.src), False))
            color = QColor("#22c55e") if active else QColor("#9aa9b9")
            width = 4 if wire.style == "thick" or active else 2
            pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            if wire.style in ("dashed", "signal"):
                pen.setStyle(Qt.PenStyle.DashLine if wire.style == "dashed" else Qt.PenStyle.DashDotLine)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(pen)
            painter.drawPath(path)

            if active and path.length():
                phase = (self.engine.time * 0.8) % 1
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#bbf7d0"))
                for offset in (0, 0.33, 0.66):
                    point = path.pointAtPercent((phase + offset) % 1)
                    painter.drawEllipse(point, 3.5, 3.5)

    def _paint_components(self, painter):
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
        components = sorted(self.circuit.components, key=lambda component: component.x + component.y)
        for component in components:
            spec = COMPONENT_TYPES[component.type]
            x, y, w, h = component.x, component.y, spec["w"], spec["h"]
            bottom = [
                project_point(x, y),
                project_point(x + w, y),
                project_point(x + w, y + h),
                project_point(x, y + h),
            ]
            top = list(self._component_polygons[component.id])
            active = bool(self.engine and self.engine.active.get(component.id, False))

            top_color = QColor("#3b82f6") if spec["kind"] == "rail" else QColor("#64748b")
            if active:
                top_color = QColor("#16a34a")
            side_color = QColor(top_color).darker(155)
            front_color = QColor(top_color).darker(125)
            self._draw_polygon(painter, [bottom[1], bottom[2], top[2], top[1]], side_color, QColor("#263445"))
            self._draw_polygon(painter, [bottom[2], bottom[3], top[3], top[2]], front_color, QColor("#263445"))
            self._draw_polygon(painter, top, top_color, QColor("#d1dbe6"))

            top_bounds = QPolygonF(top).boundingRect()
            label = component.tag or spec["title"] or component.type
            status = self.engine.status_text(component.id) if self.engine else ""
            painter.setPen(QColor("#ffffff"))
            label_rect = top_bounds.adjusted(2, 1, -2, -top_bounds.height() / 2 if status else -2)
            painter.drawText(label_rect,
                             Qt.AlignmentFlag.AlignCenter, label)
            if status:
                painter.setPen(QColor("#dcfce7") if active else QColor("#dbeafe"))
                painter.setFont(QFont("Segoe UI", 6))
                painter.drawText(top_bounds.adjusted(2, top_bounds.height() / 2, -2, -1),
                                 Qt.AlignmentFlag.AlignCenter, status)
                painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))

            for port, _ in [*spec["inputs"], *spec["outputs"]]:
                point = self._port_position(component.id, port)
                energized = bool(self.engine and self.engine.signals.get((component.id, port), False))
                painter.setPen(QPen(QColor("#1f2937"), 1))
                painter.setBrush(QColor("#86efac") if energized else QColor("#fbbf24"))
                painter.drawEllipse(point, 3, 3)


class Sim3DScene(QGraphicsScene):
    tag_clicked = Signal(str)
    tag_pressed = Signal(str)
    tag_released = Signal(str)

    def __init__(self):
        super().__init__()
        self.panel = PanelItem()
        self.addItem(self.panel)
        self._held = None

    def load(self, circuit):
        self.panel.set_circuit(circuit)
        self.setSceneRect(self.panel.boundingRect())

    def refresh(self, engine):
        self.panel.set_engine(engine)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            component = self.panel.component_at(event.scenePos())
            if component:
                spec = COMPONENT_TYPES[component.type]
                if spec["kind"] == "contact" and component.tag.strip():
                    tag = component.tag.strip()
                    if spec["momentary"]:
                        self._held = tag
                        self.tag_pressed.emit(tag)
                    else:
                        self.tag_clicked.emit(tag)
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._held is not None:
            tag, self._held = self._held, None
            self.tag_released.emit(tag)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class Sim3DView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setBackgroundBrush(QColor("#111827"))

    def fit_scene(self):
        if not self.scene().sceneRect().isEmpty():
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
        else:
            super().wheelEvent(event)
