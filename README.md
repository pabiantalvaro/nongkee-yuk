# nongkee

Aplikasi web untuk mahasiswa Fasilkom UI: cari **ruang kelas kosong**, buat atau ikut **sesi belajar bareng (meet)**, dan temukan **teman sekelas atau seminat**. Dibangun dengan Django, database PostgreSQL (Neon) di server dan SQLite di lokal. Ada juga klien desktop Tkinter yang memakai API dari server yang sama ([nongkee-desktop](https://github.com/imanuelsp/nongkee-desktop)).

Semua waktu memakai zona **Asia/Jakarta (WIB)**.

## Daftar isi

- [Fitur](#fitur)
- [Menjalankan di komputer sendiri](#menjalankan-di-komputer-sendiri)
- [Variabel lingkungan (.env)](#variabel-lingkungan-env)
- [Memperbarui jadwal dari SIAK](#memperbarui-jadwal-dari-siak)
- [Deployment](#deployment)
  - [Render + Neon (server utama)](#render--neon-server-utama)
  - [Firebase Hosting (salinan statis)](#firebase-hosting-salinan-statis)
  - [Docker (alternatif)](#docker-alternatif)
- [Struktur proyek](#struktur-proyek)
- [Pengujian](#pengujian)
- [Catatan dan hal yang belum ada](#catatan-dan-hal-yang-belum-ada)

## Fitur

### Kelas Kosong (`/rooms/`)
Katalog ruang kelas berdasarkan **hari**, **sesi waktu** (08–10, 10–12, 13–15, 15–17), dan **area** (Gedung Baru, Gedung Lama, Lab, Semua). Status ruang dihitung dari jadwal kuliah di `meets/data/timetable.json` dan meet Nongkee yang sudah memesan ruang itu.

- **Kosong sampai jam berapa.** Ruang kosong menampilkan “Kosong sampai 13:00” (kelas atau meet berikutnya di hari itu) atau “Kosong sampai akhir hari”.
- **Pencarian ruang.** Ketik nama ruang, misalnya `A6.10` atau `Lab`, dan kartu langsung tersaring. Pencarian tetap berlaku saat hari, jam, atau area diganti.
- **Ringkasan dan urutan.** Contoh: “16 dari 32 ruang kosong pada 08:00 – 10:00”. Ruang yang paling lama kosong tampil di atas, ruang terpakai di bawah.
- **Filter “Hanya ruang kosong”.**
- **Jadwal harian per ruang.** Setiap kartu punya bagian “Jadwal ‹hari›” berisi garis waktu 08:00–18:00 (merah = kelas, kuning = meet Nongkee, hijau = kosong, kotak gelap = sesi yang dipilih) dan daftar lengkapnya.
- **Start Meet Here.** Tombol di kartu ruang kosong langsung membuka form meet dengan ruang itu.

### Open Meets (`/`) dan My Meets (`/my-meets/`)
- Buat meet dengan **judul, topik** (Pacillian Studies, WebDev, GameDev, AI / ML, MANBIS, Casual Nongkee), **aturan gabung** (siapa saja bisa gabung, atau perlu persetujuan host), **hari, sesi**, dan **ruang** (ruang kelas atau spot santai seperti Kantin Pacil, Stulo, dan Perpus Pacil).
- Peserta bisa **gabung**, **minta gabung**, atau **keluar**. Host bisa **menerima/menolak** permintaan dan **membatalkan** meet.
- **Ruang tidak bisa dobel.** Sistem menolak meet kedua di ruang kelas dan sesi yang sama.
- Kolom pencarian meet berdasarkan judul, topik, atau ruang. My Meets berisi meet yang kamu buat atau ikuti.

### Friends & Radar (`/friends/`)
- **Tambah teman** lewat username. Pertemanan langsung aktif di kedua akun.
- **Radar status teman:** sedang meet, sedang kuliah, atau bebas, diurutkan dari yang sedang meet.
- **Kelas dan minat yang sama** dengan kamu, serta **kelas berikutnya** temanmu.
- **Saran teman** dari kesamaan kelas (bobot lebih besar) dan minat.
- **Detail teman** (`/friends/<id>/`): profil, kelas, minat, dan kontak (WhatsApp, LINE, Instagram, GitHub, Steam, situs, email) dengan tombol salin. Hanya teman yang boleh melihat kontak.

### Akun
- Daftar dan masuk dengan **username + kata sandi** (`/signup/`, `/login/`). Sesi bertahan sampai pengguna keluar.
- Admin Django di `/admin/`.

### API desktop
Dipakai oleh klien Tkinter `nongkee-desktop`, dengan akun dan data yang sama seperti web:
- `GET /api/state/`: status meet, ruang, dan profil.
- `POST /api/account/login/`, `/signup/`, `/logout/`.

## Menjalankan di komputer sendiri

Butuh **Python 3.12** atau lebih baru. Dari folder repositori di PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Buka http://127.0.0.1:8000/. Tanpa file `.env`, aplikasi memakai SQLite (`db.sqlite3`) dan mode `DEBUG`. Untuk masuk ke `/admin/`, buat akun admin dulu:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

## Variabel lingkungan (.env)

`config/settings.py` membaca `.env`, lalu `.env.local` (yang kedua menimpa yang pertama). Kedua file ini **sudah di-.gitignore. Jangan pernah meng-commit-nya.**

| Variabel | Fungsi | Contoh / default |
|---|---|---|
| `SECRET_KEY` | Kunci keamanan Django (sesi, CSRF). **Wajib** acak dan rahasia di server. | Lokal: kunci dev bawaan |
| `DEBUG` | `True` untuk lokal, **`False` di server**. | `True` |
| `DATABASE_URL` | Alamat PostgreSQL (Neon). Kosong = pakai SQLite. | `postgresql://USER:PASSWORD@HOST/neondb?sslmode=require` |
| `RENDER_EXTERNAL_HOSTNAME` | Diisi otomatis oleh Render, dipakai untuk CSRF. | — |
| `NEON_REALTIME_URL`, `NEON_REALTIME_SECRET` | Disiapkan untuk Neon Realtime (belum dipakai kode). | — |
| `GOOGLE_CLIENT_ID` | Sisa login Google (sudah tidak dipakai). | — |

Membuat `SECRET_KEY` acak:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
```

> Kata sandi database dan `SECRET_KEY` **tidak boleh** ditulis di README, chat grup, atau file yang di-commit. Kalau sempat tersebar, ganti kata sandinya di dashboard Neon dan perbarui `DATABASE_URL` di Render.

## Memperbarui jadwal dari SIAK

Jadwal Kelas Kosong ada di `meets/data/timetable.json` (saat ini: semester Gasal 2026/2027, 422 jadwal di 41 ruang dari prodi IK, SI, KKI, AI, dan IK S2). Untuk memperbaruinya setiap semester:

1. Login ke SIAK, buka **Jadwal Kuliah Keseluruhan**, pilih satu prodi, lalu simpan halamannya dengan **Ctrl+S → Webpage, HTML only**. Ulangi untuk setiap prodi.
2. Cek dulu tanpa mengubah apa pun:

   ```powershell
   .\.venv\Scripts\python.exe manage.py import_siak --dry-run "$HOME\Downloads\JadwalIK.htm" "$HOME\Downloads\jadwalSI.htm"
   ```

   Hasilnya menampilkan jumlah jadwal, ruang baru, ruang yang hilang, dan baris yang tidak terbaca.
3. Jalankan lagi **tanpa** `--dry-run` untuk menulis `timetable.json`, lalu restart server. Commit `timetable.json` supaya server ikut ter-update saat deploy.

Impor **mengganti** daftar ruang akademik dan jadwal kelas. Daftar spot santai (`casual`) tidak berubah. Jadwal yang sama di beberapa file hanya disimpan sekali. File `.htm` dari SIAK bisa memuat data akun, jadi **jangan di-commit** (polanya sudah ada di `.gitignore`).

## Deployment

Nongkee punya dua tempat online dengan fungsi yang berbeda:

| | Render + Neon | Firebase Hosting |
|---|---|---|
| Alamat | `https://<nama-service>.onrender.com` (lihat dashboard Render) | https://nongkee.web.app |
| Isi | Aplikasi Django **lengkap**: login, buat meet, data tersimpan | **Salinan statis** halaman (HTML/CSS/JS) |
| Database | Neon PostgreSQL | Tidak ada |
| Cara update | Otomatis saat push ke `main` (jika auto-deploy aktif) | Manual: `build_static.py` lalu `firebase deploy` |

### Render + Neon (server utama)

Konfigurasi ada di [`render.yaml`](render.yaml) (Render Blueprint): web service Python `nongkee`, paket gratis, region Singapore.

- **Build:** [`build.sh`](build.sh) menjalankan `pip install`, `collectstatic`, dan `migrate`. Jadi migrasi database berjalan otomatis setiap deploy.
- **Start:** `gunicorn config.wsgi:application` (1 worker, 4 thread). File statis dilayani oleh WhiteNoise.

**Menyiapkan dari awal:**
1. **Neon:** buat project di https://neon.tech, region Asia Pacific (Singapore). Salin *connection string* versi **pooled**.
2. **Render:** *New → Blueprint*, hubungkan repositori GitHub ini. Render membaca `render.yaml`.
3. Isi environment variable di Render:
   - `DATABASE_URL` = connection string Neon (tidak disimpan di `render.yaml`, karena `sync: false`).
   - `SECRET_KEY` dibuat otomatis oleh Render (`generateValue: true`). Biarkan, atau ganti dengan kunci acak.
   - `DEBUG` = `False` (sudah di `render.yaml`).
4. Deploy. Setelah selesai, cek `https://<nama-service>.onrender.com/rooms/`.
5. Buat akun admin lewat **Shell** di dashboard Render: `python manage.py createsuperuser`.

**Mengecek setelah deploy:**
- Buka `/rooms/`. Kalau Kelas Kosong tampil dengan “Kosong sampai …”, berarti versi terbaru sudah jalan.
- Lihat **Logs** di dashboard Render. Pastikan langkah `migrate` tidak error.
- Paket gratis Render “tidur” setelah tidak dipakai beberapa saat. Akses pertama bisa lambat sekitar 30–60 detik.

[`neon.ts`](neon.ts) dan [`package.json`](package.json) adalah konfigurasi Neon CLI (branch database selain `main` otomatis kedaluwarsa setelah 7 hari). Keduanya tidak dibutuhkan untuk menjalankan Django.

### Firebase Hosting (salinan statis)

https://nongkee.web.app menyajikan halaman yang **diekspor sekali** dari Django. Halaman itu **tidak bisa** login, membuat meet, atau menyimpan data, karena tidak ada server Django dan database di belakangnya. Gunakan untuk pratinjau tampilan saja.

- [`build_static.py`](build_static.py) merender `/`, `/friends/`, `/rooms/`, `/login/`, `/signup/` (dan `/profile/` jika ada) ke folder `public/`, lalu menyalin `nongkee.css` dan `nongkee.js`.
- [`firebase.json`](firebase.json) menyajikan folder `public/`. [`.firebaserc`](.firebaserc) menunjuk project Firebase `nongkee`.
- Folder `public/` di-.gitignore, jadi harus dibuat ulang sebelum deploy.

**Update nongkee.web.app** (butuh akses ke project Firebase `nongkee` dan Node.js):

```powershell
npm install -g firebase-tools
firebase login
.\.venv\Scripts\python.exe build_static.py
firebase deploy --only hosting
```

> Halaman Kelas Kosong di salinan statis hanya berisi kerangka. Daftar ruangnya diambil dari `/rooms/options/`, yang hanya ada di server Django.

### Docker (alternatif)

[`Dockerfile`](Dockerfile) membangun image Python 3.12 yang menjalankan gunicorn di port `8080` (misalnya untuk Google Cloud Run). Image ini **tidak** menjalankan `migrate`, jadi jalankan migrasi terpisah. Isi `SECRET_KEY`, `DEBUG=False`, dan `DATABASE_URL` sebagai environment variable.

```powershell
docker build -t nongkee .
docker run -p 8080:8080 --env-file .env nongkee
```

## Struktur proyek

```
config/                 Pengaturan Django (settings.py, urls.py, wsgi.py)
meets/
  models.py             Meet, RoomUse, Participation, UserProfile, Friendship, (BlogPost, ChatMessage)
  views.py              Halaman Open Meets, Kelas Kosong, Friends, auth
  desktop_api.py        API JSON untuk klien desktop
  timetable.py          Logika jadwal: ruang kosong, kosong sampai, jadwal harian, status radar
  siak.py               Parser halaman jadwal SIAK
  management/commands/
    import_siak.py      Perintah manage.py import_siak
  data/timetable.json   Jadwal kuliah dan daftar ruang
  templates/meets/      Template HTML (home, room_cards, friends, friend_detail, auth, ...)
  static/meets/         nongkee.css, nongkee.js
build.sh                Build untuk Render
build_static.py         Ekspor statis untuk Firebase
render.yaml             Blueprint Render
firebase.json, .firebaserc   Konfigurasi Firebase Hosting
Dockerfile              Image Docker alternatif
neon.ts, package.json   Konfigurasi Neon CLI
```

## Pengujian

```powershell
.\.venv\Scripts\python.exe manage.py test meets
```

Test mencakup: kosong sampai jam dan urutan ruang, meet Nongkee yang memengaruhi jam kosong, ringkasan dan jadwal harian di halaman Kelas Kosong, impor SIAK, serta izin melihat kontak di detail teman.

## Catatan dan hal yang belum ada

- **Halaman profil belum ada.** Halaman ini dihapus dari repo ini karena dikerjakan tim lain. Data `UserProfile` (nama, kelas, minat, kontak) sudah dipakai Friends & Radar, tetapi belum ada halaman untuk mengisinya. Sementara ini isi lewat `/admin/`.
- **Login Google sudah tidak dipakai.** Fungsi `google_auth` dan `GOOGLE_CLIENT_ID` masih tersisa di kode, tetapi tidak punya route.
- **Chat dan Blog belum aktif.** Model `ChatMessage` dan `BlogPost` serta fungsi `chat_messages` ada di kode, tetapi belum punya route atau tampilan.
- **Riwayat migrasi.** Migrasi UI v2 (`0001`–`0005`) menggantikan migrasi lama (`0002_friendrequest`, `0003_desktopgrant_studentprofile`). Database yang dibuat dari versi sebelum UI v2 perlu dibuat ulang.
- Sesi waktu hanya 4 (08–10, 10–12, 13–15, 15–17). Jam 12–13 dan setelah 17:00 belum bisa dipilih.
