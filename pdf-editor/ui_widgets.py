# -*- coding: utf-8 -*-
"""
UI Widgets - Dialogs, Drag-and-Drop Thumbnail List, and Interactive PDF Canvas.
"""

from __future__ import annotations

import io
from typing import Any, Callable, List, Optional, Tuple

import fitz
from PySide6.QtCore import QBuffer, QIODevice, QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QIcon,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from pdf_backend import WINDOWS_FONTS, BASE14_FONTS, ImageObjectItem, TextSpanItem


# ----------------------------------------------------------------------
# Signature Drawing Pad Dialog (Mouse)
# ----------------------------------------------------------------------
class _SignatureCanvas(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(460, 200)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._strokes: List[Tuple[QColor, int, QPainterPath]] = []
        self._current_path: Optional[QPainterPath] = None
        self.pen_color = QColor("#0B2545")
        self.pen_width = 3

    def clear(self) -> None:
        self._strokes.clear()
        self._current_path = None
        self.update()

    def is_empty(self) -> bool:
        return len(self._strokes) == 0

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._current_path = QPainterPath(event.position())
            self._strokes.append((QColor(self.pen_color), self.pen_width, self._current_path))
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._current_path is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self._current_path.lineTo(event.position())
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._current_path = None

    def paintEvent(self, event: Any) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#CBD5E1"), 1, Qt.PenStyle.DashLine))
        painter.drawLine(20, self.height() - 36, self.width() - 20, self.height() - 36)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for col, w, path in self._strokes:
            pen = QPen(col, w, Qt.PenStyle.SolidCap if hasattr(Qt.PenStyle, "SolidCap") else Qt.PenStyle.SolidLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)

    def to_transparent_png(self) -> bytes:
        img = QImage(self.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for col, w, path in self._strokes:
            pen = QPen(col, w)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)
        painter.end()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return bytes(buf.data())


class SignaturePadDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Buat Tanda Tangan dengan Mouse")
        self.setModal(True)
        layout = QVBoxLayout(self)

        hint = QLabel("Gambar tanda tangan Anda di area putih menggunakan mouse:")
        layout.addWidget(hint)

        self.canvas = _SignatureCanvas(self)
        layout.addWidget(self.canvas)

        ctrl = QHBoxLayout()
        btn_color = QPushButton("Warna Tinta")
        btn_color.clicked.connect(self._pick_color)
        ctrl.addWidget(btn_color)

        ctrl.addWidget(QLabel("Ketebalan:"))
        self.spin_width = QSpinBox()
        self.spin_width.setRange(1, 10)
        self.spin_width.setValue(3)
        self.spin_width.valueChanged.connect(lambda v: setattr(self.canvas, "pen_width", v))
        ctrl.addWidget(self.spin_width)

        btn_clear = QPushButton("Hapus / Ulang")
        btn_clear.clicked.connect(self.canvas.clear)
        ctrl.addWidget(btn_clear)
        ctrl.addStretch()
        layout.addLayout(ctrl)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self.canvas.pen_color, self, "Pilih Warna Tinta")
        if c.isValid():
            self.canvas.pen_color = c

    def _on_accept(self) -> None:
        if self.canvas.is_empty():
            QMessageBox.warning(self, "Kosong", "Silakan gambar tanda tangan terlebih dahulu.")
            return
        self.accept()

    def get_png_bytes(self) -> bytes:
        return self.canvas.to_transparent_png()


