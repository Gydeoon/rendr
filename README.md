# Rendr

**Motion blur dan subtitle offline untuk Windows x64.** Rendr menjalankan antarmuka dan mesin asli [f0e/blur v2.45](https://github.com/f0e/blur/tree/v2.45) di dalam jendela Windows. Panel tambahan bisa membuat subtitle dari mikrofon, menerjemahkan Indonesia ↔ Inggris, atau menempelkan SRT/ASS setelah efek gerak. Video dan audio diproses di komputer sendiri.

[Mulai cepat](#mulai-cepat) · [Render di GUI](#coba-render) · [Koreksi SRT](#cek-dan-koreksi-srt-sebelum-render) · [Opsi instalasi](#menyiapkan-dari-source) · [CLI](#cli) · [Hasil uji](#hasil-uji) · [Pemecahan masalah](#pemecahan-masalah)

**Status: pratinjau Windows.** Repositori berisi kode sumber, skrip setup dan pengujian. Bangun `Rendr.exe` dengan `build.cmd`. Model AI opsional; mode Off dan Manual cukup dengan instalasi dasar. Rendr adalah proyek independen yang menggunakan Blur, bukan rilis resmi dari f0e.

## Mulai cepat

Siapkan **Git**, **Python 3.12 x64** dengan `pip`, **MinGW `g++`**, serta `curl.exe` yang dapat dipanggil dari PowerShell. Pilih folder yang bisa ditulis. Jalur pendek tanpa spasi atau karakter non-ASCII paling kompatibel dengan Blur. Jalankan dari direktori tempat proyek akan disimpan:

```powershell
git clone https://github.com/Gydeoon/rendr.git
cd rendr
python -X utf8 setup.py --translate
.\build.cmd
.\Rendr.exe
```

Contoh ini memasang transkripsi CPU dan terjemahan dua arah. Untuk transkripsi NVIDIA, **ganti** baris setup dengan `python -X utf8 setup.py --cuda --translate`. Untuk mencoba tanpa model, cukup `python -X utf8 setup.py`. Lihat [ukuran unduhan dan kebutuhan ruang](#menyiapkan-dari-source). Setelah setup, aplikasi dapat dipakai offline. `Rendr.exe` memerlukan skrip proyek dan runtime di `.local/`.

| Yang ingin dibuat | Pilihan di Rendr | Hasil |
|---|---|---|
| Video dengan motion blur saja | **Off** → seret video ke Blur | Video sesuai Config |
| Subtitle Indonesia per kata | **Auto** → Indonesia → Asli → Highlight | Video dengan sorotan kata dan SRT per frasa |
| Terjemahan tutorial Inggris | **Auto** → English → Indonesia → Classic | Video, `.srt` Indonesia dan `.source.srt` Inggris |
| Hanya teks untuk dikoreksi | **Auto** → **Cek SRT...** | SRT terbuka di Notepad tanpa encode video |
| Video dengan koreksi sendiri | **Manual** → pilih SRT/ASS → seret video yang sesuai | Teks tertanam pada video |

> **Catatan antrean:** gunakan nama sumber yang berbeda jika beberapa klip masuk ke satu folder keluaran GUI. Blur memilih nama saat klip ditambahkan. Untuk nama kembar, proses satu per satu atau gunakan [batch CLI](#cli).

## Coba render

1. Buka `Rendr.exe` → **Config**. Atur blur, weighting, gamma, interpolasi, deduplikasi, GPU, preset dan ekspor seperti di Blur. Untuk sumber dan keluaran **60 fps**, aktifkan **interpolation**, pilih **svp** dan atur **interpolated fps** lebih tinggi, misalnya **240**. Bawaan Blur: **1200**. Kembali dengan **Back**.
2. Pilih subtitle **sebelum** memasukkan video:
   - **Off** (bawaan): tanpa subtitle. Tidak memuat Whisper.
   - **Manual**: pilih berkas SRT/ASS UTF-8 atau klik **Tulis SRT** untuk membuat templat baru. Edit teks dan waktunya di Notepad, lalu simpan. Berkas yang dipilih berlaku untuk semua klip berikutnya sampai pilihan diubah.
   - **Auto**: **Track suara** memilih audio untuk transkripsi (1–6, bawaan 1). **Bahasa suara** memilih bahasa ucapan (Deteksi, Indonesia, English, Campuran). **Bahasa teks** memilih subtitle (Asli, Indonesia, English). Pilih **Asli** untuk menyalin ucapan tanpa terjemahan. Misalnya, untuk video berbahasa Inggris dengan subtitle Indonesia, pilih **English → Indonesia**. Untuk arah sebaliknya pilih **Indonesia → English**. Pilih gaya Highlight, Classic atau Pop. Gunakan **Manual** untuk memasukkan SRT yang sudah dikoreksi.
3. Untuk memeriksa teks dahulu, gunakan **Cek SRT...** di mode Auto (lihat di bawah). Untuk langsung render, klik **Open files** atau tarik video ke area Blur. Pengaturan subtitle dibaca saat tiap render dimulai; tunggu antrean selesai sebelum mengganti mode. Preview sampel di **Config** hanya memperlihatkan efek video.
4. **Folder SRT** membuka `.local/renders/`. Tujuan video mengikuti **Config → output path**, dengan bawaan `.local/renders/` di proyek ini. Jika direktori instalasi mengandung spasi atau karakter non-ASCII, bawaan video di samping sumber karena batas parser Blur. Konfigurasi terpisah di `.local/settings/blur/`. Konfigurasi `.blur-config.cfg` di folder sumber bisa mengesampingkan pengaturan global.

**Timescale:** untuk mengoreksi subtitle sebelum render, gunakan **Cek SRT...**. Hasilnya mengikuti waktu sumber, sama dengan masukan **Manual**. Saat render **Auto**, SRT pendamping (termasuk `.source.srt` bila diterjemahkan) mengikuti waktu video keluaran. Contoh: pada output timescale 0,5 dan input 1, teks pada detik 2 sumber muncul pada detik 4 hasil. Jangan gunakan SRT keluaran yang sudah diubah kecepatannya sebagai Manual untuk video sumber. Preview saat render mencakup crop dan teks; preview sampel di Config mempertahankan rasio sampel.

**Rekaman OBS:** jika audio game ada di track pertama dan mikrofon di track kedua, pilih **Track suara → 2**. Nomor mengikuti urutan audio yang benar-benar tersimpan dalam berkas, mulai dari 1, bukan nomor kanal stereo. Pilihan ini hanya dipakai untuk subtitle; Blur tetap menangani audio keluaran seperti biasa. Uji dengan **Cek SRT...** sebelum memasukkan satu antrean. Jika track tidak tersedia, pilih nomor yang sesuai; Rendr tidak otomatis beralih ke track lain.

**Bahasa bergantian:** coba **Campuran → Asli** (`--auto --language mixed`) jika bahasa berganti setelah jeda. Rendr mendeteksi ulang bahasa tiap bagian yang dipisahkan jeda Silero minimal satu detik. Ini lebih lambat daripada **Deteksi** sekali per klip. Saat memilih target Indonesia atau English, hanya bagian berbahasa lain yang diterjemahkan (ID ↔ EN). Periksa potongan pendek dan pergantian bahasa di tengah kalimat dengan **Cek SRT...**. Jika derau menutupi suara, pilih track mikrofon terpisah bila tersedia.

Auto mengelompokkan kata berdasarkan jeda, tanda baca dan panjang teks. FFmpeg memakai timestamp paket saat menyiapkan audio dan mendeteksi bagian hening minimal 0,45 detik. Jeda awal track diterapkan sekali saat membuat subtitle. Waktu sorotan kata adalah perkiraan; musik atau suara game bisa menyamarkan jeda. Cache transkrip kini memperhitungkan identitas berkas dan drive selain nama, ukuran, waktu modifikasi dan track. Transkripsi lama dihitung ulang sekali; hasil koreksi SRT tetap tersimpan.

## Cek dan koreksi SRT sebelum render

Di panel subtitle, gunakan **Tab** / **Shift+Tab** untuk berpindah, **↑** / **↓** untuk mengubah pilihan, dan **Enter** atau **Spasi** untuk menekan tombol. Garis biru menandai fokus keyboard. Saat **Cek SRT** berlangsung, tekan **Esc** untuk membatalkan. Setelah batal atau gagal, fokus kembali ke **Cek SRT**.

Panel menampilkan tahap yang sedang berjalan dan waktu berlalu, termasuk deteksi jeda untuk Campuran, transkripsi CUDA atau CPU, dan terjemahan. Tahap yang memakai hasil tersimpan bisa terlewati. Saat render Auto langsung, ikuti progres video di Blur setelah subtitle siap.

Selama ekspor, **Batalkan** menghentikan analisis. Menutup aplikasi juga meminta pembatalan. Bila ekspor sudah selesai, berkas tetap tersedia di **Folder SRT**. Pada render Auto, klip tanpa audio (track 1) atau tanpa ucapan terdeteksi tetap dirender tanpa teks. **Cek SRT** dan `--srt-only` memberi alasan jika tidak ada teks. Nomor track yang tidak tersedia tetap ditolak. Manual memeriksa format waktu SRT UTF-8, urutan awal–akhir tiap bagian dan baris teksnya.

1. Saat antrean kosong, pilih **Auto**, track suara, bahasa suara, bahasa teks dan rasio video. Klik **Cek SRT...** lalu pilih satu video. Rendr menyimpan SRT di `.local/renders/` tanpa mengenkode video. Jika nama sudah ada, Rendr menambahkan nomor. Untuk terjemahan, `.source.srt` menyimpan transkrip asli.
2. Hasil `.srt` langsung terpilih di **Manual** dan terbuka di Notepad. Koreksi teks atau waktu, pertahankan format `00:00:02,500 --> 00:00:03,500`, lalu simpan dengan **Ctrl+S**. **Edit teks** membuka kembali berkas yang dipilih. Jika hanya perlu SRT, selesai di sini.
3. Untuk menempelkan hasil, tetap di **Manual** lalu buka **video yang sama** lewat Blur. Manual membaca isi terakhir yang disimpan. SRT memakai waktu per frasa tanpa efek Highlight atau Pop. Ganti berkas atau mode sebelum memasukkan video lain.

## Menyiapkan dari source

Di Windows x64, gunakan folder lokal yang bisa ditulis. Siapkan Python 3.12 x64 dengan `pip`, `curl.exe` dan MinGW `g++` di PowerShell. Tutup Rendr, buka folder proyek, lalu pilih **satu** perintah setup. Untuk mencoba Blur dan subtitle Manual tanpa mengunduh model:

```powershell
python -X utf8 setup.py
.\build.cmd
python -X utf8 check_pipeline.py
.\Rendr.exe
```

| Kebutuhan | Opsi setelah `setup.py` | Unduhan total | Ruang setelah setup, termasuk arsip |
|---|---|---:|---:|
| Blur, RIFE, Off dan Manual | tanpa opsi | 188 MB | 685 MB |
| + Auto CPU, Whisper Turbo dan Silero | `--ai` | 767 MB | 1,27 GB |
| + terjemahan EN ↔ ID | `--translate` | 962 MB | 1,61 GB |
| Auto NVIDIA dan terjemahan | `--cuda --translate` | 1,42 GB | 2,80 GB |

Perkiraan desimal dari ukuran berkas versi ini, di luar ruang sementara, media dan hasil render. Setup memverifikasi SHA-256, mengekstrak Blur tanpa menjalankan installer sistem dan menambahkan subtitle pada akhir skrip VapourSynth lokal. Setup pertama memerlukan internet bila paket belum tersedia. Setup ulang memakai arsip dan model yang masih lengkap. Pengaturan Blur yang sudah ada dipertahankan.

**Offline dan pindah folder.** Setelah build, GUI memakai Python bawaan Blur. Tutup aplikasi, pindahkan `Rendr.exe` bersama `rendr.py`, `motion.py`, `overlay.py`, `captions.py`, `vad.py`, `translation.py` dan seluruh `.local/`. Folder ini juga bisa memuat rekaman, hasil dan cache pribadi. Buka **Config → output path** setelah pindah: jalur absolut lama tetap tersimpan. Kosongkan untuk menyimpan video di samping sumber, atau gunakan jalur ASCII tanpa spasi. **Folder SRT** tetap mengarah ke `.local/renders/` di lokasi baru.

**Jika lokasi tidak terbaca:** untuk folder aplikasi berkarakter non-ASCII, Rendr mencoba nama pendek Windows (8.3) saat memanggil Blur dan Whisper. Jika drive tidak menyediakan nama pendek ASCII atau jalur terlalu panjang, pindahkan proyek ke lokasi pendek seperti `D:\Rendr`. Setelah memperbarui `desktop.cpp`, jalankan `.\build.cmd` lagi. Jika setup melaporkan `Checksum incorrect`, hapus hanya berkas yang disebutkan lalu ulangi setup dengan koneksi internet.

Untuk NVIDIA gunakan `python setup.py --cuda` (sudah termasuk `--ai`). Paket CUDA 12.4 tambahan berukuran sekitar 460 MB untuk diunduh dan 700 MiB setelah diekstrak. Hanya transkripsi yang memakai paket ini. Aplikasi mencoba CPU bila proses CUDA gagal. Untuk memaksa **transkripsi** di CPU, atur `$env:RENDR_CPU='1'` di PowerShell sebelum menjalankan aplikasi. Cache CPU dan CUDA terpisah.

**GPU untuk video** diatur terpisah di **Config**. RIFE memakai Vulkan dan model bawaan Blur. Coba **120 fps** untuk interpolasi 2× dari 60 fps dengan blur amount 1. Untuk NVENC pilih **GPU encoding**, **NVIDIA**, dan preset **h264**. Jika encoder gagal, matikan GPU encoding dan gunakan h264 CPU. Untuk jalur video CPU pilih SVP, matikan ketiga opsi GPU, pre-interpolation dan deduplikasi RIFE. Kecepatan dan ukuran keluaran bisa berbeda meski angka quality sama.

## Terjemahan teks lokal EN ↔ ID

Tutup Rendr dan ganti perintah setup di atas dengan `python setup.py --translate` atau `python setup.py --cuda --translate` untuk transkripsi NVIDIA. Keduanya menyertakan `--ai`. Jika memperbarui GUI, jalankan `.\build.cmd` lagi. Simpan `translation.py` bersama skrip Rendr lainnya.

Setup memerlukan Python 3.12 x64 dan memasang dua model OPUS-MT int8 beserta runtime CPU di `.local/` (tambahan sekitar 286 MiB terpasang). Empat paket Python dengan versi dan SHA-256 terkunci di `translation-requirements.txt` disimpan di `.local/wheels/` (39 MiB). Setelah setup pertama, perintah yang sama dapat diulang offline selama arsip, paket dan model yang sudah diunduh masih lengkap. Periksa dengan `python -X utf8 check_translation.py`.

Di CLI, `--language` memilih bahasa ucapan (bawaan `auto`), sedangkan `--translate` memilih bahasa hasil. Jika deteksi keliru, tentukan `--language en` atau `--language id`. Jika bahasa tujuan sama dengan sumber, hanya transkrip asli yang diekspor. Untuk terjemahan beda bahasa, `.srt` berisi hasil terjemahan dan `.source.srt` berisi teks asli dengan rentang waktu frasa yang sama. MP4 menampilkan hasil terjemahan. Highlight otomatis memakai Classic karena tidak tersedia waktu per kata dalam bahasa tujuan. Pop berlaku per frasa.

Cache teks terjemahan di `.local/cache/translation/` terpisah dari transkrip. Mengubah gaya atau layout memakai kembali teks dan menerapkan waktu sumber saat ekspor. Setelah pembaruan penanganan rentang angka dan jarak, terjemahan lama dihitung ulang sekali. SRT sumber mempertahankan teks hasil transkripsi.

```powershell
python -X utf8 -c "from translation import translate; print(translate(['We need 25 more seconds.'], 'en', 'id')[0])"
python -X utf8 check_translation.py
python -X utf8 check_translation.py --fleurs
```

Uji dasar berjalan offline. Opsi `--fleurs` memakai 147 pasangan teks Google FLEURS *dev*; `--fleurs test` memakai 328 pasangan lain dari *test*. Tabel diunduh sekali ke `.local/check/` (sekitar 413 kB atau 777 kB). Uji memasangkan ID yang sama dan mengukur **chrF2** per arah: kemiripan potongan 1–6 karakter dengan satu acuan, memperhitungkan kapitalisasi dan mengabaikan spasi. Skor lebih tinggi berarti lebih mirip, bukan persentase kalimat yang benar. Periksa terutama slang, nama, negasi dan angka.

## CLI

Jalankan dari root proyek setelah setup. Ganti nama berkas contoh dengan jalur video sendiri. CLI bisa digunakan tanpa membangun launcher. Contoh pertama membaca mikrofon dari track 2, mempertahankan audio track 1 untuk penonton, dan membuat MP4 serta SRT Indonesia.

```powershell
python -X utf8 rendr.py 'rekaman OBS.mkv' --auto --language id --track 2 --audio 1 --blur 1 --fps 60
python rendr.py 'podcast.mp4' --auto --language id --track 2 --srt-only
python rendr.py 'tutorial.mp4' --auto --language en --translate id
python rendr.py 'podcast.mp4' --auto --language id --translate en --srt-only
python rendr.py 'tutorial.mp4' --sub 'koreksi.srt' --vertical
python -X utf8 rendr.py 'game.mp4' 'tutorial.mp4' 'senyap.mp4' --auto --language id --blur 1
python rendr.py --help
```

| Opsi | Arti |
|---|---|
| `--auto` atau `--sub 'teks.srt'` | Transkripsi otomatis atau impor SRT/ASS. Tanpa keduanya, hasil tidak memakai subtitle. |
| `--language auto\|id\|en\|mixed` | Bahasa ucapan. `auto` mendeteksi sekali, `mixed` per bagian setelah jeda. |
| `--translate id\|en` | Bahasa hasil; memerlukan `--auto`. Abaikan untuk mempertahankan bahasa sumber. |
| `--style classic\|highlight\|pop` | Gaya Auto. Bawaan `highlight`; terjemahan menggunakan waktu per frasa. |
| `--audio N` / `--track N` | Track keluaran (bawaan 1) dan track transkripsi (bawaan mengikuti `--audio`). |
| `--srt-only` | Memerlukan `--auto`. Lewati pemrosesan gambar dan encode video. |
| `--blur 0..2` / `--fps 24\|30\|60` | Amount bawaan 0 (mati). FPS target berlaku saat motion aktif, bawaan 60. |
| `--vertical` | Pangkas tengah ke 1080×1920. Periksa apakah subjek tetap masuk bingkai. |
| `--out 'folder'` | Tujuan hasil. Bawaan `.local/renders/`. |

**Batch CLI:** letakkan semua input berurutan. Setiap klip memakai pengaturan yang sama. Jika satu gagal, proses berlanjut dan keluar dengan kode 1 setelah melaporkan jumlah kegagalan. **Ctrl+C** menghentikan antrean (130). Hasil yang selesai tetap tersedia. Selesaikan rekaman atau penyalinan dulu. Jika identitas, ukuran atau waktu modifikasi video berubah selama proses, CLI dan Cek SRT membatalkan publikasi klip tersebut.

**Nama hasil:** CLI dan Cek SRT memilih nomor baru jika salah satu dari `.mp4`, `.srt` atau `.source.srt` sudah ada, termasuk ketika hanya mengekspor video atau teks. Ini mencegah pemutar memasangkan video baru dengan draf lama. Dalam satu ekspor, semua berkas memakai nomor yang sama. Untuk beberapa sumber bernama sama yang masuk ke satu folder, gunakan batch CLI: GUI Blur v2.45 menentukan nama MP4 saat klip ditambahkan, sehingga dua klip dalam antrean bisa saling menimpa. SRT Auto GUI dibuat sebelum encode selesai; jika render gagal atau dibatalkan, periksa MP4 sebelum memakai SRT tersebut.

`--track` memilih suara untuk transkripsi, `--audio` memilih suara keluaran; nomor dimulai dari 1. Transkrip disimpan di `.local/cache/` agar perubahan gaya tidak mengulang pengenalan suara. Folder ini dapat dihapus saat aplikasi ditutup. Model dan klip pribadi tidak masuk Git.

**CLI cepat:** `--blur` memakai skrip asli dengan bobot sama, gamma 1 dan SVP CPU otomatis bila frame kurang. Ekspor H.264 CPU dengan satu track AAC jika ada. Gunakan **Config** di aplikasi untuk pengaturan Blur lengkap. Crop 9:16 memangkas bagian tengah ke 1080×1920. Waktu per kata adalah estimasi Whisper.

## Hasil uji

Pengukuran lokal pada Windows 10 x64, Intel Core i5-9300H, RAM 16 GB, GTX 1050 Ti 4 GB dan HDD. Waktu tergantung isi rekaman, perangkat, konfigurasi dan cache. Sampel bahasa berasal dari [Google FLEURS](https://huggingface.co/datasets/google/fleurs). Data uji tidak disertakan di Git.

| Pengujian | Hasil terukur |
|---|---|
| Transkripsi Indonesia, 19 bacaan *test* | 28 kesalahan / 373 kata, WER **7,51%** pada satu ekspor GUI. Dua inferensi sebelumnya: 7,77% dan 8,04%. |
| Pengaruh derau, 21 bacaan *dev* | WER **9,66%** bersih dan **48,04%** dengan derau sintetis. Pilih mikrofon terpisah bila tersedia. |
| Terjemahan teks saja, 328 pasangan *test* | chrF2 **66,04** Inggris → Indonesia dan **62,35** Indonesia → Inggris. |
| Transkripsi tanpa cache, 95,82 detik audio *dev* | CPU 119,17 detik; CUDA 13,05 detik. Keduanya 13 kesalahan / 148 kata. |
| Cek SRT Indonesia → Inggris, 257,88 detik audio | 69,46 detik hingga Notepad pada profil baru, 0,55 detik dari cache. |
| Render 480×270, 20 detik, SVP 60 → 1200 → 60, x264 | Setelah Cek SRT: Highlight Indonesia 6,15 detik, terjemahan Inggris 8,49 detik, Off 5,68 detik. Blur sendiri 5,54 detik. Satu pengukuran per mode. |
| Saat diam 60 detik, tanpa preview | Rendr + Blur: 22,52 MiB memori privat, 71,11 MiB RSS dan CPU rata-rata 0,029% dari kapasitas mesin. |

Pada klip gerak sintetis, keluaran Rendr dan Blur sama-sama berisi 1.199 frame dari 1.200 frame sumber. Kesembilan awal frasa jatuh pada frame yang diharapkan. Selisih waktu audio terhadap sumber terukur nol sampel di lima titik. Hasil ini belum mengukur percakapan gaming alami atau sinkronisasi rekaman OBS berjam-jam.

## Menjalankan pengujian

```powershell
# Instalasi dasar
python -X utf8 check_pipeline.py

# Tambahan setelah setup --translate atau --cuda --translate
python -X utf8 check_pipeline.py --ai
python -X utf8 check_asr.py --group 3
python -X utf8 check_translation.py --fleurs test
```

`check_pipeline.py` menguji blend 120 → 60, sinkronisasi gambar/audio/subtitle, perlindungan berkas yang sudah ada serta interpolasi Blur 60 → 240 → 60 dengan SRT manual. Uji SDR BT.709 rentang penuh memeriksa level hitam/putih dan subtitle pada frame pertama dan terakhir. Tambahkan `--ai` untuk memastikan nada uji, keheningan dan 30 detik derau sintetis tidak menghasilkan dialog palsu.

Untuk menguji GPU secara lokal, tambahkan `--rife` (Vulkan, perangkat 0) atau `--nvenc` (NVIDIA H.264). `python -X utf8 check_pipeline.py --rife --nvenc` membandingkan empat kombinasi SVP CPU/RIFE dan x264/NVENC pada klip gerak 60 → 120 → 60. Uji memakai konfigurasi sementara, memeriksa encoder dalam MP4 dan melaporkan waktu termasuk peluncuran Blur. Pilih hanya opsi yang didukung perangkat.

`python check_asr.py` mengukur waktu dan **word error rate** (WER) pada delapan rekaman bacaan Indonesia dari Google FLEURS id_id/dev. `--group 1` memakai delapan rekaman berikutnya. Unduhan pertama sekitar 13 MB ke `.local/check/`. Setiap kelompok digabung menjadi satu klip. Waktu mencakup ekstraksi audio dan inferensi, tanpa unduhan, persiapan klip, atau cache transkrip. WER menghitung sisipan, penghapusan dan substitusi kata setelah mengabaikan kapital dan tanda baca; `3` dan `tiga` tetap berbeda. Angka ini tidak mengukur akurasi percakapan pribadi atau terjemahan.

`--group 2` memakai lima rekaman terpisah dari arsip yang sama. `python -X utf8 check_asr.py --group 3` memakai 19 rekaman *test* berbeda (unduhan tambahan sekitar 13 MB) dengan jeda hening dua detik dan memeriksa subtitle di tengah setiap jeda. Untuk pembanding, tambahkan `--large` untuk mengunduh dan menguji Whisper Large v3 Q5_0 (1,08 GB) secara lokal. Opsi ini hanya berlaku untuk benchmark. Aplikasi menggunakan Turbo.

Tambahkan `--noise` pada masing-masing kelompok untuk menguji referensi yang sama dengan jeda tiga detik, derau merah muda berulang dengan seed tetap, dan dengung 70 Hz. Selain WER, skrip menghitung berapa titik tengah jeda yang tertutup teks. Volume suara rekaman asli bervariasi; gangguan ini bisa lebih keras daripada pembicara.

Bandingkan satu kelompok yang sama tanpa menjalankan render lain. Pastikan log menampilkan `CUDA` pada pengukuran GPU dan `CPU` pada pengukuran CPU. `RTF` adalah waktu proses dibagi durasi audio; nilai lebih kecil lebih cepat.

```powershell
python -X utf8 check_asr.py --group 1
cmd /c "set RENDR_CPU=1&& python -X utf8 check_asr.py --group 1"
```

## Pemecahan masalah

| Gejala | Tindakan |
|---|---|
| `g++` atau Python tidak dikenali | Periksa `g++ --version`, `python --version` dan `python -m pip --version` di PowerShell yang dipakai untuk build. Gunakan Python 3.12 **64-bit** untuk terjemahan. |
| Auto atau terjemahan belum tersedia | Tutup aplikasi dan jalankan kembali setup dengan opsi yang diperlukan. `--ai` saja belum memasang terjemahan. |
| Subtitle ganda saat memutar MP4 | Matikan subtitle eksternal di pemutar. Pemutar dapat memuat SRT otomatis padahal video sudah berisi teks tertanam. |
| Ucapan terlewat atau bahasa keliru | Dengarkan track mikrofon, pilih bahasa secara eksplisit dan gunakan **Cek SRT**. Periksa nama, slang, angka dan kata negasi sebelum render. |
| Efek blur tidak terlihat pada 60 → 60 fps | Aktifkan interpolasi dan pilih FPS perantara di atas 60. Coba SVP 240 fps dengan amount 1. |
| Motion di CLI menolak sumber | Coba tanpa `--blur` untuk video dengan FPS variabel, rotasi atau waktu awal video berbeda. Untuk ekspor video HDR, siapkan sumber SDR terlebih dahulu. |
| MP4 tidak ada di Folder SRT | Lihat **Config → output path** dan folder sumber. SRT Auto dapat tersimpan sebelum encode selesai; periksa status render di Blur. |

## Struktur dan privasi

- [`desktop.cpp`](desktop.cpp) dan [`build.cmd`](build.cmd): jendela Win32, panel subtitle dan build launcher.
- [`setup.py`](setup.py): unduhan terverifikasi dan integrasi dengan salinan lokal Blur. [`overlay.py`](overlay.py) menerapkan crop dan teks sesudah efek gerak.
- [`rendr.py`](rendr.py) dan [`motion.py`](motion.py): CLI, pemilihan track, transkripsi, cache, proses video dan publikasi hasil.
- [`captions.py`](captions.py), [`vad.py`](vad.py) dan [`translation.py`](translation.py): waktu kata dan frasa, deteksi ucapan serta terjemahan lokal.
- `.local/`: runtime, model, konfigurasi, cache transkrip, data uji dan hasil. Folder ini diabaikan Git. Jangan membagikan seluruh isinya sebagai paket aplikasi karena dapat memuat media dan teks pribadi.

## Lisensi dan atribusi

Rendr menggunakan [GNU GPL v3](LICENSE). Motion diadaptasi dari [f0e/blur v2.45](https://github.com/f0e/blur/tree/v2.45) karya f0e dan kontributor. Lihat [asal kode, revisi, perubahan dan lisensi dependensi](THIRD_PARTY_NOTICES.md). Model dan komponen pihak ketiga mengikuti lisensi masing-masing. [Rencana produk](PRODUCT-PLAN.md) juga memuat fitur yang masih direncanakan.
