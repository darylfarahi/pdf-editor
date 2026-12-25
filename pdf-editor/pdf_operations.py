# -*- coding: utf-8 -*-
"""
PDF Operations - Modul untuk operasi PDF (merge, split, rotate, dll)
"""

import fitz  # PyMuPDF
import os


class PDFOperations:
    """Kelas untuk operasi PDF"""

    def merge(self, input_files, output_path):
        """
        Gabungkan beberapa PDF

        Args:
            input_files: List path ke file PDF
            output_path: Path output
        """
        if not input_files:
            raise ValueError("Tidak ada file PDF yang dipilih")

        # Buat dokumen baru
        merger = fitz.open()

        # Tambahkan semua file PDF
        for pdf_file in input_files:
            if os.path.exists(pdf_file):
                merger.append(pdf_file)
            else:
                print(f"Warning: File tidak ditemukan: {pdf_file}")

        # Simpan hasil
        merger.save(output_path)
        merger.close()

    def split(self, input_path, output_prefix, pages=None):
        """
        Pisahkan PDF

        Args:
            input_path: Path input PDF
            output_prefix: Prefix untuk output file
            pages: Halaman yang dipisah (format: "1,3,5" atau "1-3,5-7")
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"File tidak ditemukan: {input_path}")

        doc = fitz.open(input_path)

        # Parse halaman
        page_indices = []
        if pages:
            page_indices = self._parse_pages(pages, len(doc))
        else:
            # Pisahkan setiap halaman
            for i in range(len(doc)):
                page_indices.append(i)

        # Pisahkan halaman yang dipilih
        for idx in page_indices:
            if 0 <= idx < len(doc):
                # Buat halaman baru
                new_doc = fitz.open()
                new_page = new_doc.new_page()
                new_page.insert_pdf(doc, from_page=idx, to_page=idx)

                # Simpan file
                output_file = f"{output_prefix}_page{idx + 1}.pdf"
                new_doc.save(output_file)
                new_doc.close()

        doc.close()

    def rotate_pages(self, input_path, pages, angle=90):
        """
        Putar halaman PDF

        Args:
            input_path: Path input PDF
            pages: Halaman (format: "1,2" atau "1-3")
            angle: Sudut rotasi (90, 180, 270)
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"File tidak ditemukan: {input_path}")

        doc = fitz.open(input_path)

        # Parse halaman
        page_indices = self._parse_pages(pages, len(doc))

        # Putar halaman
        for idx in page_indices:
            if 0 <= idx < len(doc):
                doc[idx].set_rotation(angle)

        # Simpan hasil
        doc.save(input_path)
        doc.close()

    def extract_pages(self, input_path, page_numbers, output_path):
        """
        Mengekstrak halaman tertentu

        Args:
            input_path: Path input PDF
            page_numbers: Nomor halaman (0-indexed)
            output_path: Path output
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"File tidak ditemukan: {input_path}")

        doc = fitz.open(input_path)

        # Buat halaman baru
        new_doc = fitz.open()

        # Ekstrak halaman yang diminta
        for page_num in page_numbers:
            if 0 <= page_num < len(doc):
                new_page = new_doc.new_page()
                new_page.insert_pdf(doc, from_page=page_num, to_page=page_num)

        # Simpan hasil
        new_doc.save(output_path)
        new_doc.close()
        doc.close()

    def reorder_pages(self, input_path, page_order):
        """
        Mengurutkan halaman

        Args:
            input_path: Path input PDF
            page_order: Daftar nomor halaman (0-indexed)
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"File tidak ditemukan: {input_path}")

        doc = fitz.open(input_path)

        # Buat dokumen baru dengan urutan yang diinginkan
        new_doc = fitz.open()

        for page_num in page_order:
            if 0 <= page_num < len(doc):
                new_page = new_doc.new_page()
                new_page.insert_pdf(doc, from_page=page_num, to_page=page_num)

        # Simpan hasil
        new_doc.save(input_path)
        new_doc.close()
        doc.close()

    def add_blank_page(self, input_path, output_path, size=(8.5, 11)):
        """
        Menambahkan halaman kosong

        Args:
            input_path: Path input PDF
            output_path: Path output
            size: Ukuran halaman (width, height) dalam inch
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"File tidak ditemukan: {input_path}")

        doc = fitz.open(input_path)

        # Tambahkan halaman kosong
        width = size[0] * 72  # Konversi inch ke point
        height = size[1] * 72
        doc.new_page(width=width, height=height)

        # Simpan hasil
        doc.save(output_path)
        doc.close()

    def _parse_pages(self, pages_str, total_pages):
        """
        Parse string halaman ke list indeks

        Args:
            pages_str: String halaman (format: "1,3,5" atau "1-3,5-7")
            total_pages: Total halaman
        """
        page_indices = []

        # Split berdasarkan koma
        page_ranges = pages_str.split(',')

        for range_str in page_ranges:
            range_str = range_str.strip()

            # Cek apakah ini range (contoh: "1-3")
            if '-' in range_str:
                start, end = range_str.split('-')
                start = int(start.strip())
                end = int(end.strip())

                # Tambahkan semua halaman dalam range
                for i in range(start - 1, end):
                    if 0 <= i < total_pages:
                        page_indices.append(i)
            else:
                # Tambahkan halaman tunggal
                page_num = int(range_str.strip()) - 1
                if 0 <= page_num < total_pages:
                    page_indices.append(page_num)

        return page_indices