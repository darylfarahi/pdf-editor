# PDF Editor

Software untuk mengedit PDF dengan berbagai fitur.

## Fitur

### Edit Konten PDF
- Mengubah teks yang sudah ada
- Menambahkan teks baru
- Menghapus teks
- Mengubah font, ukuran, warna, dan posisi
- Menambahkan gambar ke dalam PDF
- Memindahkan, mengubah ukuran, dan menghapus objek

### Manajemen Halaman
- Menambah halaman kosong
- Menghapus halaman
- Memutar halaman
- Menggabungkan beberapa PDF
- Memisahkan PDF
- Mengurutkan halaman dengan drag-and-drop
- Menggandakan halaman
- Mengekstrak halaman tertentu

### Anotasi dan Markup
- Highlight teks
- Underline dan strikethrough
- Sticky notes atau komentar
- Menggambar bebas
- Menambahkan panah dan bentuk
- Menambahkan kotak dan lingkaran
- Menambahkan stempel

### Formulir dan Tanda Tangan
- Mengisi formulir PDF
- Membuat formulir interaktif
- Menambahkan tanda tangan digital
- Membuat tanda tangan menggunakan mouse
- Menambahkan tanggal
- Checkbox dan dropdown

## Cara Install

1. Install Python 3.8 atau lebih baru
2. Install dependencies:
   pip install -r requirements.txt

## Cara Menggunakan

### Mode Interaktif
python main.py

### Mode Command Line
python main.py edit --input input.pdf --output output.pdf --mode text
python main.py merge --input file1.pdf file2.pdf --output merged.pdf
python main.py split --input input.pdf --output prefix --pages 1,3,5
python main.py rotate --input input.pdf --pages 1,2 --angle 90

## Membuat Installer

python build_installer.py

Untuk membuat installer Windows (.exe), gunakan Inno Setup:
1. Buka Inno Setup Compiler
2. Buat script baru dari script.iss
3. Build installer

## Build Executable

pyinstaller --onefile --windowed --name "PDF Editor" main.py

Hasil executable akan ada di folder dist/