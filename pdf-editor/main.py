#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF Editor Pro - Entry point (GUI and CLI modes).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) == 1:
        # Launch PySide6 Desktop GUI Application
        from PySide6.QtWidgets import QApplication
        from main_window import MainWindow

        app = QApplication(sys.argv)
        app.setApplicationName("PDF Editor Pro")
        app.setOrganizationName("PDFEditor")

        window = MainWindow()
        window.show()
        sys.exit(app.exec())
    else:
        # Command Line Interface (CLI)
        parser = argparse.ArgumentParser(
            description="PDF Editor Pro - Edit PDF via CLI or GUI",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Contoh:
  python main.py edit --input in.pdf --output out.pdf --add-text "Halo PDF" --x 50 --y 100
  python main.py merge --input file1.pdf file2.pdf --output merged.pdf
  python main.py split --input in.pdf --output-dir ./parts --pages "1-2;3-5"
  python main.py rotate --input in.pdf --pages "1,3" --angle 90
            """,
        )

        subparsers = parser.add_subparsers(dest="command", help="Perintah")

        # Edit command
        edit_p = subparsers.add_parser("edit", help="Edit konten PDF")
        edit_p.add_argument("--input", required=True, help="Input PDF")
        edit_p.add_argument("--output", required=True, help="Output PDF")
        edit_p.add_argument("--add-text", help="Teks yang akan ditambahkan")
        edit_p.add_argument("--font", default="Arial", help="Font")
        edit_p.add_argument("--size", type=float, default=12.0, help="Ukuran font")
        edit_p.add_argument("--color", default="#000000", help="Warna (#RRGGBB)")
        edit_p.add_argument("--x", type=float, default=50.0, help="Posisi X")
        edit_p.add_argument("--y", type=float, default=100.0, help="Posisi Y")
        edit_p.add_argument("--image", help="Path gambar")
        edit_p.add_argument("--page", type=int, default=1, help="Nomor halaman (mulai 1)")

        # Merge command
        merge_p = subparsers.add_parser("merge", help="Gabungkan PDF")
        merge_p.add_argument("--input", nargs="+", required=True, help="File PDF input")
        merge_p.add_argument("--output", required=True, help="Output PDF")

        # Split command
        split_p = subparsers.add_parser("split", help="Pisahkan PDF")
        split_p.add_argument("--input", required=True, help="Input PDF")
        split_p.add_argument("--output-dir", required=True, help="Folder output")
        split_p.add_argument("--prefix", default="part", help="Prefix nama file")
        split_p.add_argument("--pages", help="Rentang halaman dipisah ';' (contoh: 1-2;3-5)")

        # Rotate command
        rot_p = subparsers.add_parser("rotate", help="Putar halaman PDF")
        rot_p.add_argument("--input", required=True, help="Input PDF")
        rot_p.add_argument("--output", help="Output PDF (default overwrite input)")
        rot_p.add_argument("--pages", required=True, help="Halaman (contoh: 1,3-5)")
        rot_p.add_argument("--angle", type=int, default=90, help="Sudut rotasi (90, 180, 270)")

        args = parser.parse_args()

        from pdf_backend import PDFBackend, parse_page_ranges

        backend = PDFBackend()

        if args.command == "edit":
            backend.open_document(args.input)
            p_idx = max(0, args.page - 1)
            if args.add_text:
                backend.add_text(p_idx, args.add_text, args.x, args.y, args.font, args.size, args.color)
            if args.image:
                import fitz

                rect = fitz.Rect(args.x, args.y, args.x + 200, args.y + 150)
                backend.add_image(p_idx, args.image, rect)
            saved = backend.save_document(args.output)
            print(f"PDF berhasil diedit dan disimpan ke: {saved}")

        elif args.command == "merge":
            cnt = backend.merge_pdfs(args.input, insert_into_current=False, output_path=args.output)
            print(f"Berhasil menggabungkan {len(args.input)} PDF ({cnt} halaman) ke: {args.output}")

        elif args.command == "split":
            backend.open_document(args.input)
            created = backend.split_pdf(args.output_dir, prefix=args.prefix, ranges_str=args.pages)
            print(f"Berhasil memisahkan PDF menjadi {len(created)} file di: {args.output_dir}")

        elif args.command == "rotate":
            backend.open_document(args.input)
            indices = parse_page_ranges(args.pages, backend.page_count)
            for idx in indices:
                backend.rotate_page(idx, args.angle)
            out = args.output or args.input
            backend.save_document(out)
            print(f"Berhasil memutar {len(indices)} halaman PDF: {out}")


if __name__ == "__main__":
    main()
