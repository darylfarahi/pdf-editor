# -*- coding: utf-8 -*-
"""
PDF Editor - Modul utama untuk mengedit PDF
"""

import fitz  # PyMuPDF
from PIL import Image
import os


class PDFEditor:
    """Kelas untuk mengedit PDF"""

    def __init__(self, pdf_path):
        """Inisialisasi PDF Editor"""
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)

    def add_text(self, text, font='Arial', size=12, color='black', x=50, y=100):
        """
        Menambahkan teks ke PDF

        Args:
            text: Teks yang ingin ditambahkan
            font: Nama font
            size: Ukuran font
            color: Warna (contoh: 'red', '#FF0000', 'rgb(0,0,0)')
            x: Posisi X
            y: Posisi Y
        """
        if not text:
            return

        # Konversi warna
        if color.startswith('rgb'):
            color = color.replace('rgb', '').strip('()').split(',')
            color = tuple(int(c.strip()) for c in color)
        elif color.startswith('#'):
            color = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        else:
            color = fitz.utils.getColor(color)

        for page in self.doc:
            # Tambahkan teks
            page.insert_text(
                (x, y),
                text,
                fontsize=size,
                fontname=font,
                color=color
            )

    def add_image(self, image_path, x=50, y=100, width=None, height=None):
        """
        Menambahkan gambar ke PDF

        Args:
            image_path: Path ke gambar
            x: Posisi X
            y: Posisi Y
            width: Lebar gambar
            height: Tinggi gambar
        """
        if not os.path.exists(image_path):
            print(f"Gambar tidak ditemukan: {image_path}")
            return

        # Buka gambar
        img = Image.open(image_path)

        # Konversi ke RGB jika perlu
        if img.mode != 'RGB':
            img = img.convert('RGB')

        # Tambahkan gambar ke PDF
        for page in self.doc:
            # Buat bitmap dari gambar
            pix = fitz.Pixmap(img)

            # Atur dimensi
            if width is None or height is None:
                width = pix.width
                height = pix.height

            # Tambahkan gambar ke halaman
            rect = fitz.Rect(x, y, x + width, y + height)
            page.insert_image(rect, pixmap=pix)

            pix = None  # Hapus pixmap

    def delete_page(self, page_num):
        """
        Menghapus halaman dari PDF

        Args:
            page_num: Nomor halaman (0-indexed)
        """
        if 0 <= page_num < len(self.doc):
            self.doc.delete_page(page_num)
            print(f"Halaman {page_num + 1} berhasil dihapus")

    def rotate_page(self, page_num, angle=90):
        """
        Memutar halaman PDF

        Args:
            page_num: Nomor halaman (0-indexed)
            angle: Sudut rotasi (90, 180, 270)
        """
        if 0 <= page_num < len(self.doc):
            self.doc[page_num].set_rotation(angle)
            print(f"Halaman {page_num + 1} berhasil diputar {angle} derajat")

    def add_highlight(self, coords):
        """
        Menambahkan highlight ke teks

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan highlight
            highlight = page.new_shape()
            highlight.insert_rect(fitz.Rect(x1, y1, x2, y2))
            highlight.finish(color=fitz.utils.getColor("yellow"), width=0)
            highlight.commit()

    def add_underline(self, coords):
        """
        Menambahkan underline ke teks

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan underline
            underline = page.new_shape()
            underline.draw_line((x1, y2), (x2, y2))
            underline.finish(color=fitz.utils.getColor("blue"), width=2)
            underline.commit()

    def add_strikethrough(self, coords):
        """
        Menambahkan strikethrough ke teks

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan strikethrough
            strike = page.new_shape()
            strike.draw_line((x1, (y1 + y2) / 2), (x2, (y1 + y2) / 2))
            strike.finish(color=fitz.utils.getColor("red"), width=2)
            strike.commit()

    def add_note(self, text, x=50, y=100):
        """
        Menambahkan sticky note

        Args:
            text: Teks catatan
            x: Posisi X
            y: Posisi Y
        """
        if not text:
            return

        for page in self.doc:
            # Tambahkan sticky note
            page.add_annotation(
                fitz.Annotation.ANNOT_TEXT,
                rect=fitz.Rect(x, y, x + 200, y + 50),
                contents=text
            )

    def add_draw(self, coords):
        """
        Menambahkan gambar bebas

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan garis gambar
            draw = page.new_shape()
            draw.draw_line((x1, y1), (x2, y2))
            draw.finish(color=fitz.utils.getColor("black"), width=2)
            draw.commit()

    def add_arrow(self, coords):
        """
        Menambahkan panah

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan panah
            arrow = page.new_shape()
            arrow.draw_line((x1, y1), (x2, y2))
            arrow.finish(color=fitz.utils.getColor("black"), width=2)
            arrow.commit()

    def add_shape(self, coords):
        """
        Menambahkan bentuk (kotak atau lingkaran)

        Args:
            coords: Koordinat (x1,y1,x2,y2)
        """
        if not coords:
            return

        coords = [float(c) for c in coords.split(',')]
        if len(coords) < 4:
            return

        x1, y1, x2, y2 = coords[:4]

        for page in self.doc:
            # Tambahkan kotak
            shape = page.new_shape()
            shape.draw_rect(fitz.Rect(x1, y1, x2, y2))
            shape.finish(color=fitz.utils.getColor("black"), width=2)
            shape.commit()

    def add_stamp(self, text, x=100, y=100, font_size=30):
        """
        Menambahkan stempel

        Args:
            text: Teks stempel
            x: Posisi X
            y: Posisi Y
            font_size: Ukuran font
        """
        if not text:
            return

        for page in self.doc:
            # Tambahkan stempel
            page.insert_text(
                (x, y),
                text,
                fontsize=font_size,
                color=fitz.utils.getColor("red"),
                rotate=45
            )

    def add_form_field(self, field_type, field_name, value=''):
        """
        Menambahkan field formulir

        Args:
            field_type: Tipe field (text, checkbox, dropdown)
            field_name: Nama field
            value: Nilai default
        """
        # PyMuPDF tidak mendukung pembuatan field formulir interaktif
        # Ini adalah batasan library saat ini
        print(f"Warning: PyMuPDF tidak mendukung pembuatan field formulir interaktif")
        print(f"Menambahkan teks untuk field: {field_name} = {value}")
        self.add_text(f"{field_name}: {value}", x=50, y=100)

    def add_signature(self, image_path, x=100, y=100, width=200):
        """
        Menambahkan tanda tangan

        Args:
            image_path: Path ke gambar tanda tangan
            x: Posisi X
            y: Posisi Y
            width: Lebar tanda tangan
        """
        if not os.path.exists(image_path):
            print(f"Gambar tidak ditemukan: {image_path}")
            return

        # Buka gambar tanda tangan
        img = Image.open(image_path)

        # Konversi ke RGB jika perlu
        if img.mode != 'RGB':
            img = img.convert('RGB')

        # Hitung tinggi berdasarkan lebar
        ratio = img.height / img.width
        height = width * ratio

        # Tambahkan ke PDF
        for page in self.doc:
            pix = fitz.Pixmap(img)
            rect = fitz.Rect(x, y, x + width, y + height)
            page.insert_image(rect, pixmap=pix)
            pix = None

    def duplicate_page(self, source_page, target_page):
        """
        Menggandakan halaman

        Args:
            source_page: Halaman sumber
            target_page: Halaman tujuan
        """
        if 0 <= source_page < len(self.doc) and 0 <= target_page < len(self.doc):
            # Salin halaman
            target_page = self.doc.insert_page(target_page, template=self.doc[source_page])
            print(f"Halaman {source_page + 1} berhasil diduplikasi ke halaman {target_page + 1}")

    def reorder_pages(self, page_order):
        """
        Mengurutkan halaman

        Args:
            page_order: Daftar nomor halaman (0-indexed)
        """
        # Buat halaman baru dengan urutan yang diinginkan
        new_doc = fitz.open()

        for page_num in page_order:
            if 0 <= page_num < len(self.doc):
                new_page = new_doc.new_page()
                new_page.insert_pdf(self.doc, from_page=page_num, to_page=page_num)

        # Ganti konten dokumen lama
        self.doc = new_doc
        print("Halaman berhasil diurutkan")

    def extract_page(self, page_num, output_path):
        """
        Mengekstrak halaman ke file terpisah

        Args:
            page_num: Nomor halaman (0-indexed)
            output_path: Path output
        """
        if 0 <= page_num < len(self.doc):
            # Ekstrak halaman
            page = self.doc.extract_page(page_num)
            # Simpan ke file
            page.save(output_path)
            print(f"Halaman {page_num + 1} berhasil diekstrak: {output_path}")

    def save(self, output_path):
        """
        Menyimpan PDF

        Args:
            output_path: Path output
        """
        self.doc.save(output_path)
        print(f"PDF berhasil disimpan: {output_path}")

    def close(self):
        """Menutup PDF"""
        self.doc.close()

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()