# ----------------------------------------------------------------------
# Text Editor Dialog
# ----------------------------------------------------------------------
class TextEditorDialog(QDialog):
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "Teks PDF",
        initial_text: str = "",
        initial_font: str = "Arial",
        initial_size: float = 12.0,
        initial_color: str = "#000000",
        initial_x: float = 50.0,
        initial_y: float = 100.0,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        self._color = QColor(initial_color)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_edit = QLineEdit(initial_text)
        form.addRow("Teks:", self.txt_edit)

        self.cmb_font = QComboBox()
        font_names = list(WINDOWS_FONTS.keys()) + list(BASE14_FONTS.keys())
        self.cmb_font.addItems(font_names)
        if initial_font in font_names:
            self.cmb_font.setCurrentText(initial_font)
        form.addRow("Font:", self.cmb_font)

        self.spin_size = QDoubleSpinBox()
        self.spin_size.setRange(4.0, 144.0)
        self.spin_size.setValue(max(4.0, initial_size))
        form.addRow("Ukuran:", self.spin_size)

        self.btn_color = QPushButton(self._color.name())
        self.btn_color.setStyleSheet(f"background-color: {self._color.name()}; color: white;")
        self.btn_color.clicked.connect(self._pick_color)
        form.addRow("Warna:", self.btn_color)

        pos_row = QHBoxLayout()
        self.spin_x = QDoubleSpinBox()
        self.spin_x.setRange(0, 5000)
        self.spin_x.setValue(initial_x)
        self.spin_y = QDoubleSpinBox()
        self.spin_y.setRange(0, 5000)
        self.spin_y.setValue(initial_y)
        pos_row.addWidget(QLabel("X:"))
        pos_row.addWidget(self.spin_x)
        pos_row.addWidget(QLabel("Y:"))
        pos_row.addWidget(self.spin_y)
        form.addRow("Posisi:", pos_row)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self._color, self, "Pilih Warna Teks")
        if c.isValid():
            self._color = c
            self.btn_color.setText(c.name())
            self.btn_color.setStyleSheet(f"background-color: {c.name()}; color: white;")

    def values(self) -> dict[str, Any]:
        return {
            "text": self.txt_edit.text(),
            "font": self.cmb_font.currentText(),
            "size": self.spin_size.value(),
            "color": self._color.name(),
            "x": self.spin_x.value(),
            "y": self.spin_y.value(),
        }


# ----------------------------------------------------------------------
# Stamp Dialog
# ----------------------------------------------------------------------
class StampDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Pengaturan Stempel")
        self._color = QColor("#CC0000")
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.cmb_preset = QComboBox()
        self.cmb_preset.setEditable(True)
        self.cmb_preset.addItems(["APPROVED", "CONFIDENTIAL", "DRAFT", "PAID", "REJECTED", "RAHASIA", "SELESAI"])
        form.addRow("Teks Stempel:", self.cmb_preset)

        self.spin_size = QSpinBox()
        self.spin_size.setRange(10, 72)
        self.spin_size.setValue(22)
        form.addRow("Ukuran:", self.spin_size)

        self.btn_color = QPushButton(self._color.name())
        self.btn_color.setStyleSheet(f"background-color: {self._color.name()}; color: white;")
        self.btn_color.clicked.connect(self._pick_color)
        form.addRow("Warna:", self.btn_color)

        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self._color, self, "Pilih Warna Stempel")
        if c.isValid():
            self._color = c
            self.btn_color.setText(c.name())
            self.btn_color.setStyleSheet(f"background-color: {c.name()}; color: white;")

    def values(self) -> Tuple[str, str, float]:
        return self.cmb_preset.currentText().strip(), self._color.name(), float(self.spin_size.value())


# ----------------------------------------------------------------------
# Form Field Creation Dialog
# ----------------------------------------------------------------------
class FormFieldCreateDialog(QDialog):
    def __init__(self, field_kind: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.field_kind = field_kind
        self.setWindowTitle(f"Buat Formulir: {field_kind.title()}")
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_name = QLineEdit(f"field_{field_kind}")
        form.addRow("Nama Field:", self.txt_name)

        self.txt_default = QLineEdit()
        self.chk_default = QCheckBox("Centang secara default")
        self.txt_options = QLineEdit("Pilihan 1, Pilihan 2, Pilihan 3")

        if field_kind == "text":
            form.addRow("Nilai Default:", self.txt_default)
        elif field_kind == "checkbox":
            form.addRow("Status:", self.chk_default)
        elif field_kind == "dropdown":
            form.addRow("Opsi (pisah koma):", self.txt_options)

        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> dict[str, Any]:
        opts = [o.strip() for o in self.txt_options.text().split(",") if o.strip()]
        return {
            "name": self.txt_name.text().strip() or f"field_{self.field_kind}",
            "default": self.txt_default.text(),
            "checked": self.chk_default.isChecked(),
            "options": opts,
        }


# ----------------------------------------------------------------------
# Digital Signature Dialog
# ----------------------------------------------------------------------
class DigitalSignatureDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tanda Tangan Digital")
        self.sig_bytes: Optional[bytes] = None
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_signer = QLineEdit("Pengguna PDF Editor")
        form.addRow("Nama Penandatangan:", self.txt_signer)

        self.txt_reason = QLineEdit("Dokumen Disetujui")
        form.addRow("Alasan:", self.txt_reason)

        self.lbl_sig = QLabel("(Opsional) Belum ada gambar tanda tangan")
        btn_draw = QPushButton("Gambar Tanda Tangan dengan Mouse...")
        btn_draw.clicked.connect(self._draw_sig)
        form.addRow(btn_draw, self.lbl_sig)

        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _draw_sig(self) -> None:
        dlg = SignaturePadDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.sig_bytes = dlg.get_png_bytes()
            self.lbl_sig.setText("Tanda tangan siap disertakan ✓")

    def values(self) -> Tuple[str, str, Optional[bytes]]:
        return (
            self.txt_signer.text().strip() or "Penandatangan",
            self.txt_reason.text().strip() or "Disetujui",
            self.sig_bytes,
        )


# ----------------------------------------------------------------------
# Drag-and-Drop Page Thumbnail List
# ----------------------------------------------------------------------
class PageThumbnailList(QListWidget):
    """Thumbnail sidebar supporting drag-and-drop page reordering."""

    pagesReordered = Signal(list)  # list of original 0-based page indices

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.TopToBottom)
        self.setWrapping(False)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setIconSize(QSize(120, 160))
        self.setGridSize(QSize(145, 195))
        self.setSpacing(6)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.setMinimumWidth(165)
        self.setMaximumWidth(195)

    def dropEvent(self, event: Any) -> None:
        super().dropEvent(event)
        new_order: List[int] = []
        for i in range(self.count()):
            item = self.item(i)
            idx = item.data(Qt.ItemDataRole.UserRole)
            if idx is not None:
                new_order.append(int(idx))
        if len(new_order) == self.count():
            self.pagesReordered.emit(new_order)


