# Bug yang Ditemukan dan Diperbaiki

## 1. Migrasi gagal pada database prototipe lama

**Gejala:** server berhenti saat start dengan `sqlite3.OperationalError: no such column: conversation_id`.
**Penyebab:** `data/pangid.db` dari prototipe memiliki tabel `messages` tanpa `conversation_id`; `CREATE TABLE IF NOT EXISTS` tidak mengubah tabel lama, lalu pembuatan indeks gagal.
**Perbaikan:** migrasi v1 mengarsipkan tabel lama (`legacy_messages_imported`) dan mengimpor pesannya ke percakapan baru. Tidak ada data pengguna yang dihapus. Ditambahkan tes regresi.

## 2. Koneksi backup SQLite tidak ditutup (kunci file di Windows)

**Gejala:** berpotensi file backup tetap terkunci sehingga tidak bisa ditimpa/dihapus.
**Penyebab:** `with sqlite3.connect(...)` hanya commit, tidak menutup koneksi.
**Perbaikan:** koneksi tujuan backup ditutup eksplisit dengan `try/finally`.

## 3. Nama file backup bentrok

**Gejala:** dua backup dalam detik yang sama saling menimpa.
**Perbaikan:** stempel nama memakai mikrodetik.

## 4. PRAGMA SQLite berurutan salah

**Gejala:** potensi `database is locked` saat sibuk.
**Perbaikan:** `busy_timeout` diaktifkan sebelum mengubah `journal_mode`.

## 5. Path dokumen relatif terhadap folder proyek

**Gejala:** upload/delete dokumen gagal jika folder dokumen berada di luar `BASE_DIR` (mis. saat tes).
**Perbaikan:** path absolut disimpan; penghapusan memverifikasi file berada di dalam `data/documents`.

## 6. Zona waktu sesi belajar

**Gejala:** sesi dekat tengah malam bisa masuk tanggal yang salah (klien mengirim UTC).
**Perbaikan:** server menormalisasi timestamp ke WIB sebelum menyimpan.

## 7. Favicon 404

**Gejala:** permintaan `/favicon.ico` mengembalikan 404 dan mengotori log browser.
**Perbaikan:** favicon SVG hexagonal ditambahkan dan ditautkan; aset diuji.

## 8. Header `Server` memiliki spasi ganda

**Gejala:** `Server: PangidFoundation/0.2 ` (spasi ekor).
**Perbaikan:** `version_string()` di-override; diuji.

## 9. Data status lama tertinggal saat server gagal

**Gejala:** dashboard menampilkan versi/model lama ketika `/api/status` gagal.
**Perbaikan:** frontend mereset versi/model/waktu/model list dan menandai status offline.

## 10. Port/alamat di-hardcode di footer

**Gejala:** alamat salah jika port diubah.
**Perbaikan:** footer memakai `location.host`; waktu server diformat WIB.

## 11. Toggle notifikasi tanpa fungsi

**Gejala:** kontrol pengaturan tidak memengaruhi apa pun (melanggar aturan "tidak ada tombol palsu").
**Perbaikan:** toggle kini benar-benar menyembunyikan/menampilkan kartu jadwal & briefing di dashboard.

## 12. ResourceWarning pada tes HTTP

**Gejala:** peringatan koneksi HTTPError tidak ditutup.
**Perbaikan:** respons error ditutup eksplisit di tes.

## 13. Tes gagal dibersihkan di Windows

**Gejala:** `PermissionError` saat `TemporaryDirectory.cleanup()` karena koneksi SQLite setup tidak ditutup.
**Perbaikan:** koneksi tes ditutup dan checkpoint WAL sebelum pembersihan.

## 14. AI kehilangan konteks percakapan pada pesan pendek

**Gejala:** setelah bertanya "Sebutkan tiga langkah belajar algoritma…", pengguna menulis `gas`; jawaban yang keluar menjelaskan gas sebagai bahan kimia, bukan melanjutkan topik.
**Penyebab:** riwayat sebenarnya sudah dikirim (diverifikasi dengan `prompt_eval_count`), tetapi dua hal membuatnya tidak terpakai. (a) Ollama memakai `num_ctx` default 2048 token, sehingga pesan lama terpotong diam-diam ketika riwayat memanjang. (b) Model `qwen2.5:1.5b` membaca kata tunggal seperti `gas` secara harfiah dan tidak menghubungkannya ke pesan sebelumnya.
**Perbaikan:**
- `app/ai/ollama_client.py` mengirim `num_ctx` eksplisit (`config.OLLAMA_NUM_CTX`, default 4096, dapat diubah lewat `PANGID_NUM_CTX`) dan suhu turun ke 0.4.
- `app/ai/response_engine.py` memperluas pesan lanjutan (`gas`, `lanjut`, `ya`, `oke`, …) menjadi instruksi eksplisit sebelum dikirim ke model; teks asli tetap tersimpan di database dan tetap tampil di UI.
- Riwayat dibatasi `config.HISTORY_CHAR_BUDGET` (4000 karakter) agar tidak pernah terpotong di tengah pesan.
- `build_messages` tidak lagi menambahkan pesan pengguna kosong saat regenerate.
- Ditambahkan 4 tes regresi di `tests/test_app.py`.

**Diverifikasi:** jawaban `gas` melanjutkan topik belajar algoritma dengan contoh, baik lewat `chat_service` maupun `POST /api/chat` pada server berjalan.
