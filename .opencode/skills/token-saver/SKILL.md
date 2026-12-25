---
name: Token Saver
description: Hemat token saat kerja di repo ini — baca minimal, output ringkas, tool call efisien. Pakai saat tugas besar, banyak file, atau user minta hemat token.
---

# Token Saver

Goal: minimum context, maximum signal. Never skip validation/security.

## Baca
- Grep/glob dulu, read hanya file + rentang baris yang relevan.
- Jangan re-read file yang sudah kebaca; jangan dump file besar penuh.
- Jangan load skill/doc lain kecuali perlu. `@file` cuma kalau isinya dipakai.
- Jangan kirim ulang isi file di jawaban; rujuk path + nomor baris.

## Tool
- Tool call independen dijalankan paralel dalam satu turn.
- Prefer `edit` ketimbang rewrite file. Prefer `read` ketimbang `shell cat`.
- Satu shell command gabungan ketimbang banyak call kecil.
- Jangan jalankan ulang test/build yang sama tanpa perubahan kode.

## Output
- Jawab singkat: temuan, perubahan, bukti. Tanpa basa-basi, tanpa narasi tool call.
- Kode: patch minimal. Jangan tempel ulang kode yang tidak berubah.
- Log panjang: filter (`Select-String`, `findstr`, `--grep`) sebelum ditampilkan.
- Tabel/list hanya kalau lebih pendek dari prosa.

## Subagent
- Pindahkan riset luas/baca banyak file ke subagent; parent hanya terima ringkasan.
- Prompt subagent: tujuan, path, format output singkat. Minta path + baris, bukan isi file.

## Batas
- Validasi input, error handling, security, dan test tetap utuh.
- Kalau ragu antara hemat dan benar: benar dulu.
