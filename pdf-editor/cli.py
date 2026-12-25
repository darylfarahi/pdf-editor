# -*- coding: utf-8 -*-
"""
CLI - Interface baris perintah interaktif
"""

import fitz  # PyMuPDF
import os


class CLI:
    """CLI untuk PDF Editor"""

    def __init__(self):
        self.doc = None
        self.current_file = None

    def run(self):
        """Jalankan CLI interaktif"""
        print("=" * 60)
        print("PDF Editor - Menu Utama")
        print("=" * 60)
        print()

        while True:
            print("Pilih menu:")
            print("1. Buka PDF")
            print("2. Edit Teks")
            print("3. Tambah Gambar")
            print("4. Hapus Halaman")
            print("5. Putar Halaman")
            print("6. Gabung PDF")
            print("7. Pisahkan PDF")
            print("8. Tambah Anotasi")
            print("9. Tambah Stempel")
            print("10. Tanda Tangan")
            print("0. Keluar")
            print()

            choice = input("Pilihan Anda: ").strip()

            if choice == '0':
                break
            elif choice == '1':
                self.open_pdf()
            elif choice == '2':
                self.edit_text()
            elif choice == '3':
                self.add_image()
            elif choice == '4':
                self.delete_page()
            elif choice == '5':
                self.rotate_page()
            elif choice == '6':
                self.merge_pdfs()
            elif choice == '7':
                self.split_pdf()
            elif choice == '8':
                self.add_annotation()
            elif choice == '9':
                self.add_stamp()
            elif choice == '10':
                self.add_signature()
            else:
                print("Pilihan tidak valid!")
            print()

        # Simpan sebelum keluar
        if self.doc:
            self.save_pdf()

    def open_pdf(self):
        """Buka PDF"""
        file_path = input("Masukkan path PDF: ").strip()

        if os.path.exists(file_path):
            try:
                self.doc = fitz.open(file_path)
                self.current_file = file_path
                print(f"PDF berhasil dibuka: {file_path}")
                print(f"Total halaman: {len(self.doc)}")
            except Exception as e:
                print(f"Error membuka PDF: {e}")
        else:
            print("File tidak ditemukan!")

    def save_pdf(self):
        """Simpan PDF"""
        if self.doc:
            output = input("Simpan ke path (kosongkan untuk file asli): ").strip()
            if not output:
                output = self.current_file
            self.doc.save(output)
            print(f"PDF berhasil disimpan: {output}")

    def edit_text(self):
        """Edit teks"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        text = input("Masukkan teks: ").strip()
        font = input("Masukkan font (default: Arial): ").strip() or "Arial"
        size = input("Masukkan ukuran font (default: 12): ").strip()
        size = int(size) if size else 12

        x = input("Posisi X (default: 50): ").strip()
        x = float(x) if x else 50

        y = input("Posisi Y (default: 100): ").strip()
        y = float(y) if y else 100

        color = input("Warna (default: black): ").strip() or "black"

        for page in self.doc:
            page.insert_text(
                (x, y),
                text,
                fontsize=size,
                fontname=font,
                color=fitz.utils.getColor(color)
            )

        print("Teks berhasil ditambahkan!")

    def add_image(self):
        """Tambahkan gambar"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        image_path = input("Masukkan path gambar: ").strip()

        if os.path.exists(image_path):
            x = input("Posisi X (default: 50): ").strip()
            x = float(x) if x else 50

            y = input("Posisi Y (default: 100): ").strip()
            y = float(y) if y else 100

            for page in self.doc:
                img = fitz.open(image_path)
                rect = fitz.Rect(x, y, x + img.width, y + img.height)
                page.insert_image(rect, pixmap=img)
                img.close()

            print("Gambar berhasil ditambahkan!")
        else:
            print("Gambar tidak ditemukan!")

    def delete_page(self):
        """Hapus halaman"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        page_num = input("Masukkan nomor halaman (0-indexed): ").strip()
        page_num = int(page_num) if page_num else 0

        if 0 <= page_num < len(self.doc):
            self.doc.delete_page(page_num)
            print(f"Halaman {page_num + 1} berhasil dihapus!")
        else:
            print("Nomor halaman tidak valid!")

    def rotate_page(self):
        """Putar halaman"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        page_num = input("Masukkan nomor halaman (0-indexed): ").strip()
        page_num = int(page_num) if page_num else 0

        angle = input("Sudut rotasi (90, 180, 270): ").strip()
        angle = int(angle) if angle else 90

        if 0 <= page_num < len(self.doc):
            self.doc[page_num].set_rotation(angle)
            print(f"Halaman {page_num + 1} berhasil diputar {angle} derajat!")
        else:
            print("Nomor halaman tidak valid!")

    def merge_pdfs(self):
        """Gabungkan PDF"""
        print("Masukkan path PDF (kosongkan untuk selesai):")
        files = []

        while True:
            file_path = input("> ").strip()
            if not file_path:
                break
            if os.path.exists(file_path):
                files.append(file_path)
            else:
                print("File tidak ditemukan!")

        if not files:
            print("Tidak ada file yang dipilih!")
            return

        output = input("Masukkan path output: ").strip()

        if not output:
            output = "merged.pdf"

        try:
            merger = fitz.open()
            for pdf_file in files:
                merger.append(pdf_file)
            merger.save(output)
            merger.close()
            print(f"PDF berhasil digabung: {output}")
        except Exception as e:
            print(f"Error: {e}")

    def split_pdf(self):
        """Pisahkan PDF"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        print("Masukkan halaman yang ingin dipisah (contoh: 1,3,5 atau 1-3,5-7):")
        pages = input("> ").strip()

        if not pages:
            print("Tidak ada halaman yang dipilih!")
            return

        output_prefix = input("Masukkan prefix output: ").strip()

        if not output_prefix:
            output_prefix = "page"

        try:
            # Parse halaman
            page_indices = []
            page_ranges = pages.split(',')

            for range_str in page_ranges:
                range_str = range_str.strip()
                if '-' in range_str:
                    start, end = range_str.split('-')
                    start = int(start.strip())
                    end = int(end.strip())
                    for i in range(start - 1, end):
                        if 0 <= i < len(self.doc):
                            page_indices.append(i)
                else:
                    page_num = int(range_str.strip()) - 1
                    if 0 <= page_num < len(self.doc):
                        page_indices.append(page_num)

            # Pisahkan halaman
            for idx in page_indices:
                new_doc = fitz.open()
                new_page = new_doc.new_page()
                new_page.insert_pdf(self.doc, from_page=idx, to_page=idx)
                output_file = f"{output_prefix}_page{idx + 1}.pdf"
                new_doc.save(output_file)
                new_doc.close()

            print(f"PDF berhasil dipisah!")
        except Exception as e:
            print(f"Error: {e}")

    def add_annotation(self):
        """Tambahkan anotasi"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        print("Pilih jenis anotasi:")
        print("1. Highlight")
        print("2. Underline")
        print("3. Strikethrough")
        print("4. Note")
        print("5. Draw")
        print("6. Arrow")

        choice = input("Pilihan Anda: ").strip()

        coords = input("Masukkan koordinat (x1,y1,x2,y2): ").strip()
        if not coords:
            print("Koordinat tidak boleh kosong!")
            return

        if choice == '1':
            for page in self.doc:
                highlight = page.new_shape()
                coords_list = [float(c) for c in coords.split(',')]
                highlight.insert_rect(fitz.Rect(*coords_list))
                highlight.finish(color=fitz.utils.getColor("yellow"), width=0)
                highlight.commit()
            print("Highlight berhasil ditambahkan!")
        elif choice == '2':
            for page in self.doc:
                underline = page.new_shape()
                coords_list = [float(c) for c in coords.split(',')]
                underline.draw_line((coords_list[0], coords_list[3]), (coords_list[2], coords_list[3]))
                underline.finish(color=fitz.utils.getColor("blue"), width=2)
                underline.commit()
            print("Underline berhasil ditambahkan!")
        elif choice == '3':
            for page in self.doc:
                strike = page.new_shape()
                coords_list = [float(c) for c in coords.split(',')]
                strike.draw_line((coords_list[0], (coords_list[1] + coords_list[3]) / 2), 
                               (coords_list[2], (coords_list[1] + coords_list[3]) / 2))
                strike.finish(color=fitz.utils.getColor("red"), width=2)
                strike.commit()
            print("Strikethrough berhasil ditambahkan!")
        elif choice == '4':
            text = input("Masukkan teks note: ").strip()
            x = input("Posisi X (default: 50): ").strip()
            x = float(x) if x else 50
            y = input("Posisi Y (default: 100): ").strip()
            y = float(y) if y else 100
            for page in self.doc:
                page.add_annotation(
                    fitz.Annotation.ANNOT_TEXT,
                    rect=fitz.Rect(x, y, x + 200, y + 50),
                    contents=text
                )
            print("Note berhasil ditambahkan!")
        elif choice == '5':
            for page in self.doc:
                draw = page.new_shape()
                coords_list = [float(c) for c in coords.split(',')]
                draw.draw_line((coords_list[0], coords_list[1]), (coords_list[2], coords_list[3]))
                draw.finish(color=fitz.utils.getColor("black"), width=2)
                draw.commit()
            print("Draw berhasil ditambahkan!")
        elif choice == '6':
            for page in self.doc:
                arrow = page.new_shape()
                coords_list = [float(c) for c in coords.split(',')]
                arrow.draw_line((coords_list[0], coords_list[1]), (coords_list[2], coords_list[3]))
                arrow.finish(color=fitz.utils.getColor("black"), width=2)
                arrow.commit()
            print("Arrow berhasil ditambahkan!")
        else:
            print("Pilihan tidak valid!")

    def add_stamp(self):
        """Tambahkan stempel"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        text = input("Masukkan teks stempel: ").strip()
        if not text:
            print("Teks stempel tidak boleh kosong!")
            return

        x = input("Posisi X (default: 100): ").strip()
        x = float(x) if x else 100
        y = input("Posisi Y (default: 100): ").strip()
        y = float(y) if y else 100

        for page in self.doc:
            page.insert_text(
                (x, y),
                text,
                fontsize=30,
                color=fitz.utils.getColor("red"),
                rotate=45
            )

        print("Stempel berhasil ditambahkan!")

    def add_signature(self):
        """Tambahkan tanda tangan"""
        if not self.doc:
            print("Silakan buka PDF terlebih dahulu!")
            return

        image_path = input("Masukkan path gambar tanda tangan: ").strip()

        if not os.path.exists(image_path):
            print("Gambar tidak ditemukan!")
            return

        x = input("Posisi X (default: 100): ").strip()
        x = float(x) if x else 100
        y = input("Posisi Y (default: 100): ").strip()
        y = float(y) if y else 100
        width = input("Lebar tanda tangan (default: 200): ").strip()
        width = float(width) if width else 200

        try:
            for page in self.doc:
                img = fitz.open(image_path)
                ratio = img.height / img.width
                height = width * ratio
                rect = fitz.Rect(x, y, x + width, y + height)
                page.insert_image(rect, pixmap=img)
                img.close()

            print("Tanda tangan berhasil ditambahkan!")
        except Exception as e:
            print(f"Error: {e}")