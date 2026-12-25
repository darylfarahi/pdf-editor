# PDF Editor Pro

Software Windows untuk mengedit PDF dengan berbagai fitur. Dibangun dengan Python + PyMuPDF (MuPDF) + PySide6. Mendukung dua mode: **Desktop GUI** dan **Command Line**.

## Fitur

### Edit Konten PDF
- Mengubah teks yang sudah ada (edit, font, ukuran, warna, posisi)
- Menambahkan teks baru
- Menghapus teks
- Menambahkan gambar ke dalam PDF
- Memindahkan, mengubah ukuran, dan menghapus objek (teks, gambar, anotasi, widget)

### Manajemen Halaman
- Menambah halaman kosong
- Menghapus halaman
- Memutar halaman (90/180/270)
- Menggabungkan beberapa PDF
- Memisahkan PDF
- Mengurutkan halaman dengan drag-and-drop
- Menggandakan halaman
- Mengekstrak halaman tertentu

### Anotasi dan Markup
- Highlight teks
- Underline dan strikethrough
- Sticky notes atau komentar
- Menggambar bebas (ink)
- Menambahkan panah
- Menambahkan kotak dan lingkaran
- Menambahkan stempel

### Formulir dan Tanda Tangan
- Mengisi formulir PDF (teks, checkbox, dropdown)
- Membuat formulir interaktif
- Menambahkan tanda tangan digital (dengan metadata SHA-256)
- Membuat tanda tangan menggunakan mouse
- Menambahkan tanggal
- Checkbox dan dropdown

## Instalasi

### Persiapan
1. Python 3.8+ (Windows)
2. Install dependensi:
   pip install -r requirements.txt

### Build Installer Windows
```bash
python build_installer.py
```
Output:
- `Output\PDF_Editor_Pro_Setup.exe` - Installer Windows (buat dengan Inno Setup)
- `dist\PDF_Editor_Pro_Portable.zip` - Versi portable

Atau jalankan langsung:
```bash
python main.py
```
(mode GUI dengan PySide6; tanpa argumen CLI)

## Penggunaan GUI

Jalankan `main.py` untuk membuka GUI:
- Panel kiri: daftar halaman (drag-and-drop untuk urutkan)
- Area tengah: canvas PDF untuk manipulasi teks, gambar, anotasi, drag/resize objek
- Panel kanan: informasi objek terpilih dan isi formulir PDF
- Ribbon tab: Edit Konten / Manajemen Halaman / Anotasi & Markup / Formulir & Tanda Tangan

Alat GUI mencakup: pilih/pindah/ubah ukuran objek, tambah teks, hapus teks area, tambah gambar, highlight/underline/strikethrough, sticky note, gambar bebas, panah, kotak, lingkaran, stempel, tambah halaman kosong, hapus/putar/gandakan halaman, ekstrak halaman, gabung/pisahkan PDF, isi formulir (teks/checkbox/dropdown), tanda tangan digital, tanda tangan mouse, dan tanggal.

## Penggunaan CLI

```bash
# Tambah teks
python main.py edit --input in.pdf --output out.pdf --add-text "Halo" --x 50 --y 100

# Gabung PDF
python main.py merge --input a.pdf b.pdf --output merged.pdf

# Pisahkan PDF (grup "1-2;3-5")
python main.py split --input in.pdf --output-dir ./parts --pages "1-2;3-5"

# Putar halaman 1 dan 3 90 derajat
python main.py rotate --input in.pdf --pages "1,3" --angle 90 --output out.pdf
```

## Struktur File

```
pdf-editor/
├── main.py              # Entry point (GUI + CLI)
├── main_window.py       # Window utama & logika UI
├── pdf_backend.py       # Backend PDF (fitz): edit, halaman, anotasi, form, tanda tangan
├── ui_widgets.py        # Dialog dan widget Qt (TextEditor, SignaturePad, dll)
├── pdf_editor.py        # Modul edit PDF (legacy)
├── pdf_operations.py    # Modul operasi PDF (legacy)
├── cli.py               # CLI interaktif (legacy)
├── build_installer.py   # Build installer
└── installer_script.iss # Skrip Inno Setup
```

## Dependensi

- PyMuPDF (fitz)
- PySide6 (GUI)
- Pillow (gambar)
- click (CLI)

## Catatan
- Font khusus Windows (Arial dll) didukung; tanpa font eksplisit akan memakai base font Helv.
- Fitur tanda tangan digital menghasilkan metadata dengan ID SHA-256 otomatis.
- Undu/redo tersedia untuk operasi edit.
