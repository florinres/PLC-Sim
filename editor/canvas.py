import json

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFormLayout, QGraphicsScene,
                               QGraphicsView, QLineEdit)

from core.library import COMPONENT_TYPES, GRID
from core.model import Circuit, Component, Wire, WIRE_STYLES
from core.validation import duplicate_output_tags
from editor.items import ComponentItem, PortItem, WireHandleItem, WireItem


def snap(v):
    return round(v / GRID) * GRID


COMPONENT_SPACING = 24


class PropsDialog(QDialog):
    """Dialog generic: editează adresa (tag) și parametrii unei componente."""

    def __init__(self, parent, item):
        super().__init__(parent)
        self.setWindowTitle(f"Proprietăți - {item.spec['label'].strip()}")
        form = QFormLayout(self)
        self.tag_edit = None
        self.param_edits = {}
        if item.has_tag:
            self.tag_edit = QLineEdit(item.tag)
            form.addRow("Adresă / nume", self.tag_edit)
        for key, val in item.params.items():
            self.param_edits[key] = QLineEdit(str(val))
            form.addRow(key, self.param_edits[key])
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def apply(self, item):
        if self.tag_edit is not None:
            item.tag = self.tag_edit.text().strip()
        for key, edit in self.param_edits.items():
            item.params[key] = edit.text().strip()
        item.update()


