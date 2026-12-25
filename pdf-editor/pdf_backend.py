# -*- coding: utf-8 -*-
"""
PDF Backend Engine - PyMuPDF (fitz) wrapper for editing, page ops, annotations, and forms.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image

WINDOWS_FONTS = {
    "Arial": r"C:\Windows\Fonts\arial.ttf",
    "Arial Bold": r"C:\Windows\Fonts\arialbd.ttf",
    "Times New Roman": r"C:\Windows\Fonts\times.ttf",
    "Courier New": r"C:\Windows\Fonts\cour.ttf",
    "Calibri": r"C:\Windows\Fonts\calibri.ttf",
    "Segoe UI": r"C:\Windows\Fonts\segoeui.ttf",
}

BASE14_FONTS = {
    "Helvetica": "helv",
    "Times-Roman": "tiro",
    "Courier": "cour",
}


def resolve_font(font_name: str) -> Tuple[str, Optional[str]]:
    """Return (fontname, fontfile) safe for PyMuPDF insert_text."""
    if font_name in WINDOWS_FONTS and os.path.exists(WINDOWS_FONTS[font_name]):
        alias = font_name.replace(" ", "_")
        return alias, WINDOWS_FONTS[font_name]
    if font_name in BASE14_FONTS:
        return BASE14_FONTS[font_name], None
    if font_name in ("helv", "tiro", "cour", "symb", "zadb"):
        return font_name, None
    return "helv", None


def hex_to_rgb01(color_str: str) -> Tuple[float, float, float]:
    """Convert hex color '#RRGGBB' or named color to (r, g, b) in 0..1."""
    if not color_str:
        return (0.0, 0.0, 0.0)
    s = color_str.strip()
    if s.startswith("#") and len(s) == 7:
        r = int(s[1:3], 16) / 255.0
        g = int(s[3:5], 16) / 255.0
        b = int(s[5:7], 16) / 255.0
        return (r, g, b)
    try:
        c = fitz.utils.getColor(s)
        return (float(c[0]), float(c[1]), float(c[2]))
    except Exception:
        return (0.0, 0.0, 0.0)


def int_color_to_hex(color_int: int) -> str:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return f"#{r:02x}{g:02x}{b:02x}"


def parse_page_ranges(pages_str: str, total_pages: int) -> List[int]:
    """Parse 1-based page string like '1,3,5-7' into 0-based page indices."""
    indices: List[int] = []
    for part in pages_str.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = max(1, int(a.strip()))
            end = min(total_pages, int(b.strip()))
            for p in range(start, end + 1):
                if p - 1 not in indices:
                    indices.append(p - 1)
        else:
            p = int(part)
            if 1 <= p <= total_pages and (p - 1) not in indices:
                indices.append(p - 1)
    return indices


@dataclass
class TextSpanItem:
    text: str
    rect: fitz.Rect
    font: str
    size: float
    color_hex: str


@dataclass
class ImageObjectItem:
    xref: int
    rect: fitz.Rect


class PDFBackend:
    """Core PDF document manager."""

    def __init__(self) -> None:
        self.doc: Optional[fitz.Document] = None
        self.file_path: Optional[str] = None
        self._history: List[bytes] = []
        self._redo_stack: List[bytes] = []

    def new_document(self, width: float = 595, height: float = 842) -> None:
        if self.doc is not None:
            self.doc.close()
        self.doc = fitz.open()
        self.doc.new_page(width=width, height=height)
        self.file_path = None
        self._history.clear()
        self._redo_stack.clear()

    def open_document(self, path: str) -> None:
        if not os.path.exists(path):
            raise FileNotFoundError(f"File tidak ditemukan: {path}")
        new_doc = fitz.open(path)
        if self.doc is not None:
            self.doc.close()
        self.doc = new_doc
        self.file_path = path
        self._history.clear()
        self._redo_stack.clear()

    def save_document(self, path: Optional[str] = None) -> str:
        self._require_doc()
        target = path or self.file_path
        if not target:
            raise ValueError("Path penyimpanan belum ditentukan.")
        if self.file_path and os.path.abspath(target) == os.path.abspath(self.file_path):
            # Safe overwrite when file is open by PyMuPDF
            data = self.doc.tobytes(garbage=3, deflate=True)
            self.doc.close()
            with open(target, "wb") as f:
                f.write(data)
            self.doc = fitz.open(target)
        else:
            self.doc.save(target, garbage=3, deflate=True)
            self.file_path = target
        return target

    def snapshot(self) -> None:
        """Push current document bytes onto undo stack."""
        if self.doc is None:
            return
        self._history.append(self.doc.tobytes())
        if len(self._history) > 30:
            self._history.pop(0)
        self._redo_stack.clear()

    def can_undo(self) -> bool:
        return len(self._history) > 0

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self) -> bool:
        if not self._history or self.doc is None:
            return False
        self._redo_stack.append(self.doc.tobytes())
        data = self._history.pop()
        self.doc.close()
        self.doc = fitz.open(stream=data, filetype="pdf")
        return True

    def redo(self) -> bool:
        if not self._redo_stack or self.doc is None:
            return False
        self._history.append(self.doc.tobytes())
        data = self._redo_stack.pop()
        self.doc.close()
        self.doc = fitz.open(stream=data, filetype="pdf")
        return True

    def _require_doc(self) -> fitz.Document:
        if self.doc is None:
            raise RuntimeError("Belum ada dokumen PDF yang dibuka.")
        return self.doc

    @property
    def page_count(self) -> int:
        return len(self.doc) if self.doc else 0

    def get_page_size(self, page_index: int) -> Tuple[float, float]:
        doc = self._require_doc()
        rect = doc[page_index].rect
        return rect.width, rect.height

    def render_page_png(self, page_index: int, zoom: float = 1.5) -> bytes:
        doc = self._require_doc()
        page = doc[page_index]
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        return pix.tobytes("png")

    # ------------------------------------------------------------------
    # Content Editing (Text, Image, Objects)
    # ------------------------------------------------------------------
    def get_text_spans(self, page_index: int) -> List[TextSpanItem]:
        doc = self._require_doc()
        page = doc[page_index]
        data = page.get_text("dict")
        items: List[TextSpanItem] = []
        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    txt = span.get("text", "")
                    if not txt.strip():
                        continue
                    items.append(
                        TextSpanItem(
                            text=txt,
                            rect=fitz.Rect(span["bbox"]),
                            font=span.get("font", "Helvetica"),
                            size=float(span.get("size", 12)),
                            color_hex=int_color_to_hex(int(span.get("color", 0))),
                        )
                    )
        return items

    def get_image_objects(self, page_index: int) -> List[ImageObjectItem]:
        doc = self._require_doc()
        page = doc[page_index]
        items: List[ImageObjectItem] = []
        for info in page.get_images(full=True):
            xref = info[0]
            rects = page.get_image_rects(xref)
            for r in rects:
                items.append(ImageObjectItem(xref=xref, rect=fitz.Rect(r)))
        return items

    def add_text(
        self,
        page_index: int,
        text: str,
        x: float,
        y: float,
        font_name: str = "Arial",
        font_size: float = 12.0,
        color_hex: str = "#000000",
    ) -> None:
        if not text:
            return
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        fname, ffile = resolve_font(font_name)
        rgb = hex_to_rgb01(color_hex)
        # insert_text takes baseline y; offset slightly if needed
        page.insert_text(
            fitz.Point(x, y),
            text,
            fontsize=font_size,
            fontname=fname,
            fontfile=ffile,
            color=rgb,
        )

    def edit_existing_text(
        self,
        page_index: int,
        old_rect: fitz.Rect,
        new_text: str,
        new_x: float,
        new_y: float,
        font_name: str = "Arial",
        font_size: float = 12.0,
        color_hex: str = "#000000",
    ) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        # Slightly pad redaction box to ensure clean removal without touching neighbors too aggressively
        redact_rect = fitz.Rect(old_rect.x0 - 0.5, old_rect.y0 - 0.5, old_rect.x1 + 0.5, old_rect.y1 + 0.5)
        page.add_redact_annot(redact_rect, fill=(1, 1, 1))
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
        if new_text:
            fname, ffile = resolve_font(font_name)
            rgb = hex_to_rgb01(color_hex)
            page.insert_text(
                fitz.Point(new_x, new_y),
                new_text,
                fontsize=font_size,
                fontname=fname,
                fontfile=ffile,
                color=rgb,
            )

    def delete_text_area(self, page_index: int, rect: fitz.Rect) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

    def add_image(self, page_index: int, image_path: str, rect: fitz.Rect) -> None:
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Gambar tidak ditemukan: {image_path}")
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        # Normalize via Pillow so PNG alpha / WebP / BMP all work smoothly
        with Image.open(image_path) as img:
            import io

            buf = io.BytesIO()
            fmt = "PNG" if img.mode in ("RGBA", "LA", "P") else "PNG"
            img.save(buf, format=fmt)
            page.insert_image(rect, stream=buf.getvalue(), keep_proportion=True)

    def move_or_resize_pdf_image(
        self, page_index: int, xref: int, old_rect: fitz.Rect, new_rect: Optional[fitz.Rect]
    ) -> None:
        """Move, resize, or delete (if new_rect is None) an embedded PDF image."""
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        img_bytes = None
        if new_rect is not None:
            extracted = doc.extract_image(xref)
            if extracted and "image" in extracted:
                img_bytes = extracted["image"]
        page.add_redact_annot(old_rect, fill=(1, 1, 1))
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE)
        if new_rect is not None and img_bytes is not None:
            page.insert_image(new_rect, stream=img_bytes, keep_proportion=False)

    # ------------------------------------------------------------------
    # Page Management
    # ------------------------------------------------------------------
    def add_blank_page(self, index: Optional[int] = None, preset: str = "A4") -> int:
        doc = self._require_doc()
        self.snapshot()
        sizes = {
            "A4": (595, 842),
            "Letter": (612, 792),
            "Same": self.get_page_size(max(0, min(index or 0, len(doc) - 1))) if len(doc) > 0 else (595, 842),
        }
        w, h = sizes.get(preset, (595, 842))
        pno = len(doc) if index is None else max(0, min(index, len(doc)))
        doc.new_page(pno=pno, width=w, height=h)
        return pno

    def delete_page(self, page_index: int) -> None:
        doc = self._require_doc()
        if len(doc) <= 1:
            raise ValueError("Tidak dapat menghapus halaman terakhir dokumen.")
        self.snapshot()
        doc.delete_page(page_index)

    def rotate_page(self, page_index: int, delta_angle: int) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        current = page.rotation or 0
        page.set_rotation((current + delta_angle) % 360)

    def duplicate_page(self, page_index: int) -> int:
        doc = self._require_doc()
        self.snapshot()
        doc.fullcopy_page(page_index, page_index + 1)
        return page_index + 1

    def reorder_pages(self, new_order: List[int]) -> None:
        doc = self._require_doc()
        if sorted(new_order) != list(range(len(doc))):
            raise ValueError("Urutan halaman tidak valid.")
        self.snapshot()
        doc.select(new_order)

    def extract_pages(self, pages_str: str, output_path: str) -> int:
        doc = self._require_doc()
        indices = parse_page_ranges(pages_str, len(doc))
        if not indices:
            raise ValueError("Tidak ada halaman valid yang dipilih.")
        out = fitz.open()
        for idx in indices:
            out.insert_pdf(doc, from_page=idx, to_page=idx)
        out.save(output_path, garbage=3, deflate=True)
        out.close()
        return len(indices)

    def split_pdf(self, output_dir: str, prefix: str = "page", ranges_str: Optional[str] = None) -> List[str]:
        doc = self._require_doc()
        os.makedirs(output_dir, exist_ok=True)
        created: List[str] = []
        if not ranges_str or not ranges_str.strip():
            for idx in range(len(doc)):
                out = fitz.open()
                out.insert_pdf(doc, from_page=idx, to_page=idx)
                fname = os.path.join(output_dir, f"{prefix}_{idx + 1}.pdf")
                out.save(fname, garbage=3, deflate=True)
                out.close()
                created.append(fname)
        else:
            groups = [g.strip() for g in ranges_str.split(";") if g.strip()]
            for i, grp in enumerate(groups, start=1):
                indices = parse_page_ranges(grp, len(doc))
                if not indices:
                    continue
                out = fitz.open()
                for idx in indices:
                    out.insert_pdf(doc, from_page=idx, to_page=idx)
                fname = os.path.join(output_dir, f"{prefix}_part{i}.pdf")
                out.save(fname, garbage=3, deflate=True)
                out.close()
                created.append(fname)
        return created

    def merge_pdfs(self, file_paths: List[str], insert_into_current: bool = True, output_path: Optional[str] = None) -> int:
        if not file_paths:
            raise ValueError("Tidak ada file PDF yang dipilih.")
        if insert_into_current and self.doc is not None:
            self.snapshot()
            added = 0
            for fp in file_paths:
                with fitz.open(fp) as src:
                    added += len(src)
                    self.doc.insert_pdf(src)
            return added
        out = fitz.open()
        total = 0
        for fp in file_paths:
            with fitz.open(fp) as src:
                total += len(src)
                out.insert_pdf(src)
        if not output_path:
            raise ValueError("Path output belum ditentukan.")
        out.save(output_path, garbage=3, deflate=True)
        out.close()
        return total

    # ------------------------------------------------------------------
    # Annotations & Markup
    # ------------------------------------------------------------------
    def add_markup_annot(self, page_index: int, kind: str, rect: fitz.Rect, color_hex: str = "#FFFF00") -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        rgb = hex_to_rgb01(color_hex)
        # Snap to words inside rect if any exist; otherwise use rect directly
        words = page.get_text("words")
        quads = [fitz.Rect(w[:4]).quad for w in words if fitz.Rect(w[:4]).intersects(rect)]
        target = quads if quads else rect
        if kind == "highlight":
            annot = page.add_highlight_annot(target)
            annot.set_colors(stroke=rgb)
        elif kind == "underline":
            annot = page.add_underline_annot(target)
            annot.set_colors(stroke=rgb)
        elif kind == "strikethrough":
            annot = page.add_strikeout_annot(target)
            annot.set_colors(stroke=rgb)
        else:
            raise ValueError(f"Tipe markup tidak dikenal: {kind}")
        annot.update()

    def add_sticky_note(self, page_index: int, point: fitz.Point, text: str) -> None:
        if not text.strip():
            return
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        annot = page.add_text_annot(point, text, icon="Note")
        annot.update()

    def add_ink_drawing(
        self, page_index: int, strokes: List[List[Tuple[float, float]]], color_hex: str = "#000000", width: float = 2.0
    ) -> None:
        if not strokes:
            return
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        annot = page.add_ink_annot(strokes)
        annot.set_colors(stroke=hex_to_rgb01(color_hex))
        annot.set_border(width=width)
        annot.update()

    def add_arrow(
        self, page_index: int, p1: fitz.Point, p2: fitz.Point, color_hex: str = "#FF0000", width: float = 2.5
    ) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        annot = page.add_line_annot(p1, p2)
        annot.set_line_ends(fitz.PDF_ANNOT_LE_NONE, fitz.PDF_ANNOT_LE_CLOSED_ARROW)
        rgb = hex_to_rgb01(color_hex)
        annot.set_colors(stroke=rgb, fill=rgb)
        annot.set_border(width=width)
        annot.update()

    def add_shape_rect_or_circle(
        self,
        page_index: int,
        kind: str,
        rect: fitz.Rect,
        stroke_hex: str = "#FF0000",
        fill_hex: Optional[str] = None,
        width: float = 2.0,
    ) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        if kind == "rect":
            annot = page.add_rect_annot(rect)
        elif kind == "circle":
            annot = page.add_circle_annot(rect)
        else:
            raise ValueError(f"Bentuk tidak dikenal: {kind}")
        stroke_rgb = hex_to_rgb01(stroke_hex)
        fill_rgb = hex_to_rgb01(fill_hex) if fill_hex else None
        annot.set_colors(stroke=stroke_rgb, fill=fill_rgb)
        annot.set_border(width=width)
        annot.update()

    def add_stamp(
        self, page_index: int, text: str, center: fitz.Point, color_hex: str = "#CC0000", font_size: float = 22.0
    ) -> None:
        """Create a crisp rotated vector stamp box (works for any custom text)."""
        if not text.strip():
            return
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        rgb = hex_to_rgb01(color_hex)
        w = max(90.0, len(text) * font_size * 0.65 + 24.0)
        h = font_size * 1.8
        rect = fitz.Rect(center.x - w / 2, center.y - h / 2, center.x + w / 2, center.y + h / 2)
        shape = page.new_shape()
        shape.draw_rect(rect)
        shape.finish(color=rgb, width=2.5)
        shape.insert_textbox(
            rect,
            text.upper(),
            fontsize=font_size,
            fontname="helv",
            color=rgb,
            align=fitz.TEXT_ALIGN_CENTER,
        )
        shape.commit()

    def list_annotations(self, page_index: int) -> List[Tuple[int, str, fitz.Rect, str]]:
        """Return [(xref, type_name, rect, contents), ...] for page."""
        doc = self._require_doc()
        page = doc[page_index]
        out: List[Tuple[int, str, fitz.Rect, str]] = []
        for annot in page.annots() or []:
            out.append((annot.xref, annot.type[1], fitz.Rect(annot.rect), annot.info.get("content", "")))
        return out

    def move_resize_annot(self, page_index: int, xref: int, new_rect: fitz.Rect) -> bool:
        doc = self._require_doc()
        page = doc[page_index]
        for annot in page.annots() or []:
            if annot.xref == xref:
                self.snapshot()
                annot.set_rect(new_rect)
                annot.update()
                return True
        return False

    def delete_annot(self, page_index: int, xref: int) -> bool:
        doc = self._require_doc()
        page = doc[page_index]
        for annot in page.annots() or []:
            if annot.xref == xref:
                self.snapshot()
                page.delete_annot(annot)
                return True
        return False

    # ------------------------------------------------------------------
    # Forms & Signatures
    # ------------------------------------------------------------------
    def list_widgets(self, page_index: int) -> List[dict[str, Any]]:
        doc = self._require_doc()
        page = doc[page_index]
        items: List[dict[str, Any]] = []
        for w in page.widgets() or []:
            items.append(
                {
                    "xref": w.xref,
                    "name": w.field_name or "",
                    "type": w.field_type,
                    "type_str": w.field_type_string,
                    "value": w.field_value,
                    "choices": list(w.choice_values or []),
                    "rect": fitz.Rect(w.rect),
                }
            )
        return items

    def update_widget_value(self, page_index: int, xref: int, value: Any) -> bool:
        doc = self._require_doc()
        page = doc[page_index]
        for w in page.widgets() or []:
            if w.xref == xref:
                self.snapshot()
                w.field_value = value
                w.update()
                return True
        return False

    def move_resize_widget(self, page_index: int, xref: int, new_rect: fitz.Rect) -> bool:
        doc = self._require_doc()
        page = doc[page_index]
        for w in page.widgets() or []:
            if w.xref == xref:
                self.snapshot()
                w.rect = new_rect
                w.update()
                return True
        return False

    def delete_widget(self, page_index: int, xref: int) -> bool:
        doc = self._require_doc()
        page = doc[page_index]
        for w in page.widgets() or []:
            if w.xref == xref:
                self.snapshot()
                page.delete_widget(w)
                return True
        return False

    def add_form_text_field(
        self, page_index: int, rect: fitz.Rect, field_name: str, default_value: str = "", font_size: float = 11.0
    ) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        w.field_name = field_name
        w.field_value = default_value
        w.rect = rect
        w.text_fontsize = font_size
        w.border_color = (0.3, 0.3, 0.3)
        w.border_width = 1
        w.fill_color = (0.97, 0.98, 1.0)
        page.add_widget(w)

    def add_form_checkbox(self, page_index: int, rect: fitz.Rect, field_name: str, checked: bool = False) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
        w.field_name = field_name
        w.field_value = checked
        w.rect = rect
        w.border_color = (0.2, 0.2, 0.2)
        w.border_width = 1
        w.fill_color = (1.0, 1.0, 1.0)
        page.add_widget(w)

    def add_form_dropdown(
        self, page_index: int, rect: fitz.Rect, field_name: str, options: List[str], default_value: str = ""
    ) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_COMBOBOX
        w.field_name = field_name
        w.choice_values = options or ["Pilihan 1", "Pilihan 2"]
        w.field_value = default_value or w.choice_values[0]
        w.rect = rect
        w.text_fontsize = 11.0
        w.border_color = (0.3, 0.3, 0.3)
        w.border_width = 1
        w.fill_color = (0.97, 0.98, 1.0)
        page.add_widget(w)

    def add_signature_image(self, page_index: int, image_bytes: bytes, rect: fitz.Rect) -> None:
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]
        page.insert_image(rect, stream=image_bytes, keep_proportion=True)

    def add_digital_signature_block(
        self,
        page_index: int,
        rect: fitz.Rect,
        signer_name: str,
        reason: str = "Dokumen Disetujui",
        sig_image_bytes: Optional[bytes] = None,
    ) -> None:
        """Add an interactive PDF signature widget + visible digital verification stamp with SHA-256."""
        doc = self._require_doc()
        self.snapshot()
        page = doc[page_index]

        # Compute deterministic SHA-256 digest of current document content
        digest = hashlib.sha256(doc.tobytes()).hexdigest()[:16].upper()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        shape = page.new_shape()
        shape.draw_rect(rect)
        shape.finish(color=(0.1, 0.35, 0.65), fill=(0.95, 0.97, 1.0), width=1.2)
        shape.commit()

        if sig_image_bytes:
            img_rect = fitz.Rect(rect.x0 + 4, rect.y0 + 4, rect.x0 + rect.width * 0.42, rect.y1 - 4)
            page.insert_image(img_rect, stream=sig_image_bytes, keep_proportion=True)
            txt_rect = fitz.Rect(rect.x0 + rect.width * 0.45, rect.y0 + 4, rect.x1 - 4, rect.y1 - 4)
        else:
            txt_rect = fitz.Rect(rect.x0 + 6, rect.y0 + 4, rect.x1 - 6, rect.y1 - 4)

        info_text = (
            f"Ditandatangani secara digital oleh:\n"
            f"{signer_name}\n"
            f"Alasan: {reason}\n"
            f"Tanggal: {timestamp}\n"
            f"ID: {digest}"
        )
        fname, ffile = resolve_font("Arial")
        page.insert_textbox(
            txt_rect,
            info_text,
            fontsize=8.0,
            fontname=fname,
            fontfile=ffile,
            color=(0.1, 0.2, 0.35),
        )

        # Also embed PDF signature widget metadata
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_SIGNATURE
        w.field_name = f"Sig_{digest}"
        w.rect = rect
        page.add_widget(w)

    def add_date_text(
        self,
        page_index: int,
        x: float,
        y: float,
        date_format: str = "%d/%m/%Y",
        font_name: str = "Arial",
        font_size: float = 12.0,
        color_hex: str = "#000000",
    ) -> str:
        text = datetime.now().strftime(date_format)
        self.add_text(page_index, text, x, y, font_name, font_size, color_hex)
        return text
