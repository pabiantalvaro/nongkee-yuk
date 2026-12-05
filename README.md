# nongkee

**nongkee** adalah aplikasi web untuk mahasiswa Fasilkom UI yang butuh tempat belajar. Lewat nongkee kamu bisa:

- **mencari ruang kelas kosong** dan tahu sampai jam berapa ruang itu bisa dipakai,
- **membuat atau ikut sesi belajar bareng (meet)** di ruang tertentu,
- **menemukan teman** yang sekelas atau seminat, dan melihat apakah mereka sedang kuliah, sedang meet, atau bebas.

Aplikasi ini dibangun dengan Django. Ada juga klien desktop yang memakai akun dan data yang sama: [nongkee-desktop](https://github.com/imanuelsp/nongkee-desktop).

## Fitur

**Kelas Kosong** (`/rooms/`)
Pilih hari, sesi waktu (08–10, 10–12, 13–15, 15–17), dan gedung. nongkee menampilkan ruang yang kosong beserta keterangan seperti “Kosong sampai 13:00”. Ruang yang paling lama kosong ada di urutan atas. Kamu bisa mencari ruang berdasarkan nama (misalnya `A6.10`). Setiap ruang juga punya jadwal seharian dalam bentuk garis waktu. Dari kartu ruang, tombol **Start Meet Here** langsung membuka form meet di ruang itu.

**Open Meets** (`/`) dan **My Meets** (`/my-meets/`)
Buat meet dengan judul, topik, hari, sesi, dan ruang (ruang kelas atau tempat santai seperti Kantin Pacil). Meet bisa terbuka untuk semua orang, atau harus disetujui host dulu. Satu ruang kelas tidak bisa dipakai dua meet di sesi yang sama.

**Friends & Radar** (`/friends/`)
Tambah teman lewat username, lalu lihat status mereka saat ini. Ada juga saran teman dari kelas dan minat yang sama. Halaman detail teman menampilkan kontak mereka (WhatsApp, LINE, Instagram, dan lainnya).

## Menjalankan di komputer sendiri

Butuh **Python 3.12** atau lebih baru. Dari folder repositori, jalankan di PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Lalu buka http://127.0.0.1:8000/. Di lokal, aplikasi memakai database SQLite (`db.sqlite3`), jadi tidak perlu menyiapkan apa-apa lagi.

Untuk membuka halaman admin (`/admin/`), buat akun admin dulu:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Untuk menjalankan test:

```powershell
.\.venv\Scripts\python.exe manage.py test meets
```

## Memperbarui jadwal dari SLCM

Data Kelas Kosong berasal dari jadwal kuliah di `meets/data/timetable.json`. Saat ini isinya semester **Gasal 2026/2027**: **422 jadwal di 41 ruang** dari prodi IK, SI, KKI, AI, dan IK S2.

Jadwal ini **harus diimpor ulang setiap awal semester**, atau setiap kali jadwal kuliah berubah. Kalau tidak, informasi ruang kosong akan salah.

Impor dilakukan dengan perintah `manage.py import_siak`. Perintah ini membaca halaman **Jadwal Kuliah Keseluruhan** dari SLCM yang disimpan sebagai file HTML. (Nama perintahnya masih memakai nama lama, `import_siak`.)

### 1. Simpan halaman jadwal dari SLCM

1. Login ke SLCM di browser.
2. Buka menu **Jadwal Kuliah Keseluruhan**, lalu pilih **satu program studi** dan semester yang sedang berjalan. Pastikan tabelnya berisi kolom *Nama Kelas*, *Jadwal* (misalnya `Selasa, 10:00-11:40 (A6.10 (Ged Baru))`), dan *Dosen*.
3. Tekan **Ctrl+S**, pilih **Webpage, HTML only**, lalu simpan, misalnya ke folder Downloads dengan nama `JadwalIK.htm`.
4. Ulangi untuk **setiap prodi**, misalnya `jadwalSI.htm`, `jadwalKKI.htm`, `jadwalAI.htm`, dan `jadwalIKS2.htm`.

> File-file ini bisa memuat nama dan data akun SLCM-mu, jadi **jangan di-commit**. Simpan saja di luar folder proyek, misalnya di Downloads. Pola `jadwal*.htm` juga sudah ada di `.gitignore`.

### 2. Cek dulu dengan `--dry-run`

Masukkan semua file sekaligus, satu file per prodi. Dengan `--dry-run`, perintah ini hanya menampilkan ringkasan dan tidak mengubah apa pun:

```powershell
.\.venv\Scripts\python.exe manage.py import_siak --dry-run "$HOME\Downloads\JadwalIK.htm" "$HOME\Downloads\jadwalSI.htm" "$HOME\Downloads\jadwalKKI.htm" "$HOME\Downloads\jadwalAI.htm" "$HOME\Downloads\jadwalIKS2.htm"
```

Contoh keluarannya:

```text
422 jadwal kelas di 41 ruang (sebelumnya 422 jadwal di 41 ruang).
Dry run: timetable.json tidak diubah.
```

Perhatikan bagian-bagian ini di keluaran:
- **Jumlah jadwal dan ruang.** Kalau jauh lebih sedikit dari sebelumnya, mungkin ada prodi yang lupa disimpan.
- **`Ruang baru (…)`**: ruang yang belum ada di jadwal lama. Ini wajar di semester baru.
- **`Ruang dihapus karena tidak ada di SLCM (…)`**: ruang yang akan hilang dari Kelas Kosong. Kalau banyak ruang yang hilang, cek lagi apakah semua prodi sudah dimasukkan.
- **`Dilewati, format tidak dikenali: …`**: baris jadwal yang tidak bisa dibaca, misalnya kelas hari Minggu. Baris ini tidak ikut diimpor.
- **Error `Tabel jadwal tidak ditemukan`**: file yang disimpan bukan halaman Jadwal Kuliah Keseluruhan, atau halaman disimpan sebelum tabelnya selesai dimuat. Buka ulang halamannya, tunggu sampai tabelnya tampil, lalu simpan lagi.

### 3. Jalankan impor

Jika ringkasannya sudah benar, jalankan perintah yang sama **tanpa** `--dry-run`:

```powershell
.\.venv\Scripts\python.exe manage.py import_siak "$HOME\Downloads\JadwalIK.htm" "$HOME\Downloads\jadwalSI.htm" "$HOME\Downloads\jadwalKKI.htm" "$HOME\Downloads\jadwalAI.htm" "$HOME\Downloads\jadwalIKS2.htm"
```

Perintah ini menulis ulang `meets/data/timetable.json`:
- daftar ruang kelas dan jadwal kuliah diganti dengan isi file SLCM,
- tempat santai (Kantin Pacil, Stulo, dan lainnya) tidak berubah,
- jadwal yang muncul di beberapa prodi (misalnya mata kuliah wajib fakultas) hanya disimpan sekali.

### 4. Cek hasilnya

1. **Restart** `runserver`, karena jadwal hanya dibaca sekali saat server menyala.
2. Buka http://127.0.0.1:8000/rooms/, pilih satu hari kuliah, lalu cari satu ruang, misalnya `A6.10`. Cocokkan jadwal hariannya dengan jadwal di SLCM.
3. Jalankan test: `.\.venv\Scripts\python.exe manage.py test meets`.

### 5. Kirim ke server

Commit **hanya** `meets/data/timetable.json` (jangan file `.htm`-nya) lewat branch dan pull request. Setelah di-merge ke `main`, server akan memakai jadwal baru pada deploy berikutnya.

## Deployment

nongkee online di dua tempat dengan fungsi yang berbeda.

### Render (aplikasi utama)

Aplikasi lengkap berjalan di [Render](https://render.com) dengan database PostgreSQL dari [Neon](https://neon.tech). Di sinilah pengguna bisa login, membuat meet, dan menambah teman.

Semua pengaturannya sudah ada di [`render.yaml`](render.yaml) dan [`build.sh`](build.sh). Setiap kali ada perubahan yang masuk ke `main`, Render otomatis membangun ulang aplikasi dan menjalankan migrasi database. Jadi untuk deploy, cukup merge pull request ke `main`.

Server Render versi gratis akan “tidur” jika lama tidak dipakai. Akses pertama setelah itu bisa butuh sekitar 30–60 detik.

### Firebase Hosting (pratinjau tampilan)

https://nongkee.web.app berisi **salinan statis** halaman nongkee, yaitu HTML, CSS, dan JS saja, tanpa server dan database. Gunanya hanya untuk melihat tampilan. Di sini kamu tidak bisa login atau membuat meet, dan daftar ruang Kelas Kosong tidak muncul.

Untuk memperbaruinya (butuh Node.js dan akses ke project Firebase `nongkee`):

```powershell
npm install -g firebase-tools
firebase login
.\.venv\Scripts\python.exe build_static.py
firebase deploy --only hosting
```

`build_static.py` menyimpan halaman-halaman Django sebagai file HTML di folder `public/`, lalu `firebase deploy` mengunggah folder itu.

## Struktur proyek

```
config/                 Pengaturan Django
meets/
  models.py             Model data: Meet, UserProfile, Friendship, dll.
  views.py              Halaman Open Meets, Kelas Kosong, Friends, login
  timetable.py          Logika jadwal: ruang kosong, kosong sampai jam, status teman
  siak.py               Pembaca halaman jadwal SLCM
  management/commands/
    import_siak.py      Perintah impor jadwal
  data/timetable.json   Jadwal kuliah dan daftar ruang
  templates/meets/      Template HTML
  static/meets/         nongkee.css, nongkee.js
build_static.py         Ekspor halaman statis untuk Firebase
render.yaml, build.sh   Pengaturan deploy Render
```