class CircuitScene(QGraphicsScene):
    def __init__(self):
        super().__init__(0, 0, 2400, 1400)
        self._counter = 0
        self._temp_wire = None
        self._wire_style = "solid"
        self._undo, self._redo = [], []
        self._press_state = None   # stare înainte de un click (pentru a detecta mutări)
        self._wire_state = None    # stare înainte de a începe un fir
        self._last_paste = None
        self._alignment_guides = []
        self._suppress_guides = False

    # ---------- fundal cu grilă ----------
    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor("#f8fafc"))
        painter.setPen(QPen(QColor("#e5ebf2"), 1))
        x0 = int(rect.left()) - int(rect.left()) % GRID
        y0 = int(rect.top()) - int(rect.top()) % GRID
        for x in range(x0, int(rect.right()) + 1, GRID):
            for y in range(y0, int(rect.bottom()) + 1, GRID):
                painter.drawPoint(x, y)
        painter.setPen(QPen(QColor("#d5dee9"), 1))
        major_grid = GRID * 5
        x0 = int(rect.left()) - int(rect.left()) % major_grid
        y0 = int(rect.top()) - int(rect.top()) % major_grid
        for x in range(x0, int(rect.right()) + 1, major_grid):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(y0, int(rect.bottom()) + 1, major_grid):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

    def drawForeground(self, painter, rect):
        if not self._alignment_guides:
            return
        painter.save()
        painter.setPen(QPen(QColor("#2563eb"), 1.5, Qt.PenStyle.DashLine))
        for orientation, position in self._alignment_guides:
            if orientation == "v":
                painter.drawLine(QPointF(position, rect.top()), QPointF(position, rect.bottom()))
            else:
                painter.drawLine(QPointF(rect.left(), position), QPointF(rect.right(), position))
        painter.restore()

    def alignment_position(self, item, proposed):
        if self._suppress_guides:
            return QPointF(round(proposed.x() / GRID) * GRID, round(proposed.y() / GRID) * GRID)
        threshold = 8
        candidates = [other for other in self.components() if other is not item]
        if not candidates:
            self._alignment_guides = []
            return QPointF(round(proposed.x() / GRID) * GRID, round(proposed.y() / GRID) * GRID)

        x_values = [(other.pos().x(), "left") for other in candidates]
        x_values += [(other.pos().x() + other.w / 2, "center") for other in candidates]
        x_values += [(other.pos().x() + other.w, "right") for other in candidates]
        y_values = [(other.pos().y(), "top") for other in candidates]
        y_values += [(other.pos().y() + other.h / 2, "middle") for other in candidates]
        y_values += [(other.pos().y() + other.h, "bottom") for other in candidates]
        target_x = [(proposed.x(), "left"), (proposed.x() + item.w / 2, "center"),
                    (proposed.x() + item.w, "right")]
        target_y = [(proposed.y(), "top"), (proposed.y() + item.h / 2, "middle"),
                    (proposed.y() + item.h, "bottom")]

        best_x = min(((abs(target - candidate), candidate, target_name, candidate_name)
                      for target, target_name in target_x
                      for candidate, candidate_name in x_values),
                     key=lambda entry: entry[0], default=None)
        best_y = min(((abs(target - candidate), candidate, target_name, candidate_name)
                      for target, target_name in target_y
                      for candidate, candidate_name in y_values),
                     key=lambda entry: entry[0], default=None)

        x, y = proposed.x(), proposed.y()
        guides = []
        if best_x and best_x[0] <= threshold:
            _, candidate, target_name, _ = best_x
            offset = {"left": 0, "center": item.w / 2, "right": item.w}[target_name]
            x = candidate - offset
            guides.append(("v", candidate))
        if best_y and best_y[0] <= threshold:
            _, candidate, target_name, _ = best_y
            offset = {"top": 0, "middle": item.h / 2, "bottom": item.h}[target_name]
            y = candidate - offset
            guides.append(("h", candidate))
        self._alignment_guides = guides
        return self._free_position(QPointF(x, y), QRectF(0, 0, item.w, item.h), exclude=item)

    # ---------- componente ----------
    def components(self):
        return [i for i in self.items() if isinstance(i, ComponentItem)]

    def wires(self):
        return [i for i in self.items() if isinstance(i, WireItem) and i.dst is not None]

    def _new_id(self, ctype):
        existing = {c.comp_id for c in self.components()}
        while True:
            self._counter += 1
            cid = f"{ctype.lower()}{self._counter}"
            if cid not in existing:
                return cid

    def _component_space(self, pos, size):
        return QRectF(pos.x() - COMPONENT_SPACING, pos.y() - COMPONENT_SPACING,
                      size.width() + 2 * COMPONENT_SPACING,
                      size.height() + 2 * COMPONENT_SPACING)

    def _free_position(self, pos, size, exclude=None):
        pos = QPointF(snap(pos.x()), snap(pos.y()))
        if not any(
            self._component_space(pos, size).intersects(
                self._component_space(other.pos(), QRectF(0, 0, other.w, other.h)))
            for other in self.components()
            if other is not exclude
        ):
            return pos

        for radius in range(1, 31):
            for dx in range(-radius, radius + 1):
                for dy in (-radius, radius):
                    candidate = QPointF(pos.x() + dx * GRID, pos.y() + dy * GRID)
                    if not any(
                        self._component_space(candidate, size).intersects(
                            self._component_space(other.pos(), QRectF(0, 0, other.w, other.h)))
                        for other in self.components()
                        if other is not exclude
                    ):
                        return candidate
            for dy in range(-radius + 1, radius):
                for dx in (-radius, radius):
                    candidate = QPointF(pos.x() + dx * GRID, pos.y() + dy * GRID)
                    if not any(
                        self._component_space(candidate, size).intersects(
                            self._component_space(other.pos(), QRectF(0, 0, other.w, other.h)))
                        for other in self.components()
                        if other is not exclude
                    ):
                        return candidate
        return pos

    def add_component(self, ctype, pos, comp_id=None, tag=None, params=None, center=False,
                      avoid_overlap=True):
        spec = COMPONENT_TYPES[ctype]
        if tag is None:
            tag = spec.get("default_tag", "")
        item = ComponentItem(comp_id or self._new_id(ctype), ctype, tag, params)
        if center:
            pos = QPointF(pos.x() - spec["w"] / 2, pos.y() - spec["h"] / 2)
        if avoid_overlap:
            pos = self._free_position(pos, QRectF(0, 0, spec["w"], spec["h"]))
        self.addItem(item)
        item.setPos(pos)  # itemChange face snap pe grilă
        return item

    def place(self, ctype, pos, center=True):
        """Adaugă o componentă nouă (cu undo) și o selectează."""
        self.push_undo()
        self.clearSelection()
        item = self.add_component(ctype, pos, center=center)
        item.setSelected(True)
        return item

    def connect_ports(self, a, b, style="solid", points=None):
        """Conectează două porturi (ieșire -> intrare). Întoarce firul sau None."""
        if a.kind == "in" and b.kind == "out":
            a, b = b, a
        if a.kind != "out" or b.kind != "in" or a.component is b.component:
            return None
        if any(w.src is a and w.dst is b for w in a.wires):  # fără duplicate
            return None
        wire = WireItem(a, style)
        self.addItem(wire)
        wire.connect_to(b)
        wire.set_points(points or [])
        return wire

    # ---------- undo / redo (instantanee ale întregului circuit) ----------
    def _state(self):
        d = self.to_circuit().to_dict()
        d["components"].sort(key=lambda c: c["id"])
        d["wires"].sort(key=lambda w: (w["from"], w["to"]))
        return json.dumps(d, sort_keys=True)

    def push_undo(self, state=None):
        self._undo.append(state if state is not None else self._state())
        del self._undo[:-100]
        self._redo.clear()

    def reset_history(self):
        self._undo.clear()
        self._redo.clear()
        self._last_paste = None

    def _restore(self, state):
        self.load_circuit(Circuit.from_dict(json.loads(state)))

    def undo(self):
        if self._undo:
            self._redo.append(self._state())
            self._restore(self._undo.pop())

    def redo(self):
        if self._redo:
            self._undo.append(self._state())
            self._restore(self._redo.pop())

    # ---------- clipboard: taie / copiază / lipește / duplică ----------
    def _selection_data(self):
        comps = [i for i in self.selectedItems() if isinstance(i, ComponentItem)]
        if not comps:
            return None
        ids = {c.comp_id for c in comps}
        return {
            "lad": 1,
            "components": [dict(id=c.comp_id, type=c.ctype, x=c.pos().x(), y=c.pos().y(),
                                tag=c.tag, params=dict(c.params)) for c in comps],
            "wires": [{"from": [w.src.component.comp_id, w.src.name],
                       "to": [w.dst.component.comp_id, w.dst.name], "style": w.style,
                       "points": [[x, y] for x, y in w.points]}
                      for w in self.wires()
                      if w.src.component.comp_id in ids and w.dst.component.comp_id in ids],
        }

    def copy_selection(self):
        data = self._selection_data()
        if data:
            QApplication.clipboard().setText(json.dumps(data))  # funcționează și între ferestre
        return bool(data)

    def cut_selection(self):
        if self.copy_selection():
            self.delete_selected()

    def _insert(self, data, dx, dy):
        self.push_undo()
        self.clearSelection()
        mapping = {}
        for c in data["components"]:
            if c.get("type") not in COMPONENT_TYPES:
                continue
            item = self.add_component(c["type"], QPointF(c["x"] + dx, c["y"] + dy),
                                      tag=c.get("tag", ""), params=c.get("params", {}))
            item.setSelected(True)
            mapping[c["id"]] = item
        for w in data.get("wires", []):
            a, b = mapping.get(w["from"][0]), mapping.get(w["to"][0])
            if a and b and w["from"][1] in a.ports and w["to"][1] in b.ports:
                self.connect_ports(a.ports[w["from"][1]], b.ports[w["to"][1]],
                                   w.get("style", "solid"), w.get("points", []))

    def paste(self, at=None):
        """Lipește din clipboard. 'at' = poziția scenei (cursorul); None = decalat cu 40 px."""
        try:
            data = json.loads(QApplication.clipboard().text())
            comps = data["components"] if isinstance(data, dict) and data.get("lad") == 1 else []
        except (ValueError, KeyError, TypeError):
            return False
        if not comps:
            return False
        minx, miny = min(c["x"] for c in comps), min(c["y"] for c in comps)
        ox, oy = (snap(at.x()), snap(at.y())) if at is not None else (minx + 40, miny + 40)
        if self._last_paste == (ox, oy):  # lipiri repetate: nu se suprapun exact
            ox, oy = ox + 40, oy + 40
        self._last_paste = (ox, oy)
        self._insert(data, ox - minx, oy - miny)
        return True

    def duplicate_selection(self):
        data = self._selection_data()
        if data:
            self._insert(data, 40, 40)

    def select_all(self):
        for i in self.items():
            if isinstance(i, (ComponentItem, WireItem)):
                i.setSelected(True)

    def set_wire_style(self, style):
        if style not in WIRE_STYLES:
            raise ValueError(f"Tip de fir necunoscut: {style}")
        selected_wires = [i for i in self.selectedItems() if isinstance(i, WireItem)]
        changed = [wire for wire in selected_wires if wire.style != style]
        if changed:
            self.push_undo()
            for wire in changed:
                wire.set_style(style)
        self._wire_style = style

    def _set_component_positions(self, positions):
        selected = [item for item in self.selectedItems() if isinstance(item, ComponentItem)]
        changed = [(item, positions[item]) for item in selected
                   if item in positions and item.pos() != positions[item]]
        if not changed:
            return
        self.push_undo()
        self._suppress_guides = True
        for item, pos in changed:
            item.setPos(pos)
        self._suppress_guides = False
        self._alignment_guides = []

    def align_selected(self, direction):
        items = [item for item in self.selectedItems() if isinstance(item, ComponentItem)]
        if len(items) < 2:
            return
        if direction == "left":
            reference = min(item.pos().x() for item in items)
            positions = {item: QPointF(reference, item.pos().y()) for item in items}
        elif direction == "center":
            reference = sum(item.pos().x() + item.w / 2 for item in items) / len(items)
            positions = {item: QPointF(reference - item.w / 2, item.pos().y()) for item in items}
        elif direction == "right":
            reference = max(item.pos().x() + item.w for item in items)
            positions = {item: QPointF(reference - item.w, item.pos().y()) for item in items}
        elif direction == "top":
            reference = min(item.pos().y() for item in items)
            positions = {item: QPointF(item.pos().x(), reference) for item in items}
        elif direction == "middle":
            reference = sum(item.pos().y() + item.h / 2 for item in items) / len(items)
            positions = {item: QPointF(item.pos().x(), reference - item.h / 2) for item in items}
        else:
            reference = max(item.pos().y() + item.h for item in items)
            positions = {item: QPointF(item.pos().x(), reference - item.h) for item in items}
        self._set_component_positions(positions)

    def distribute_selected(self, orientation):
        items = [item for item in self.selectedItems() if isinstance(item, ComponentItem)]
        if len(items) < 3:
            return
        if orientation == "horizontal":
            items.sort(key=lambda item: item.pos().x())
            span = items[-1].pos().x() - items[0].pos().x()
            step = span / (len(items) - 1)
            positions = {
                item: QPointF(items[0].pos().x() + step * index, item.pos().y())
                for index, item in enumerate(items)
            }
        else:
            items.sort(key=lambda item: item.pos().y())
            span = items[-1].pos().y() - items[0].pos().y()
            step = span / (len(items) - 1)
            positions = {
                item: QPointF(item.pos().x(), items[0].pos().y() + step * index)
                for index, item in enumerate(items)
            }
        self._set_component_positions(positions)

    def validate(self):
        issues = []
        components = self.components()
        by_id = {item.comp_id: item for item in components}

        for tag, component_ids in duplicate_output_tags(self.to_circuit()).items():
            ids = ", ".join(component_ids)
            issues.append(("error", f"Adresă de ieșire duplicată „{tag}” în: {ids}"))

        for item in components:
            for port in item.ports.values():
                if not port.wires:
                    issues.append(("warning", f"{item.comp_id} · portul {port.name} nu este conectat"))

        logic = {item.comp_id: item.spec["logic"] for item in components}
        if "rail_l" not in logic.values():
            issues.append(("warning", "Lipsește șina stângă (L+)"))
        if "rail_r" not in logic.values():
            issues.append(("warning", "Lipsește șina dreaptă (L-)"))

        graph = {component_id: [] for component_id in by_id}
        for wire in self.wires():
            graph.setdefault(wire.src.component.comp_id, []).append(wire.dst.component.comp_id)
        visited, active, cycle_found = set(), set(), False

        def visit(component_id):
            nonlocal cycle_found
            if component_id in active:
                cycle_found = True
                return
            if component_id in visited:
                return
            active.add(component_id)
            for target in graph.get(component_id, []):
                visit(target)
            active.remove(component_id)
            visited.add(component_id)

        for component_id in graph:
            visit(component_id)
        if cycle_found:
            issues.append(("error", "Circuitul conține cel puțin o buclă de fir"))
        return issues

    # ---------- mouse: tragere fir de la un port ----------
    def _port_at(self, pos):
        for it in self.items(QRectF(pos.x() - 8, pos.y() - 8, 16, 16)):
            if isinstance(it, PortItem):
                return it
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            port = self._port_at(e.scenePos())
            if port:
                self._wire_state = self._state()
                self._temp_wire = WireItem(port, self._wire_style)
                self.addItem(self._temp_wire)
                self._temp_wire.update_path(e.scenePos())
                e.accept()
                return
            self._press_state = self._state()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._temp_wire:
            self._temp_wire.update_path(e.scenePos())
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._temp_wire:
            start = self._temp_wire.src
            self.removeItem(self._temp_wire)
            self._temp_wire = None
            target = self._port_at(e.scenePos())
            if target and target is not start and self.connect_ports(start, target, self._wire_style):
                self.push_undo(self._wire_state)
            e.accept()
            return
        before, self._press_state = self._press_state, None
        super().mouseReleaseEvent(e)
        self._alignment_guides = []
        self.update()
        if before is not None and self._state() != before:  # componente mutate
            self.push_undo(before)

    def mouseDoubleClickEvent(self, e):
        item = self.itemAt(e.scenePos(), QTransform())
        while item is not None and not isinstance(item, ComponentItem):
            if isinstance(item, WireItem):
                break
            item = item.parentItem()
        if item and item.editable:
            self.edit_component(item)
            e.accept()
            return
        if isinstance(item, WireItem):
            before = self._state()
            item.insert_waypoint(e.scenePos())
            self.push_undo(before)
            item.setSelected(True)
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def edit_component(self, item):
        if not item.editable or not self.views():
            return
        before = self._state()
        dlg = PropsDialog(self.views()[0], item)
        if dlg.exec():
            dlg.apply(item)
            self.push_undo(before)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            e.accept()
            return
        super().keyPressEvent(e)

    def delete_selected(self):
        sel = self.selectedItems()
        if not sel:
            return
        handles = [item for item in sel if isinstance(item, WireHandleItem)]
        if handles:
            self.push_undo()
            for handle in handles:
                handle.wire.remove_waypoint(handle)
            return
        self.push_undo()
        comps = [i for i in sel if isinstance(i, ComponentItem)]
        wires = {i for i in sel if isinstance(i, WireItem)}
        for c in comps:
            for port in c.ports.values():
                wires.update(port.wires)
        for w in wires:
            w.detach()
            self.removeItem(w)
        for c in comps:
            self.removeItem(c)

    # ---------- conversie scenă <-> model ----------
    def to_circuit(self):
        comps = [Component(c.comp_id, c.ctype, c.pos().x(), c.pos().y(), c.tag, dict(c.params))
                 for c in self.components()]
        wires = [Wire((w.src.component.comp_id, w.src.name), (w.dst.component.comp_id, w.dst.name),
                      w.style, [(x, y) for x, y in w.points])
                 for w in self.wires()]
        return Circuit(comps, wires)

    def load_circuit(self, circuit):
        self.clear()
        self._counter = 0
        by_id = {}
        for c in circuit.components:
            by_id[c.id] = self.add_component(c.type, QPointF(c.x, c.y), comp_id=c.id,
                                             tag=c.tag, params=c.params, avoid_overlap=False)
        for w in circuit.wires:
            a = by_id[w.src[0]].ports[w.src[1]]
            b = by_id[w.dst[0]].ports[w.dst[1]]
            self.connect_ports(a, b, w.style, w.points)


