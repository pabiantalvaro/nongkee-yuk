# nongkee

**nongkee** adalah aplikasi web untuk mahasiswa Fasilkom UI yang butuh tempat belajar atau nongkrong di kampus. Masalah yang mau diselesaikan sederhana: susah tahu ruang kelas mana yang sedang kosong dan sampai jam berapa, dan ajakan belajar bareng sering tenggelam di grup chat.

Lewat nongkee kamu bisa:

- **mencari ruang kelas kosong** dan tahu sampai jam berapa ruang itu bisa dipakai,
- **membuat atau ikut sesi belajar bareng (meet)** di ruang tertentu tanpa takut bentrok,
- **menemukan teman** yang sekelas atau seminat, lalu melihat apakah mereka sedang kuliah, sedang meet, atau bebas,
- **mengatur profil** berisi foto, banner, kelas, minat, dan kontak.

**Coba langsung:** https://nongkee.onrender.com

Ada juga klien desktop yang memakai akun dan data yang sama: [nongkee-desktop](https://github.com/imanuelsp/nongkee-desktop).

## Daftar isi

- [Fitur](#fitur)
- [Teknologi dan alasan pemilihannya](#teknologi-dan-alasan-pemilihannya)
- [Cara kerja](#cara-kerja)
- [Dependensi](#dependensi)
- [Instalasi](#instalasi)
- [Menjalankan aplikasi](#menjalankan-aplikasi)
- [Memperbarui jadwal dari SLCM](#memperbarui-jadwal-dari-slcm)
- [Deployment](#deployment)
- [Struktur proyek](#struktur-proyek)

## Fitur

**Kelas Kosong** (`/rooms/`)
Pilih hari, sesi waktu (08–10, 10–12, 13–15, 15–17), dan area (Gedung Baru, Gedung Lama, Lab). nongkee menampilkan ruang yang kosong beserta keterangan seperti “Kosong sampai 13:00”, dengan ruang yang paling lama kosong di urutan atas. Ruang bisa dicari berdasarkan nama (misalnya `A6.10`), dan setiap ruang punya jadwal seharian dalam bentuk garis waktu. Tombol **Start Meet Here** langsung membuka form meet di ruang itu.

**Open Meets** (`/`) dan **My Meets** (`/my-meets/`)
Buat meet dengan judul, topik, hari, sesi, dan ruang (ruang kelas atau spot santai seperti Kantin Pacil). Meet bisa terbuka untuk semua orang, atau harus disetujui host dulu. Host bisa **mengedit** judul, topik, dan aturan gabung, menerima atau menolak permintaan, dan membatalkan meet. Satu ruang kelas tidak bisa dipakai dua meet di sesi yang sama.

**Friends & Radar** (`/friends/`)
Tambah teman lewat username, lalu lihat status mereka saat ini: sedang meet, sedang kuliah, atau bebas. Ada saran teman dari kelas dan minat yang sama. Mengklik teman membuka **halaman profil lengkapnya**, termasuk kontak (WhatsApp, LINE, Instagram, GitHub, dan lainnya) yang hanya terlihat oleh teman.

**Profil** (`/profile/`)
Buka lewat menu nama di pojok kanan atas, lalu pilih **My Profile**. Di sini kamu bisa:
- mengunggah foto profil dan banner, lalu memotongnya langsung di browser (atau memilih banner preset),
- mengisi nama tampilan, bio, status, NPM, jurusan, semester, dan lokasi,
- memilih kelas yang diambil dari jadwal SLCM (ada saran kelas sesuai semester) dan mengisi minat,
- mengisi kontak,
- melihat statistik: jumlah teman, meet yang di-host, dan meet yang diikuti.

Semester naik otomatis setiap Januari dan Agustus, jadi tidak perlu diubah manual tiap semester. Kelas dan minat di profil inilah yang dipakai Friends & Radar untuk status, kelas yang sama, dan saran teman.

**Bahasa EN/ID**
Bahasa tampilan bisa diganti lewat menu nama di pojok kanan atas. Pilihannya disimpan di browser.

**Halaman admin** (`/admin/`)
Khusus admin, untuk mengelola akun, profil, meet beserta pesertanya, dan pertemanan.

## Teknologi dan alasan pemilihannya

| Teknologi | Dipakai untuk | Kenapa dipilih |
|---|---|---|
| **Python + Django 6** | Seluruh aplikasi web: routing, halaman, form, login | Satu framework sudah menyediakan login, ORM, migrasi database, form dengan validasi, perlindungan CSRF, dan halaman admin. Tim bisa fokus ke fitur, bukan menyusun banyak library. Python juga bahasa yang paling dikuasai tim. |
| **Template Django + JavaScript biasa** | Tampilan dan interaksi (filter ruang, popup, crop foto) | Halaman dirender di server, jadi cepat terbuka dan tidak butuh proses build (tanpa React/Node). JavaScript hanya dipakai untuk bagian yang perlu interaktif, misalnya mengambil daftar ruang tanpa reload halaman. |
| **PostgreSQL (Neon)** | Database di server | PostgreSQL andal untuk data yang saling terhubung (user, meet, peserta, pertemanan) dan mendukung constraint yang dipakai untuk mencegah ruang dobel. Neon menyediakan PostgreSQL terkelola gratis di region Singapore, jadi dekat dengan pengguna dan tidak perlu mengurus server database sendiri. |
| **SQLite** | Database saat development | Sudah bawaan Python, tidak perlu instalasi apa pun. Cukup `migrate` dan aplikasi langsung jalan. |
| **File JSON untuk jadwal** (`timetable.json`) | Jadwal kuliah dan daftar ruang | Jadwal hanya berubah sekali per semester dan cuma dibaca, tidak ditulis pengguna. Menyimpannya sebagai file membuat pencarian ruang kosong cepat (dibaca sekali lalu disimpan di memori), dan perubahan jadwal tercatat jelas di git. |
| **Render** | Hosting aplikasi | Ada paket gratis, dan aplikasi otomatis di-deploy ulang setiap ada perubahan di branch `main`. Semua pengaturannya ditulis di `render.yaml`, jadi bisa dibuat ulang kapan saja. |
| **Gunicorn + WhiteNoise** | Menjalankan Django di server dan menyajikan CSS/JS | Gunicorn adalah server Python standar untuk produksi. WhiteNoise menyajikan file statis langsung dari Django, jadi tidak perlu CDN atau server tambahan. |
| **Firebase Hosting** | Pratinjau tampilan statis | Gratis dan cepat untuk memamerkan tampilan halaman tanpa server. |

## Cara kerja

**Alur umum.** Browser meminta halaman ke Django. Django mengambil data dari database (meet, profil, teman) dan dari `timetable.json` (jadwal kuliah), lalu merender HTML dari template. Untuk interaksi tanpa reload, misalnya mengganti hari atau gedung di Kelas Kosong, JavaScript memanggil `/rooms/options/` dan mengganti daftar ruang dengan HTML yang dikirim server.

**Menentukan ruang kosong.** Untuk setiap ruang, nongkee menggabungkan dua sumber pada hari yang dipilih: jadwal kuliah dari `timetable.json` dan meet nongkee yang sudah memesan ruang itu. Ruang dianggap kosong kalau tidak ada kelas atau meet yang bertabrakan dengan sesi yang dipilih. Keterangan “kosong sampai jam berapa” diambil dari kegiatan berikutnya di ruang itu. Ruang lalu diurutkan dari yang paling lama kosong.

**Mencegah ruang dobel.** Saat meet dibuat di ruang kelas, nongkee mencatat pemakaian ruang (`RoomUse`) dalam satu transaksi database. Tabel itu punya aturan unik untuk kombinasi tanggal, sesi, dan ruang. Kalau dua orang memesan ruang yang sama hampir bersamaan, database hanya menerima yang pertama, dan yang kedua mendapat pesan bahwa ruang sudah terpakai.

**Status teman.** Status di Friends & Radar dihitung saat halaman dibuka. Kalau temanmu sedang ikut meet, statusnya “sedang meet”. Kalau salah satu kelas di profilnya sedang berlangsung menurut jadwal, statusnya “sedang kuliah”. Selain itu, statusnya “bebas”. Saran teman diurutkan dari jumlah kelas yang sama (bobot lebih besar) dan minat yang sama.

**Foto profil dan banner.** Gambar dipotong dan diperkecil langsung di browser, lalu dikirim sebagai teks (data URL). Server memeriksa ukuran dan isi file (bukan hanya namanya) dan hanya menerima JPG, PNG, atau WebP. Gambar disimpan di database, jadi tidak perlu layanan penyimpanan file terpisah.

**Akun.** Login memakai sistem akun bawaan Django dengan username dan password. Password disimpan dalam bentuk hash, tidak pernah dalam teks asli.

**Klien desktop.** Aplikasi `nongkee-desktop` memakai API JSON di `/api/state/` dan `/api/account/…`, dengan akun dan data yang sama seperti web.

## Dependensi

Semua dependensi Python ada di [`requirements.txt`](requirements.txt):

| Paket | Fungsi |
|---|---|
| `Django` | Framework web utama |
| `asgiref`, `sqlparse`, `tzdata` | Dependensi bawaan Django (async, format SQL, data zona waktu WIB) |
| `psycopg[binary]` | Penghubung Django ke PostgreSQL (Neon) |
| `dj-database-url` | Membaca alamat database dari variabel `DATABASE_URL` |
| `python-dotenv` | Membaca pengaturan dari file `.env` saat development |
| `gunicorn` | Server untuk menjalankan Django di Render |
| `whitenoise` | Menyajikan file CSS/JS di server |
| `requests` | Request HTTP dari sisi server |

Yang perlu dipasang di komputer:
- **Python 3.12** atau lebih baru (wajib)
- **Git** (untuk mengambil kode)
- **Node.js** (hanya kalau mau memperbarui pratinjau di Firebase)

## Instalasi

```powershell
git clone https://github.com/pabiantalvaro/nongkee-yuk.git
cd nongkee-yuk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
```

Langkah ini membuat lingkungan Python terpisah (`.venv`), memasang semua dependensi, lalu membuat database SQLite lokal (`db.sqlite3`) beserta tabel-tabelnya. File `.env` tidak diperlukan untuk menjalankan aplikasi di komputer sendiri.

## Menjalankan aplikasi

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Buka http://127.0.0.1:8000/, lalu buat akun lewat **Sign up**. Setelah itu isi profilmu lewat menu nama di pojok kanan atas, pilih **My Profile**.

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

Commit **hanya** `meets/data/timetable.json` (jangan file `.htm`-nya) lewat branch dan pull request. Setelah di-merge ke `main`, Render otomatis deploy ulang dan https://nongkee.onrender.com langsung memakai jadwal baru.


## Deployment

nongkee online di dua tempat dengan fungsi yang berbeda.

### Render (aplikasi utama)

Aplikasi lengkap berjalan di [Render](https://render.com) dengan database PostgreSQL dari [Neon](https://neon.tech). Di sinilah pengguna bisa login, membuat meet, dan menambah teman.

- **Alamat:** https://nongkee.onrender.com
- **Pengaturan:** [`render.yaml`](render.yaml) (dibaca Render sebagai Blueprint) dan [`build.sh`](build.sh) (install paket, `collectstatic`, `migrate`). Satu-satunya yang diisi manual di Render adalah `DATABASE_URL`, yaitu connection string dari Neon.

**Cara update:** kerjakan perubahan di branch, buka pull request, lalu merge ke `main`. Render otomatis membangun ulang aplikasi dan menjalankan migrasi database. Setelah 3–5 menit, versi baru sudah online. Push ke branch selain `main` tidak memicu deploy.

**Mengecek deploy:** buka service **nongkee** di dashboard Render, lalu lihat tab **Events** atau **Logs**. Deploy berhasil kalau statusnya **Deploy live**. Kalau gagal, versi lama tetap berjalan. Perbaiki lewat PR baru, atau kembali ke versi sebelumnya dengan **Rollback** di tab Events.

**Data aman saat deploy.** Akun, profil, meet, dan pertemanan tersimpan di Neon, bukan di Render, jadi tidak hilang saat aplikasi di-deploy ulang.

**Membuat akun admin di server.** Paket gratis Render tidak punya Shell, jadi akun admin dibuat dari komputer sendiri yang disambungkan ke database Neon:

```powershell
$env:DATABASE_URL = "postgresql://...connection string dari Neon..."
.\.venv\Scripts\python.exe manage.py createsuperuser
Remove-Item Env:DATABASE_URL
```

Perintah terakhir memutus sambungan ke Neon, supaya perintah berikutnya kembali memakai SQLite lokal. Setelah itu login di https://nongkee.onrender.com/admin/. Untuk menjadikan teman setim sebagai admin, buka akunnya di **Users**, centang **Staff status** dan **Superuser status**, lalu simpan.

Server Render versi gratis akan “tidur” jika lama tidak dipakai. Akses pertama setelah itu bisa butuh sekitar 50 detik, jadi buka situsnya beberapa menit sebelum demo.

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
config/                 Pengaturan Django (settings, urls, wsgi)
meets/
  models.py             Model data: Meet, RoomUse, Participation, UserProfile, Friendship
  views.py              Halaman Open Meets, Kelas Kosong, Friends, Profil, login
  forms.py              Form meet dan profil, termasuk validasi foto dan banner
  timetable.py          Logika jadwal: ruang kosong, kosong sampai jam, status teman
  admin.py              Halaman admin
  desktop_api.py        API JSON untuk nongkee-desktop
  siak.py               Pembaca halaman jadwal SLCM
  management/commands/
    import_siak.py      Perintah impor jadwal
  data/timetable.json   Jadwal kuliah dan daftar ruang
  templates/meets/      Template HTML
  static/meets/         nongkee.css, nongkee.js
build_static.py         Ekspor halaman statis untuk Firebase
render.yaml, build.sh   Pengaturan deploy Render
requirements.txt        Daftar dependensi Python
```