# ----------------------------------------------------------------------
# Interactive Selection Box for Moving / Resizing / Deleting PDF Objects
# ----------------------------------------------------------------------
class SelectionHandleBox(QGraphicsRectItem):
    """Movable & resizable selection box synced to a PDF object (annot/widget/image/text)."""

    HANDLE_SIZE = 8.0

    def __init__(
        self,
        scene_rect: QRectF,
        meta: dict[str, Any],
        on_commit: Callable[[dict[str, Any], QRectF], None],
    ) -> None:
        super().__init__(scene_rect)
        self.meta = meta
        self.on_commit = on_commit
        self._dragging_mode: Optional[str] = None
        self._press_pos = QPointF()
        self._orig_rect = QRectF(scene_rect)

        self.setPen(QPen(QColor("#2563EB"), 1.8, Qt.PenStyle.DashLine))
        self.setBrush(QBrush(QColor(37, 99, 235, 28)))
        self.setAcceptHoverEvents(True)
        self.setZValue(100)

    def _hit_corner(self, pos: QPointF) -> Optional[str]:
        r = self.rect()
        hs = self.HANDLE_SIZE + 3
        corners = {
            "tl": r.topLeft(),
            "tr": r.topRight(),
            "bl": r.bottomLeft(),
            "br": r.bottomRight(),
        }
        for name, pt in corners.items():
            if (pos - pt).manhattanLength() <= hs:
                return name
        return None

    def hoverMoveEvent(self, event: Any) -> None:
        c = self._hit_corner(event.pos())
        if c in ("tl", "br"):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif c in ("tr", "bl"):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.pos()
            self._orig_rect = QRectF(self.rect())
            self._dragging_mode = self._hit_corner(event.pos()) or "move"
            event.accept()

    def mouseMoveEvent(self, event: Any) -> None:
        if not self._dragging_mode:
            return
        delta = event.pos() - self._press_pos
        r = QRectF(self._orig_rect)
        if self._dragging_mode == "move":
            r.translate(delta)
        elif self._dragging_mode == "br":
            r.setBottomRight(r.bottomRight() + delta)
        elif self._dragging_mode == "tl":
            r.setTopLeft(r.topLeft() + delta)
        elif self._dragging_mode == "tr":
            r.setTopRight(r.topRight() + delta)
        elif self._dragging_mode == "bl":
            r.setBottomLeft(r.bottomLeft() + delta)
        r = r.normalized()
        if r.width() >= 10 and r.height() >= 8:
            self.setRect(r)
        event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:
        if self._dragging_mode and event.button() == Qt.MouseButton.LeftButton:
            self._dragging_mode = None
            if self.rect() != self._orig_rect:
                self.on_commit(self.meta, QRectF(self.rect()))
            event.accept()

    def paint(self, painter: QPainter, option: Any, widget: Optional[QWidget] = None) -> None:
        super().paint(painter, option, widget)
        r = self.rect()
        hs = self.HANDLE_SIZE
        painter.setBrush(QBrush(QColor("#2563EB")))
        painter.setPen(QPen(QColor("#FFFFFF"), 1))
        for pt in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
            painter.drawRect(QRectF(pt.x() - hs / 2, pt.y() - hs / 2, hs, hs))