class MiniMapView(QGraphicsView):
    def __init__(self, main_view):
        super().__init__(main_view.scene(), main_view)
        self.main_view = main_view
        self.setFixedSize(210, 135)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setStyleSheet("background: rgba(255,255,255,220); border: 1px solid #94a3b8; border-radius: 8px;")
        self.setInteractive(False)
        self.scene().changed.connect(self.sync)
        self.sync()

    def sync(self):
        rect = self.scene().itemsBoundingRect()
        if not rect.isNull():
            self.fitInView(rect.adjusted(-30, -30, 30, 30), Qt.AspectRatioMode.KeepAspectRatio)
        self.viewport().update()

    def drawForeground(self, painter, rect):
        viewport_polygon = self.main_view.mapToScene(self.main_view.viewport().rect())
        polygon = QPolygonF([viewport_polygon.at(index) for index in range(viewport_polygon.size())])
        painter.setPen(QPen(QColor("#2563eb"), 2))
        painter.setBrush(QColor(37, 99, 235, 24))
        painter.drawPolygon(polygon)

    def mousePressEvent(self, event):
        self.main_view.centerOn(self.mapToScene(event.position().toPoint()))


class CircuitView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setAcceptDrops(True)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self._minimap = MiniMapView(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._minimap.move(self.width() - self._minimap.width() - 16,
                           self.height() - self._minimap.height() - 16)
        self._minimap.raise_()

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        self._minimap.viewport().update()

    def toggle_minimap(self, visible):
        self._minimap.setVisible(visible)

    def dragEnterEvent(self, e):
        if e.mimeData().hasText():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        ctype = e.mimeData().text()
        if ctype in COMPONENT_TYPES:
            self.scene().place(ctype, self.mapToScene(e.position().toPoint()))
            e.acceptProposedAction()

    def center_scene_pos(self):
        return self.mapToScene(self.viewport().rect().center())

    def cursor_scene_pos(self):
        """Poziția cursorului în scenă, sau None dacă nu e deasupra canvas-ului."""
        from PySide6.QtGui import QCursor
        if not self.viewport().underMouse():
            return None
        return self.mapToScene(self.viewport().mapFromGlobal(QCursor.pos()))

    def zoom(self, factor):
        self.scale(factor, factor)

    def fit_all(self):
        rect = self.scene().itemsBoundingRect()
        if not rect.isNull():
            self.fitInView(rect.adjusted(-40, -40, 40, 40), Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, e):  # Ctrl + rotiță = zoom
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.15 if e.angleDelta().y() > 0 else 1 / 1.15)
        else:
            super().wheelEvent(e)