# -*- coding: utf-8 -*-
"""
Main Window - Windows Desktop PDF Editor UI (PySide6).
"""

from __future__ import annotations

import os
from typing import Any, List, Optional

import fitz
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from pdf_backend import BASE14_FONTS, WINDOWS_FONTS, PDFBackend
from ui_widgets import (
    DigitalSignatureDialog,
    FormFieldCreateDialog,
    PDFCanvasView,
    PageThumbnailList,
    SignaturePadDialog,
    StampDialog,
    TextEditorDialog,
)


class MainWindow(QMainWindow):
    def __init__(self, initial_file: Optional[str] = None) -> None:
        super().__init__()
        self.setWindowTitle("PDF Editor Pro - Windows")
        self.resize(1360, 860)

        self.backend = PDFBackend()
        self.current_page = 0
        self.zoom = 1.35

        # Active style defaults
        self.active_color = "#DC2626"
        self.active_fill_color: Optional[str] = None
        self.active_stroke_width = 2.0
        self.active_font = "Arial"
        self.active_font_size = 14.0

        # Pending assets for placement tools
        self._pending_image_path: Optional[str] = None
        self._pending_sig_bytes: Optional[bytes] = None
        self._pending_stamp = ("APPROVED", "#CC0000", 22.0)

        self._tool_buttons: dict[str, QToolButton] = {}

        self._build_ui()
        self._apply_stylesheet()

        if initial_file and os.path.exists(initial_file):
            self._open_path(initial_file)
        else:
            self.backend.new_document()
            self._refresh_all()

    # ------------------------------------------------------------------
    # UI Setup
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # Top Menu Bar
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")
        file_menu.addAction("Dokumen Baru", QKeySequence.StandardKey.New, self._new_doc)
        file_menu.addAction("Buka PDF...", QKeySequence.StandardKey.Open, self._open_dialog)
        file_menu.addAction("Simpan", QKeySequence.StandardKey.Save, self._save_doc)
        file_menu.addAction("Simpan Sebagai...", QKeySequence.StandardKey.SaveAs, self._save_as_doc)
        file_menu.addSeparator()
        file_menu.addAction("Keluar", self.close)

        edit_menu = menubar.addMenu("&Edit")
        self.act_undo = edit_menu.addAction("Undo", QKeySequence.StandardKey.Undo, self._undo)
        self.act_redo = edit_menu.addAction("Redo", QKeySequence.StandardKey.Redo, self._redo)

        # Quick File / Zoom Toolbar
        top_bar = QToolBar("Utama")
        top_bar.setMovable(False)
        self.addToolBar(top_bar)

        top_bar.addAction("Baru", self._new_doc)
        top_bar.addAction("Buka", self._open_dialog)
        top_bar.addAction("Simpan", self._save_doc)
        top_bar.addAction("Simpan As", self._save_as_doc)
        top_bar.addSeparator()
        top_bar.addAction("Undo", self._undo)
        top_bar.addAction("Redo", self._redo)
        top_bar.addSeparator()

        top_bar.addAction("◀ Prev", lambda: self._go_page(self.current_page - 1))
        self.lbl_page_nav = QLabel(" Hal 1 / 1 ")
        top_bar.addWidget(self.lbl_page_nav)
        top_bar.addAction("Next ▶", lambda: self._go_page(self.current_page + 1))
        top_bar.addSeparator()

        top_bar.addAction("Zoom -", lambda: self._change_zoom(-0.2))
        self.lbl_zoom = QLabel(" 135% ")
        top_bar.addWidget(self.lbl_zoom)
        top_bar.addAction("Zoom +", lambda: self._change_zoom(0.2))
        top_bar.addAction("100%", lambda: self._set_zoom(1.0))

        # Ribbon Tabs
        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(6, 4, 6, 4)
        root_layout.setSpacing(6)

        self.ribbon = QTabWidget()
        self.ribbon.setMaximumHeight(96)
        self.ribbon.addTab(self._build_content_tab(), "Edit Konten")
        self.ribbon.addTab(self._build_pages_tab(), "Manajemen Halaman")
        self.ribbon.addTab(self._build_annot_tab(), "Anotasi & Markup")
        self.ribbon.addTab(self._build_form_tab(), "Formulir & Tanda Tangan")
        root_layout.addWidget(self.ribbon)

        # Workspace Splitter: Thumbnails | Canvas | Inspector
        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_box = QWidget()
        left_lay = QVBoxLayout(left_box)
        left_lay.setContentsMargins(0, 0, 0, 0)
        lbl_thumb = QLabel("Halaman (Drag untuk urutkan)")
        lbl_thumb.setStyleSheet("font-weight: 600; padding: 4px;")
        left_lay.addWidget(lbl_thumb)
        self.thumb_list = PageThumbnailList()
        self.thumb_list.currentRowChanged.connect(self._on_thumb_selected)
        self.thumb_list.pagesReordered.connect(self._on_pages_reordered)
        left_lay.addWidget(self.thumb_list)
        splitter.addWidget(left_box)

        self.canvas = PDFCanvasView()
        self.canvas.pdfActionRequested.connect(self._handle_canvas_action)
        self.canvas.objectSelected.connect(self._on_object_selected)
        splitter.addWidget(self.canvas)

        right_panel = self._build_inspector_panel()
        splitter.addWidget(right_panel)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        root_layout.addWidget(splitter, 1)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())
        self._select_tool("select")

    def _make_tool_btn(self, text: str, tool_id: Optional[str] = None, slot: Any = None) -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setMinimumHeight(34)
        if tool_id:
            btn.setCheckable(True)
            btn.clicked.connect(lambda: self._select_tool(tool_id))
            self._tool_buttons[tool_id] = btn
        elif slot:
            btn.clicked.connect(slot)
        return btn

    def _build_content_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 6, 8, 6)

        lay.addWidget(self._make_tool_btn("Pilih / Pindah / Ubah Ukuran Objek", "select"))
        lay.addWidget(self._make_tool_btn("Tambah Teks Baru", "add_text"))
        lay.addWidget(self._make_tool_btn("Hapus Teks (Area)", "delete_text"))
        lay.addWidget(self._make_tool_btn("Tambah Gambar...", None, self._prepare_add_image))

        lay.addWidget(self._vsep())
        lay.addWidget(QLabel("Font:"))
        self.cmb_quick_font = QComboBox()
        self.cmb_quick_font.addItems(list(WINDOWS_FONTS.keys()) + list(BASE14_FONTS.keys()))
        self.cmb_quick_font.currentTextChanged.connect(lambda f: setattr(self, "active_font", f))
        lay.addWidget(self.cmb_quick_font)

        lay.addWidget(QLabel("Ukuran:"))
        self.spin_quick_size = QSpinBox()
        self.spin_quick_size.setRange(6, 120)
        self.spin_quick_size.setValue(14)
        self.spin_quick_size.valueChanged.connect(lambda v: setattr(self, "active_font_size", float(v)))
        lay.addWidget(self.spin_quick_size)

        self.btn_quick_color = QPushButton("Warna")
        self.btn_quick_color.clicked.connect(self._pick_active_color)
        lay.addWidget(self.btn_quick_color)

        lay.addStretch()
        return w

    def _build_pages_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 6, 8, 6)

        lay.addWidget(self._make_tool_btn("+ Halaman Kosong", None, self._add_blank_page))
        lay.addWidget(self._make_tool_btn("Hapus Halaman", None, self._delete_current_page))
        lay.addWidget(self._make_tool_btn("Putar Kiri 90°", None, lambda: self._rotate_current(-90)))
        lay.addWidget(self._make_tool_btn("Putar Kanan 90°", None, lambda: self._rotate_current(90)))
        lay.addWidget(self._make_tool_btn("Putar 180°", None, lambda: self._rotate_current(180)))
        lay.addWidget(self._make_tool_btn("Gandakan Halaman", None, self._duplicate_current_page))
        lay.addWidget(self._make_tool_btn("Ekstrak Halaman...", None, self._extract_pages_dialog))
        lay.addWidget(self._make_tool_btn("Gabungkan PDF...", None, self._merge_pdfs_dialog))
        lay.addWidget(self._make_tool_btn("Pisahkan PDF...", None, self._split_pdf_dialog))
        lay.addStretch()
        return w

    def _build_annot_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 6, 8, 6)

        lay.addWidget(self._make_tool_btn("Highlight", "highlight"))
        lay.addWidget(self._make_tool_btn("Underline", "underline"))
        lay.addWidget(self._make_tool_btn("Strikethrough", "strikethrough"))
        lay.addWidget(self._make_tool_btn("Sticky Note", "sticky_note"))
        lay.addWidget(self._make_tool_btn("Gambar Bebas", "draw"))
        lay.addWidget(self._make_tool_btn("Panah", "arrow"))
        lay.addWidget(self._make_tool_btn("Kotak", "rect"))
        lay.addWidget(self._make_tool_btn("Lingkaran", "circle"))
        lay.addWidget(self._make_tool_btn("Stempel...", None, self._prepare_stamp))

        lay.addWidget(self._vsep())
        btn_stroke = QPushButton("Warna Garis")
        btn_stroke.clicked.connect(self._pick_active_color)
        lay.addWidget(btn_stroke)

        btn_fill = QPushButton("Warna Isi")
        btn_fill.clicked.connect(self._pick_fill_color)
        lay.addWidget(btn_fill)

        lay.addWidget(QLabel("Tebal:"))
        spin_w = QSpinBox()
        spin_w.setRange(1, 15)
        spin_w.setValue(2)
        spin_w.valueChanged.connect(lambda v: setattr(self, "active_stroke_width", float(v)))
        lay.addWidget(spin_w)

        lay.addStretch()
        return w

    def _build_form_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 6, 8, 6)

        lay.addWidget(self._make_tool_btn("+ Field Teks", "form_text"))
        lay.addWidget(self._make_tool_btn("+ Checkbox", "form_checkbox"))
        lay.addWidget(self._make_tool_btn("+ Dropdown", "form_dropdown"))
        lay.addWidget(self._vsep())
        lay.addWidget(self._make_tool_btn("Tanda Tangan (Mouse)...", None, self._prepare_sig_mouse))
        lay.addWidget(self._make_tool_btn("Tanda Tangan (Gambar)...", None, self._prepare_sig_image))
        lay.addWidget(self._make_tool_btn("Tanda Tangan Digital", "sig_digital"))
        lay.addWidget(self._make_tool_btn("Tambah Tanggal", "date"))
        lay.addStretch()
        return w

    def _build_inspector_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(255)
        panel.setMaximumWidth(310)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(4, 4, 4, 4)

        # Selected object properties
        grp_obj = QGroupBox("Objek Terpilih")
        obj_lay = QVBoxLayout(grp_obj)
        self.lbl_sel_info = QLabel("Pilih objek, anotasi, gambar, atau klik ganda teks untuk mengedit.")
        self.lbl_sel_info.setWordWrap(True)
        obj_lay.addWidget(self.lbl_sel_info)

        self.btn_edit_sel = QPushButton("Edit Teks / Konten Terpilih")
        self.btn_edit_sel.setEnabled(False)
        self.btn_edit_sel.clicked.connect(self._edit_selected_object)
        obj_lay.addWidget(self.btn_edit_sel)

        self.btn_del_sel = QPushButton("Hapus Objek Terpilih (Del)")
        self.btn_del_sel.setEnabled(False)
        self.btn_del_sel.clicked.connect(self._delete_selected_object)
        obj_lay.addWidget(self.btn_del_sel)
        lay.addWidget(grp_obj)

        # Interactive AcroForm filler
        grp_form = QGroupBox("Isi Formulir PDF (Halaman Ini)")
        form_outer = QVBoxLayout(grp_form)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.form_container = QWidget()
        self.form_layout = QFormLayout(self.form_container)
        scroll.setWidget(self.form_container)
        form_outer.addWidget(scroll)
        lay.addWidget(grp_form, 1)

        return panel

    def _vsep(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        return line

    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow { background: #F1F5F9; }
            QTabWidget::pane { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 4px; }
            QToolButton {
                background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 4px;
                padding: 4px 10px; font-weight: 500;
            }
            QToolButton:hover { background: #E2E8F0; }
            QToolButton:checked { background: #2563EB; color: #FFFFFF; border-color: #1D4ED8; }
            QGroupBox {
                background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 6px;
                margin-top: 10px; padding-top: 10px; font-weight: 600;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            """
        )

    # ------------------------------------------------------------------
    # Tool Selection & Colors
    # ------------------------------------------------------------------
    def _select_tool(self, tool_id: str) -> None:
        for tid, btn in self._tool_buttons.items():
            btn.setChecked(tid == tool_id)
        self.canvas.set_tool(tool_id)
        tips = {
            "select": "Mode Pilih: Klik untuk memilih/geser/ubah ukuran objek; klik ganda teks untuk mengedit.",
            "add_text": "Klik pada halaman untuk menambahkan teks baru.",
            "delete_text": "Seret kotak pada area teks yang ingin dihapus.",
            "add_image": "Klik atau seret area pada halaman untuk meletakkan gambar.",
            "highlight": "Seret melintasi teks untuk memberi Highlight.",
            "underline": "Seret melintasi teks untuk memberi Garis Bawah.",
            "strikethrough": "Seret melintasi teks untuk memberi Coretan.",
            "sticky_note": "Klik pada halaman untuk menambahkan Sticky Note / Komentar.",
            "draw": "Seret mouse untuk menggambar bebas.",
            "arrow": "Seret dari pangkal ke ujung untuk membuat Panah.",
            "rect": "Seret pada halaman untuk membuat Kotak.",
            "circle": "Seret pada halaman untuk membuat Lingkaran.",
            "stamp": "Klik pada halaman untuk menempelkan Stempel.",
            "form_text": "Seret kotak untuk membuat Field Teks formulir.",
            "form_checkbox": "Klik atau seret untuk membuat Checkbox formulir.",
            "form_dropdown": "Seret kotak untuk membuat Dropdown formulir.",
            "sig_mouse": "Klik atau seret untuk menempelkan tanda tangan mouse.",
            "sig_image": "Klik atau seret untuk menempelkan gambar tanda tangan.",
            "sig_digital": "Klik atau seret untuk menambahkan blok Tanda Tangan Digital.",
            "date": "Klik pada halaman untuk menambahkan Tanggal hari ini.",
        }
        self.statusBar().showMessage(tips.get(tool_id, ""))

    def _pick_active_color(self) -> None:
        c = QColorDialog.getColor(QColor(self.active_color), self, "Pilih Warna")
        if c.isValid():
            self.active_color = c.name()
            self.btn_quick_color.setStyleSheet(f"background-color: {self.active_color}; color: white;")

    def _pick_fill_color(self) -> None:
        c = QColorDialog.getColor(QColor(self.active_fill_color or "#FFFFFF"), self, "Pilih Warna Isi (Cancel = Transparan)")
        self.active_fill_color = c.name() if c.isValid() else None

    # ------------------------------------------------------------------
    # Document Lifecycle & Refresh
    # ------------------------------------------------------------------
    def _new_doc(self) -> None:
        self.backend.new_document()
        self.current_page = 0
        self._refresh_all()

    def _open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Buka File PDF", "", "PDF Files (*.pdf)")
        if path:
            self._open_path(path)

    def _open_path(self, path: str) -> None:
        try:
            self.backend.open_document(path)
            self.current_page = 0
            self.setWindowTitle(f"PDF Editor Pro - {os.path.basename(path)}")
            self._refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Gagal Membuka PDF", str(e))

    def _save_doc(self) -> None:
        if not self.backend.file_path:
            self._save_as_doc()
            return
        try:
            saved = self.backend.save_document()
            self.statusBar().showMessage(f"Tersimpan: {saved}", 4000)
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menyimpan", str(e))

    def _save_as_doc(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Simpan PDF Sebagai", "", "PDF Files (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            saved = self.backend.save_document(path)
            self.setWindowTitle(f"PDF Editor Pro - {os.path.basename(saved)}")
            self.statusBar().showMessage(f"Tersimpan: {saved}", 4000)
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menyimpan", str(e))

    def _undo(self) -> None:
        if self.backend.undo():
            self.current_page = min(self.current_page, max(0, self.backend.page_count - 1))
            self._refresh_all()

    def _redo(self) -> None:
        if self.backend.redo():
            self.current_page = min(self.current_page, max(0, self.backend.page_count - 1))
            self._refresh_all()

    def _refresh_all(self) -> None:
        self._refresh_thumbnails()
        self._render_current_page()

    def _refresh_thumbnails(self) -> None:
        self.thumb_list.blockSignals(True)
        self.thumb_list.clear()
        for i in range(self.backend.page_count):
            png = self.backend.render_page_png(i, zoom=0.25)
            pix = QPixmap()
            pix.loadFromData(png, "PNG")
            item = QListWidgetItem(QIcon(pix), f"Hal {i + 1}")
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.thumb_list.addItem(item)
        if 0 <= self.current_page < self.thumb_list.count():
            self.thumb_list.setCurrentRow(self.current_page)
        self.thumb_list.blockSignals(False)

    def _render_current_page(self) -> None:
        if self.backend.page_count == 0:
            return
        self.current_page = max(0, min(self.current_page, self.backend.page_count - 1))
        png = self.backend.render_page_png(self.current_page, zoom=self.zoom)

        objects_meta: List[dict[str, Any]] = []
        for sp in self.backend.get_text_spans(self.current_page):
            objects_meta.append(
                {
                    "kind": "text",
                    "rect": sp.rect,
                    "text": sp.text,
                    "font": sp.font,
                    "size": sp.size,
                    "color": sp.color_hex,
                }
            )
        for im in self.backend.get_image_objects(self.current_page):
            objects_meta.append({"kind": "image", "xref": im.xref, "rect": im.rect})
        for xref, atype, arect, content in self.backend.list_annotations(self.current_page):
            objects_meta.append(
                {"kind": "annot", "xref": xref, "annot_type": atype, "rect": arect, "content": content}
            )
        for w in self.backend.list_widgets(self.current_page):
            objects_meta.append(
                {
                    "kind": "widget",
                    "xref": w["xref"],
                    "name": w["name"],
                    "type": w["type"],
                    "type_str": w["type_str"],
                    "value": w["value"],
                    "choices": w["choices"],
                    "rect": w["rect"],
                }
            )

        self.canvas.load_page(png, self.zoom, objects_meta)
        self.lbl_page_nav.setText(f" Hal {self.current_page + 1} / {self.backend.page_count} ")
        self.lbl_zoom.setText(f" {int(self.zoom * 100)}% ")
        self._refresh_form_inspector()
        self._on_object_selected({})

    def _refresh_form_inspector(self) -> None:
        while self.form_layout.count():
            child = self.form_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        widgets = self.backend.list_widgets(self.current_page)
        if not widgets:
            self.form_layout.addRow(QLabel("Tidak ada field formulir di halaman ini."))
            return

        for w in widgets:
            xref = w["xref"]
            name = w["name"] or f"Field_{xref}"
            wtype = w["type"]
            val = w["value"]

            if wtype == fitz.PDF_WIDGET_TYPE_TEXT:
                edt = QLineEdit(str(val or ""))
                edt.editingFinished.connect(
                    lambda x=xref, e=edt: self._update_form_value(x, e.text())
                )
                self.form_layout.addRow(name, edt)
            elif wtype == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                chk = QCheckBox()
                chk.setChecked(bool(val) and str(val).lower() not in ("false", "off", "0", ""))
                chk.toggled.connect(lambda state, x=xref: self._update_form_value(x, state))
                self.form_layout.addRow(name, chk)
            elif wtype in (fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX):
                cmb = QComboBox()
                cmb.addItems([str(c) for c in w["choices"]])
                if val is not None:
                    cmb.setCurrentText(str(val))
                cmb.currentTextChanged.connect(lambda txt, x=xref: self._update_form_value(x, txt))
                self.form_layout.addRow(name, cmb)
            else:
                self.form_layout.addRow(name, QLabel(f"[{w['type_str']}]"))

    def _update_form_value(self, xref: int, val: Any) -> None:
        if self.backend.update_widget_value(self.current_page, xref, val):
            self._render_current_page()
            self._refresh_thumbnails()

    # ------------------------------------------------------------------
    # Navigation & Zoom
    # ------------------------------------------------------------------
    def _go_page(self, idx: int) -> None:
        if 0 <= idx < self.backend.page_count:
            self.current_page = idx
            self.thumb_list.blockSignals(True)
            self.thumb_list.setCurrentRow(idx)
            self.thumb_list.blockSignals(False)
            self._render_current_page()

    def _on_thumb_selected(self, row: int) -> None:
        if 0 <= row < self.backend.page_count and row != self.current_page:
            self.current_page = row
            self._render_current_page()

    def _on_pages_reordered(self, new_order: List[int]) -> None:
        try:
            self.backend.reorder_pages(new_order)
            self.current_page = 0
            self._refresh_all()
            self.statusBar().showMessage("Urutan halaman diperbarui.", 3000)
        except Exception as e:
            QMessageBox.warning(self, "Gagal Mengurutkan", str(e))
            self._refresh_all()

    def _change_zoom(self, delta: float) -> None:
        self._set_zoom(self.zoom + delta)

    def _set_zoom(self, z: float) -> None:
        self.zoom = max(0.4, min(3.5, z))
        self._render_current_page()

    # ------------------------------------------------------------------
    # Page Management Actions
    # ------------------------------------------------------------------
    def _add_blank_page(self) -> None:
        preset, ok = QInputDialog.getItem(
            self, "Tambah Halaman Kosong", "Ukuran halaman:", ["A4", "Letter", "Same"], 0, False
        )
        if ok:
            new_idx = self.backend.add_blank_page(self.current_page + 1, preset)
            self.current_page = new_idx
            self._refresh_all()

    def _delete_current_page(self) -> None:
        try:
            self.backend.delete_page(self.current_page)
            self.current_page = max(0, min(self.current_page, self.backend.page_count - 1))
            self._refresh_all()
        except Exception as e:
            QMessageBox.warning(self, "Hapus Halaman", str(e))

    def _rotate_current(self, angle: int) -> None:
        self.backend.rotate_page(self.current_page, angle)
        self._refresh_all()

    def _duplicate_current_page(self) -> None:
        new_idx = self.backend.duplicate_page(self.current_page)
        self.current_page = new_idx
        self._refresh_all()

    def _extract_pages_dialog(self) -> None:
        pages_str, ok = QInputDialog.getText(
            self,
            "Ekstrak Halaman",
            f"Masukkan nomor halaman (1-{self.backend.page_count}, contoh: 1,3,5-7):",
            text=str(self.current_page + 1),
        )
        if not ok or not pages_str.strip():
            return
        out_path, _ = QFileDialog.getSaveFileName(self, "Simpan Hasil Ekstrak", "extracted.pdf", "PDF Files (*.pdf)")
        if not out_path:
            return
        try:
            count = self.backend.extract_pages(pages_str, out_path)
            QMessageBox.information(self, "Berhasil", f"{count} halaman berhasil diekstrak ke:\n{out_path}")
        except Exception as e:
            QMessageBox.warning(self, "Gagal Ekstrak", str(e))

    def _merge_pdfs_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Pilih File PDF untuk Digabungkan", "", "PDF Files (*.pdf)")
        if not files:
            return
        try:
            added = self.backend.merge_pdfs(files, insert_into_current=True)
            self._refresh_all()
            QMessageBox.information(self, "Berhasil", f"{added} halaman dari {len(files)} PDF ditambahkan ke dokumen.")
        except Exception as e:
            QMessageBox.warning(self, "Gagal Menggabungkan", str(e))

    def _split_pdf_dialog(self) -> None:
        out_dir = QFileDialog.getExistingDirectory(self, "Pilih Folder Output Pemisahan PDF")
        if not out_dir:
            return
        ranges, ok = QInputDialog.getText(
            self,
            "Pisahkan PDF",
            "Kosongkan untuk pisah per halaman, atau isi rentang dipisah ';' (contoh: 1-2;3-5):",
        )
        if not ok:
            return
        try:
            created = self.backend.split_pdf(out_dir, prefix="split", ranges_str=ranges)
            QMessageBox.information(self, "Berhasil", f"{len(created)} file PDF dibuat di:\n{out_dir}")
        except Exception as e:
            QMessageBox.warning(self, "Gagal Memisahkan", str(e))

    # ------------------------------------------------------------------
    # Prepare Placement Tools
    # ------------------------------------------------------------------
    def _prepare_add_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Gambar", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if path:
            self._pending_image_path = path
            self._select_tool("add_image")

    def _prepare_stamp(self) -> None:
        dlg = StampDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._pending_stamp = dlg.values()
            self._select_tool("stamp")

    def _prepare_sig_mouse(self) -> None:
        dlg = SignaturePadDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._pending_sig_bytes = dlg.get_png_bytes()
            self._select_tool("sig_mouse")

    def _prepare_sig_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Gambar Tanda Tangan", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            with open(path, "rb") as f:
                self._pending_sig_bytes = f.read()
            self._select_tool("sig_image")

    # ------------------------------------------------------------------
    # Canvas Actions & Object Inspector
    # ------------------------------------------------------------------
    def _on_object_selected(self, meta: dict[str, Any]) -> None:
        if not meta:
            self.lbl_sel_info.setText("Pilih objek, anotasi, gambar, atau klik ganda teks untuk mengedit.")
            self.btn_edit_sel.setEnabled(False)
            self.btn_del_sel.setEnabled(False)
            return

        kind = meta.get("kind", "")
        r: fitz.Rect = fitz.Rect(meta["rect"])
        if kind == "text":
            self.lbl_sel_info.setText(
                f"Teks: \"{meta.get('text', '')[:40]}\"\n"
                f"Font: {meta.get('font')} ({meta.get('size', 12):.1f} pt)\n"
                f"Posisi: ({r.x0:.1f}, {r.y0:.1f})"
            )
            self.btn_edit_sel.setEnabled(True)
            self.btn_del_sel.setEnabled(True)
        elif kind == "image":
            self.lbl_sel_info.setText(
                f"Gambar (xref {meta.get('xref')})\n"
                f"Rect: ({r.x0:.1f}, {r.y0:.1f}, {r.width:.1f}×{r.height:.1f})"
            )
            self.btn_edit_sel.setEnabled(False)
            self.btn_del_sel.setEnabled(True)
        elif kind == "annot":
            self.lbl_sel_info.setText(
                f"Anotasi: {meta.get('annot_type')}\n"
                f"Catatan: {meta.get('content') or '-'}\n"
                f"Rect: ({r.x0:.1f}, {r.y0:.1f}, {r.width:.1f}×{r.height:.1f})"
            )
            self.btn_edit_sel.setEnabled(meta.get("annot_type") == "Text")
            self.btn_del_sel.setEnabled(True)
        elif kind == "widget":
            self.lbl_sel_info.setText(
                f"Form Field: {meta.get('name')} ({meta.get('type_str')})\n"
                f"Nilai: {meta.get('value')}\n"
                f"Rect: ({r.x0:.1f}, {r.y0:.1f}, {r.width:.1f}×{r.height:.1f})"
            )
            self.btn_edit_sel.setEnabled(True)
            self.btn_del_sel.setEnabled(True)

    def _edit_selected_object(self) -> None:
        meta = self.canvas.selected_meta
        if not meta:
            return
        self._open_editor_for_object(meta)

    def _delete_selected_object(self) -> None:
        meta = self.canvas.selected_meta
        if not meta:
            return
        self._delete_object(meta)

    def _open_editor_for_object(self, meta: dict[str, Any]) -> None:
        kind = meta.get("kind")
        if kind == "text":
            r = fitz.Rect(meta["rect"])
            dlg = TextEditorDialog(
                self,
                title="Edit Teks PDF",
                initial_text=meta.get("text", ""),
                initial_font=meta.get("font", "Arial"),
                initial_size=float(meta.get("size", 12.0)),
                initial_color=meta.get("color", "#000000"),
                initial_x=r.x0,
                initial_y=r.y1 - 2,
            )
            if dlg.exec() == QDialog.DialogCode.Accepted:
                v = dlg.values()
                self.backend.edit_existing_text(
                    self.current_page,
                    r,
                    v["text"],
                    v["x"],
                    v["y"],
                    v["font"],
                    v["size"],
                    v["color"],
                )
                self._refresh_all()
        elif kind == "annot" and meta.get("annot_type") == "Text":
            txt, ok = QInputDialog.getMultiLineText(
                self, "Edit Catatan", "Isi komentar:", meta.get("content", "")
            )
            if ok:
                for annot in self.backend._require_doc()[self.current_page].annots() or []:
                    if annot.xref == meta["xref"]:
                        self.backend.snapshot()
                        annot.set_info(content=txt)
                        annot.update()
                        break
                self._refresh_all()
        elif kind == "widget":
            wtype = meta.get("type")
            xref = meta["xref"]
            if wtype == fitz.PDF_WIDGET_TYPE_TEXT:
                val, ok = QInputDialog.getText(
                    self, "Isi Field", f"Nilai untuk '{meta.get('name')}':", text=str(meta.get("value") or "")
                )
                if ok:
                    self._update_form_value(xref, val)
            elif wtype == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                cur = bool(meta.get("value")) and str(meta.get("value")).lower() not in ("false", "off", "0", "")
                self._update_form_value(xref, not cur)
            elif wtype in (fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX):
                choices = [str(c) for c in meta.get("choices", [])]
                if choices:
                    val, ok = QInputDialog.getItem(
                        self, "Pilih Nilai", f"Opsi untuk '{meta.get('name')}':", choices, 0, False
                    )
                    if ok:
                        self._update_form_value(xref, val)

    def _delete_object(self, meta: dict[str, Any]) -> None:
        kind = meta.get("kind")
        if kind == "text":
            self.backend.delete_text_area(self.current_page, fitz.Rect(meta["rect"]))
        elif kind == "image":
            self.backend.move_or_resize_pdf_image(self.current_page, meta["xref"], fitz.Rect(meta["rect"]), None)
        elif kind == "annot":
            self.backend.delete_annot(self.current_page, meta["xref"])
        elif kind == "widget":
            self.backend.delete_widget(self.current_page, meta["xref"])
        self._refresh_all()

    def _handle_canvas_action(self, action: str, payload: dict[str, Any]) -> None:
        try:
            if action == "double_click_object":
                self._open_editor_for_object(payload["meta"])
                return

            if action == "delete_object":
                self._delete_object(payload["meta"])
                return

            if action == "transform_object":
                meta = payload["meta"]
                new_rect: fitz.Rect = payload["new_rect"]
                kind = meta.get("kind")
                if kind == "annot":
                    self.backend.move_resize_annot(self.current_page, meta["xref"], new_rect)
                elif kind == "widget":
                    self.backend.move_resize_widget(self.current_page, meta["xref"], new_rect)
                elif kind == "image":
                    self.backend.move_or_resize_pdf_image(
                        self.current_page, meta["xref"], fitz.Rect(meta["rect"]), new_rect
                    )
                elif kind == "text":
                    old_rect = fitz.Rect(meta["rect"])
                    self.backend.edit_existing_text(
                        self.current_page,
                        old_rect,
                        meta.get("text", ""),
                        new_rect.x0,
                        new_rect.y1 - 2,
                        meta.get("font", "Arial"),
                        float(meta.get("size", 12.0)),
                        meta.get("color", "#000000"),
                    )
                self._refresh_all()
                return

            if action == "add_text":
                pt: fitz.Point = payload["point"]
                dlg = TextEditorDialog(
                    self,
                    title="Tambah Teks Baru",
                    initial_font=self.active_font,
                    initial_size=self.active_font_size,
                    initial_color=self.active_color,
                    initial_x=pt.x,
                    initial_y=pt.y,
                )
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    self.backend.add_text(
                        self.current_page, v["text"], v["x"], v["y"], v["font"], v["size"], v["color"]
                    )
                    self._refresh_all()

            elif action == "delete_text":
                self.backend.delete_text_area(self.current_page, payload["rect"])
                self._refresh_all()

            elif action == "add_image":
                if not self._pending_image_path:
                    self._prepare_add_image()
                    return
                self.backend.add_image(self.current_page, self._pending_image_path, payload["rect"])
                self._refresh_all()
                self._select_tool("select")

            elif action in ("highlight", "underline", "strikethrough"):
                col = "#FFFF00" if action == "highlight" and self.active_color == "#DC2626" else self.active_color
                self.backend.add_markup_annot(self.current_page, action, payload["rect"], col)
                self._refresh_all()

            elif action == "sticky_note":
                txt, ok = QInputDialog.getMultiLineText(self, "Sticky Note", "Masukkan komentar:")
                if ok and txt.strip():
                    self.backend.add_sticky_note(self.current_page, payload["point"], txt)
                    self._refresh_all()

            elif action == "draw":
                self.backend.add_ink_drawing(
                    self.current_page, payload["strokes"], self.active_color, self.active_stroke_width
                )
                self._refresh_all()

            elif action == "arrow":
                self.backend.add_arrow(
                    self.current_page, payload["p1"], payload["p2"], self.active_color, self.active_stroke_width
                )
                self._refresh_all()

            elif action in ("rect", "circle"):
                self.backend.add_shape_rect_or_circle(
                    self.current_page,
                    action,
                    payload["rect"],
                    self.active_color,
                    self.active_fill_color,
                    self.active_stroke_width,
                )
                self._refresh_all()

            elif action == "stamp":
                txt, col, sz = self._pending_stamp
                self.backend.add_stamp(self.current_page, txt, payload["point"], col, sz)
                self._refresh_all()

            elif action in ("sig_mouse", "sig_image"):
                if not self._pending_sig_bytes:
                    return
                self.backend.add_signature_image(self.current_page, self._pending_sig_bytes, payload["rect"])
                self._refresh_all()
                self._select_tool("select")

            elif action == "sig_digital":
                dlg = DigitalSignatureDialog(self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    signer, reason, sig_bytes = dlg.values()
                    self.backend.add_digital_signature_block(
                        self.current_page, payload["rect"], signer, reason, sig_bytes
                    )
                    self._refresh_all()
                    self._select_tool("select")

            elif action == "date":
                pt = payload["point"]
                fmt, ok = QInputDialog.getItem(
                    self,
                    "Format Tanggal",
                    "Pilih format tanggal:",
                    ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %B %Y"],
                    0,
                    False,
                )
                if ok:
                    self.backend.add_date_text(
                        self.current_page,
                        pt.x,
                        pt.y,
                        fmt,
                        self.active_font,
                        self.active_font_size,
                        self.active_color,
                    )
                    self._refresh_all()

            elif action == "form_text":
                dlg = FormFieldCreateDialog("text", self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    self.backend.add_form_text_field(self.current_page, payload["rect"], v["name"], v["default"])
                    self._refresh_all()

            elif action == "form_checkbox":
                dlg = FormFieldCreateDialog("checkbox", self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    self.backend.add_form_checkbox(self.current_page, payload["rect"], v["name"], v["checked"])
                    self._refresh_all()

            elif action == "form_dropdown":
                dlg = FormFieldCreateDialog("dropdown", self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    self.backend.add_form_dropdown(self.current_page, payload["rect"], v["name"], v["options"])
                    self._refresh_all()

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