# ----------------------------------------------------------------------
# Interactive PDF Page Canvas View
# ----------------------------------------------------------------------
class PDFCanvasView(QGraphicsView):
    """Interactive zoomable PDF viewport handling tools, rubberbands, ink, and object selection."""

    pdfActionRequested = Signal(str, dict)
    objectSelected = Signal(dict)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setBackgroundBrush(QBrush(QColor("#334155")))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.zoom = 1.4
        self.tool = "select"
        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        self._rubber_item: Optional[QGraphicsRectItem] = None
        self._ink_item: Optional[QGraphicsPathItem] = None
        self._drag_start: Optional[QPointF] = None
        self._ink_points: List[Tuple[float, float]] = []

        self._objects_meta: List[dict[str, Any]] = []
        self._selection_box: Optional[SelectionHandleBox] = None
        self.selected_meta: Optional[dict[str, Any]] = None

    def set_tool(self, tool_name: str) -> None:
        self.tool = tool_name
        if tool_name == "select":
            self.setCursor(Qt.CursorShape.ArrowCursor)
        elif tool_name in ("add_text", "sticky_note", "stamp", "date", "sig_mouse", "sig_image", "sig_digital"):
            self.setCursor(Qt.CursorShape.IBeamCursor if tool_name == "add_text" else Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def load_page(
        self,
        png_bytes: bytes,
        zoom: float,
        objects_meta: List[dict[str, Any]],
    ) -> None:
        self.zoom = zoom
        self._objects_meta = objects_meta
        self._selection_box = None
        self.selected_meta = None
        self._scene.clear()

        pix = QPixmap()
        pix.loadFromData(png_bytes, "PNG")
        self._pixmap_item = self._scene.addPixmap(pix)
        self._scene.setSceneRect(0, 0, pix.width(), pix.height())

    def to_pdf_point(self, scene_pt: QPointF) -> fitz.Point:
        return fitz.Point(scene_pt.x() / self.zoom, scene_pt.y() / self.zoom)

    def to_pdf_rect(self, scene_rect: QRectF) -> fitz.Rect:
        r = scene_rect.normalized()
        return fitz.Rect(
            r.left() / self.zoom,
            r.top() / self.zoom,
            r.right() / self.zoom,
            r.bottom() / self.zoom,
        )

    def to_scene_rect(self, pdf_rect: fitz.Rect) -> QRectF:
        return QRectF(
            pdf_rect.x0 * self.zoom,
            pdf_rect.y0 * self.zoom,
            pdf_rect.width * self.zoom,
            pdf_rect.height * self.zoom,
        )

    def _find_object_at(self, pdf_pt: fitz.Point) -> Optional[dict[str, Any]]:
        # Prefer annotations, widgets, images over text spans so controls on top win
        priority = {"widget": 0, "annot": 1, "image": 2, "text": 3}
        hits = [m for m in self._objects_meta if fitz.Rect(m["rect"]).contains(pdf_pt)]
        if not hits:
            return None
        hits.sort(key=lambda m: (priority.get(m["kind"], 9), fitz.Rect(m["rect"]).get_area()))
        return hits[0]

    def _show_selection_box(self, meta: dict[str, Any]) -> None:
        if self._selection_box is not None:
            self._scene.removeItem(self._selection_box)
            self._selection_box = None
        self.selected_meta = meta
        scene_rect = self.to_scene_rect(fitz.Rect(meta["rect"]))

        def _on_commit(obj_meta: dict[str, Any], new_scene_rect: QRectF) -> None:
            self.pdfActionRequested.emit(
                "transform_object",
                {"meta": obj_meta, "new_rect": self.to_pdf_rect(new_scene_rect)},
            )

        self._selection_box = SelectionHandleBox(scene_rect, meta, _on_commit)
        self._scene.addItem(self._selection_box)
        self.objectSelected.emit(meta)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self.tool == "select" and event.button() == Qt.MouseButton.LeftButton:
            scene_pt = self.mapToScene(event.pos())
            pdf_pt = self.to_pdf_point(scene_pt)
            meta = self._find_object_at(pdf_pt)
            if meta is not None:
                self.pdfActionRequested.emit("double_click_object", {"meta": meta})
                return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._pixmap_item is None:
            super().mousePressEvent(event)
            return

        scene_pt = self.mapToScene(event.pos())
        if not self._scene.sceneRect().contains(scene_pt):
            super().mousePressEvent(event)
            return

        if self.tool == "select":
            # Let active selection handle box consume click if inside it
            if self._selection_box is not None:
                item_at = self.itemAt(event.pos())
                if item_at is self._selection_box:
                    super().mousePressEvent(event)
                    return

            pdf_pt = self.to_pdf_point(scene_pt)
            meta = self._find_object_at(pdf_pt)
            if meta is not None:
                self._show_selection_box(meta)
                # Forward mousePress to the newly created handle box for immediate drag!
                if self._selection_box is not None:
                    super().mousePressEvent(event)
                return
            else:
                if self._selection_box is not None:
                    self._scene.removeItem(self._selection_box)
                    self._selection_box = None
                self.selected_meta = None
                self.objectSelected.emit({})
                super().mousePressEvent(event)
                return

        pdf_pt = self.to_pdf_point(scene_pt)

        # Single-click placement tools
        if self.tool in ("add_text", "sticky_note", "stamp", "date"):
            self.pdfActionRequested.emit(self.tool, {"point": pdf_pt})
            return

        # Freehand ink drawing
        if self.tool == "draw":
            self._drag_start = scene_pt
            self._ink_points = [(pdf_pt.x, pdf_pt.y)]
            path = QPainterPath(scene_pt)
            self._ink_item = self._scene.addPath(path, QPen(QColor("#000000"), 2.0))
            return

        # Rubberband drag tools
        self._drag_start = scene_pt
        pen = QPen(QColor("#2563EB"), 1.8, Qt.PenStyle.DashLine)
        brush = QBrush(QColor(37, 99, 235, 35))
        self._rubber_item = self._scene.addRect(QRectF(scene_pt, scene_pt), pen, brush)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.tool == "select":
            super().mouseMoveEvent(event)
            return

        scene_pt = self.mapToScene(event.pos())
        if self.tool == "draw" and self._ink_item is not None and self._drag_start is not None:
            path = self._ink_item.path()
            path.lineTo(scene_pt)
            self._ink_item.setPath(path)
            pdf_pt = self.to_pdf_point(scene_pt)
            self._ink_points.append((pdf_pt.x, pdf_pt.y))
            return

        if self._rubber_item is not None and self._drag_start is not None:
            r = QRectF(self._drag_start, scene_pt).normalized()
            self._rubber_item.setRect(r)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.tool == "select":
            super().mouseReleaseEvent(event)
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        scene_pt = self.mapToScene(event.pos())

        if self.tool == "draw" and self._ink_item is not None:
            pts = list(self._ink_points)
            self._scene.removeItem(self._ink_item)
            self._ink_item = None
            self._drag_start = None
            self._ink_points.clear()
            if len(pts) >= 2:
                self.pdfActionRequested.emit("draw", {"strokes": [pts]})
            return

        if self._rubber_item is not None and self._drag_start is not None:
            r = QRectF(self._drag_start, scene_pt).normalized()
            self._scene.removeItem(self._rubber_item)
            self._rubber_item = None
            start_pdf = self.to_pdf_point(self._drag_start)
            end_pdf = self.to_pdf_point(scene_pt)
            self._drag_start = None

            # Default click size if user clicked without dragging
            if r.width() < 6 and r.height() < 6:
                default_sizes = {
                    "add_image": (160, 110),
                    "sig_mouse": (160, 70),
                    "sig_image": (160, 70),
                    "sig_digital": (210, 80),
                    "form_text": (160, 24),
                    "form_checkbox": (18, 18),
                    "form_dropdown": (160, 24),
                    "rect": (120, 70),
                    "circle": (90, 90),
                    "arrow": (100, 0),
                }
                if self.tool in default_sizes:
                    dw, dh = default_sizes[self.tool]
                    pdf_rect = fitz.Rect(start_pdf.x, start_pdf.y, start_pdf.x + dw, start_pdf.y + dh)
                    end_pdf = fitz.Point(start_pdf.x + dw, start_pdf.y + dh)
                else:
                    return
            else:
                pdf_rect = self.to_pdf_rect(r)

            self.pdfActionRequested.emit(
                self.tool,
                {"rect": pdf_rect, "p1": start_pdf, "p2": end_pdf},
            )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.selected_meta is not None:
            self.pdfActionRequested.emit("delete_object", {"meta": self.selected_meta})
            return
        super().keyPressEvent(event)
