# Rendr — Rencana produk

**30 Desember 2026 · Rancangan untuk Windows x64 · Proyek pribadi**

> Atur sekali. Pakai lagi untuk satu klip, satu folder, atau setiap rekaman baru.

## 1. Keputusan produk

Aplikasi desktop untuk menyelesaikan pekerjaan editing berulang: mengolah gerakan, memberi subtitle, merapikan audio, menyesuaikan komposisi, lalu mengekspor video. Pengguna bisa langsung merender atau meninjau hanya bagian yang perlu dikoreksi. Media diproses di komputer pengguna; setelah runtime dan model yang dipilih tersedia, proses utama berjalan offline.

- **Universal lewat preset:** gameplay, podcast, tutorial, vlog, klip streaming, dan video vertikal berbagi alat yang sama. Setiap modul bisa dimatikan. Preset awal mempertahankan durasi, rasio, dan audio sumber kecuali pengguna memilih perubahan.
- **Empat cara kerja:** Quick, Review, Batch, Watch Folder. CLI mengakses mesin yang sama. Mode menentukan kapan pekerjaan berjalan; preset menentukan hasilnya.
- **Prioritas utama: Blur + subtitle.** Gunakan antarmuka dan pipeline f0e/blur v2.45 lengkap, termasuk interpolasi, weighting, gamma, deduplikasi, filter, timescale, GPU, antrean dan konfigurasi. Tambahkan pilihan subtitle Off (bawaan), Manual (SRT/ASS) dan Auto lokal. Fitur tambahan tidak boleh menggantikan kontrol Blur.
- **Ringan seperti Blur:** ukur paket lengkap, waktu buka, dan penggunaan sumber daya. Muat mesin transkripsi dan interpolasi hanya saat dibutuhkan.
- **Batas versi 1.0:** satu berkas sumber per pekerjaan dengan satu atau beberapa target keluaran. Tidak perlu timeline multitrack, akun cloud, atau editor node untuk menyimpan dan menjalankan preset.

## 2. Nama dan identitas

**Rendr** adalah nama yang dipilih untuk proyek pribadi nonkomersial ini. Repositori GitHub direncanakan bernama `rendr` di bawah akun pemilik. Pada saat publikasi, jelaskan fungsi aplikasi dan atribusi ke f0e/blur di README untuk membedakannya dari proyek lain bernama sama.

## 3. Dari rekaman ke hasil

**Contoh A — rekaman OBS.** Tarik 12 klip ke aplikasi dan pilih *Gaming Shorts*. Gunakan track mikrofon untuk transkripsi dan track campuran untuk audio penonton. Tinjau framing 9:16 serta highlight kata. Koreksi nama pemain sekali dengan “Ganti semua” pada klip terpilih. Render hanya klip yang siap; klip tanpa track mikrofon masuk *Perlu ditinjau* tanpa menghentikan antrean.

**Contoh B — tutorial layar.** Pilih *Clean Caption*, pertahankan 16:9, matikan motion blur dan pemotongan. Pilih SRT saja untuk menghindari encode video. Saat perlu versi media sosial, gunakan transkrip yang sudah dikoreksi untuk membuat MP4 vertikal dengan subtitle tertanam.

**Contoh C — podcast.** Pilih *Podcast Clean*, dengarkan contoh sebelum/sesudah pemendekan jeda, batalkan potongan yang mengganggu, lalu ekspor versi penuh dan vertikal. Semua target memakai keputusan potong dan koreksi teks yang sama.

### Satu ruang kerja

| Area | Interaksi utama |
|---|---|
| Kiri — Preset | Pilih, cari, duplikat, simpan, impor/ekspor. Tampilkan perubahan lokal sebelum menimpa preset. |
| Tengah — Preview | Bandingkan sumber dan hasil pada waktu yang sama. Tampilkan batas aman teks, crop, serta contoh render 5 detik di posisi kursor. |
| Kanan — Pengaturan | Ringkasan yang akan berubah, lalu panel Motion, Subtitle, Audio, Potongan, Layout, Ekspor. Tampilkan pengaturan teknis hanya saat dibuka. |
| Bawah — Antrean | Nama, preset, tahap, progres, status, tujuan. Batal, coba lagi, lihat penyebab, buka hasil. |
| Review | Klik baris transkrip untuk memutar bagian terkait. Koreksi teks, waktu, pemisahan baris, posisi crop, dan potongan. Navigasi bisa lewat keyboard. |

Alur normal: **Tambah video → pilih preset → Render**. Tombol *Tinjau* opsional. Preview cepat untuk posisi dan teks diberi label draf. *Render contoh* memakai mesin ekspor final dengan konteks frame di kedua tepi supaya blur dan animasi dapat dibandingkan.

### Preset bawaan

| Preset | Gerakan dan komposisi | Subtitle dan audio |
|---|---|---|
| Clean Caption | Rasio asli, motion mati | Classic, audio asli, SRT atau burn-in |
| Gaming Smooth | Blending sesuai FPS, rasio asli | Subtitle mati, audio campuran |
| Gaming Shorts | 9:16, pilihan crop atau fit, motion bila sesuai | Pop + highlight, transkrip dari mikrofon |
| Talking Head | 9:16, crop bisa digeser | Highlight, batas aman, normalisasi suara |
| Podcast Clean | Rasio asli, pemendekan jeda opsional | Maksimal dua baris, normalisasi suara |
| Cinematic | Rasio asli, warna/LUT pilihan | Fade halus, audio asli |

Preset terdiri atas **proses**, **gaya subtitle**, dan **target ekspor**. Ketiganya bisa diganti secara terpisah. Contoh: ganti *Classic* ke *Pop* untuk seluruh antrean tanpa mengganti crop atau mengulang transkripsi. Simpan sebagai JSON berversi, validasi saat impor, dan salin pengaturan efektif ke setiap pekerjaan. Koreksi isi klip, path pribadi, dan aturan folder tidak ikut dibagikan dalam preset.

## 4. Subtitle sebagai fitur inti

1. **Sumber:** pilih transkripsi lokal (Auto/Indonesia/Inggris), impor SRT/ASS, atau tulis manual. Pilihan track transkripsi terpisah dari track yang didengar penonton. Kamus istilah membantu nama, slang, dan kosakata campuran.
2. **Koreksi:** simpan teks dan waktu sumber per kata bila tersedia. Pisah/gabung baris, geser waktu, cari/ganti, putar ulang frasa, batalkan perubahan. Tandai bagian yang timing-nya perlu dicek setelah kata ditambah atau dihapus.
3. **Gaya:** Classic, Minimal, Cinematic, Karaoke, satu kata per layar, Progressive, Highlight, Pop, Bounce, Shake, dan Gaming. Pilih font, ukuran, warna, outline, shadow, latar, posisi, kapitalisasi, durasi animasi, jumlah kata dan baris. Pisahkan pengelompokan kata dari efek gerak supaya bisa dikombinasikan.
4. **Keterbacaan:** pecah frasa menurut jeda bicara dan lebar teks aktual. Tampilkan peringatan jika font hilang atau teks keluar area aman. Jangan menganggap SRT berisi waktu tiap kata. Untuk efek per kata, tawarkan penyelarasan ke audio atau gunakan gaya per baris dengan penjelasan.
5. **Hasil:** SRT untuk teks dan waktu, ASS untuk gaya yang didukung, MP4 dengan teks tertanam untuk tampilan konsisten. Jika ASS yang diimpor punya efek yang tidak bisa diedit, pertahankan sumber dan tawarkan render apa adanya.

## 5. Mesin hybrid

Basis pembanding: [f0e/blur v2.45](https://github.com/f0e/blur/tree/v2.45), revisi `6fd0eccf7bf1c142a80473a8b0b937558e498975`. Lihat [catatan adaptasi](THIRD_PARTY_NOTICES.md).

| Bagian | Keputusan |
|---|---|
| [Modul VapourSynth](https://github.com/f0e/blur/tree/v2.45/src/vapoursynth/blur) | Gunakan `weighting.py`, `blending.py` dan utilitas terkait. Adaptasi `interpolate.py` untuk RIFE opsional dan `deduplicate.py` saat diperlukan. Simpan asal revisi dan patch lokal. |
| [Urutan motion](https://github.com/f0e/blur/blob/v2.45/src/vapoursynth/blur.py) | Jadikan referensi perhitungan bobot, gamma dan FPS. Pakai per segmen agar gerak tidak tercampur di sambungan potongan. |
| [Render Blur](https://github.com/f0e/blur/blob/v2.45/src/common/rendering.cpp) | Jalankan GUI dan renderer asli, tambahkan tahap opsional SubText sebelum VSPipe mengirim Y4M ke FFmpeg. |
| [Dependensi Windows](https://github.com/f0e/blur/blob/v2.45/ci/build-dependencies-windows.ps1) | Runtime resmi portable v2.45: VapourSynth R70, L-SMASH, Akarin, SVP, RIFE dan FFmpeg. |
| Aplikasi baru | Jendela Win32 menampung Blur dan panel subtitle. Pilihan per sesi, cache transkrip JSON. |
| Subtitle dan audio | Auto memakai Silero VAD dan [whisper.cpp](https://github.com/ggml-org/whisper.cpp) Large v3 Turbo Q5_0 pada CPU atau CUDA 12.4 opsional. Bahasa adalah bahasa sumber. Ukur kesalahan kata dengan transkrip acuan rekaman nyata. |
| Terjemahan teks | Inti opsional EN ↔ ID lokal, OPUS-MT int8 pada CPU. Pisahkan bahasa tujuan dari bahasa ucapan dan uji teks dengan acuan bilingual terpisah dari WER. |

**Anggaran performa awal — target, belum hasil pengujian**

- Bandingkan dengan [Blur v2.45 Windows](https://github.com/f0e/blur/releases/tag/v2.45) pada PC dan drive yang sama. Catat ukuran unduhan dan instalasi secara terpisah. Target paket dasar dengan motion blur dan subtitle manual ≤250 MB terkompresi. Laporkan juga total setelah model AI dan RIFE ditambahkan.
- Target saat kosong: RAM privat seluruh proses Rendr ≤150 MiB dan CPU rata-rata <1% selama 60 detik tanpa preview aktif. Ukur waktu dari peluncuran hingga siap menerima video, pisahkan peluncuran pertama dan berikutnya.
- Mode manual/SRT tidak perlu model AI. Unduh model sesuai pilihan, gunakan kembali selama batch, lalu lepaskan saat antrean selesai. Hentikan render preview saat tidak terlihat.
- Optimasi HDD: alirkan frame melalui pipe, hindari video perantara penuh, batasi pekerjaan berat ke satu sekaligus. Simpan sampel, model dan hasil uji di `.local/`. Bila proses build atau preview lambat, ukur bottleneck sebelum memindahkan cache aktif ke SSD.

**Urutan proses**

```text
FFprobe → identifikasi sumber, timebase, orientasi, warna, dan track
        → transkripsi/impor bila diperlukan → simpan koreksi di waktu sumber
        → daftar rentang yang dipertahankan → peta waktu keluaran
           ├─ video: per segmen → dedup/interpolasi/blend bila aktif → layout dan warna
           ├─ audio: potong track keluaran dengan peta yang sama → normalisasi opsional
           └─ teks: petakan waktu kata → kelompokkan frasa sesuai lebar target → ASS
        → tempel subtitle setelah efek gerak → satu encode final per target video
        → cek hasil dengan FFprobe → publikasikan sebagai berkas baru
```

- **Motion adaptif:** cek jumlah frame yang benar-benar berkontribusi. Pada 60 → 60 fps tanpa interpolasi, amount 0,6 menghasilkan nol frame blend di v2.45. Pada 300 → 60 fps dan amount 0,6, jendelanya tiga frame. Tampilkan “Perlu interpolasi” bila efek tidak akan terlihat. Jangan menyalakan RIFE diam-diam. Bedakan motion blur dari latar buram untuk video vertikal.
- **Jalur ringan:** bila motion mati, lewati VapourSynth. Bila hanya mengekspor subtitle, lewati encode video. Ganti font, layout, atau target tanpa transkripsi ulang. Ganti sumber, track, bahasa, model, atau petunjuk kosakata membuat versi transkripsi baru; koreksi sebelumnya tetap tersedia.
- **Sinkronisasi:** gunakan timestamp sumber, bukan perkiraan nomor frame. Untuk video ponsel dengan FPS variabel, validasi pemetaan ke FPS tetap sebelum memakai jalur motion. Jika belum didukung, jelaskan pilihan kepada pengguna. Bawa metadata warna yang diperlukan melewati pipa Y4M; uji SDR dahulu.
- **Resource:** mulai dengan satu pekerjaan berat pada satu waktu. Uji kemampuan encoder NVENC, AMF, atau Quick Sync secara terpisah dari dukungan CUDA untuk transkripsi dan Vulkan untuk RIFE. H.264 software sebagai cadangan ekspor. Jangan menandai efek yang gagal sebagai berhasil.

**Lisensi:** karena rencananya mengadaptasi kode Blur secara langsung, rencanakan distribusi karya gabungan dengan [GPLv3](https://github.com/f0e/blur/blob/v2.45/LICENSE). Pertahankan atribusi dan pemberitahuan lisensi, catat perubahan serta tanggal, sertakan lisensi, dan sediakan source yang sesuai dengan installer termasuk skrip build. Cek izin distribusi build FFmpeg, plugin, model, dan font secara terpisah sebelum bundling. Pemisahan proses bukan dasar untuk mengabaikan lisensi.

## 6. Otomatisasi yang bisa diandalkan

- **Quick:** langsung proses berkas dengan preset terpilih. **Review:** berhenti setelah analisis untuk koreksi. **Batch:** terapkan preset ke pilihan, lalu izinkan pengecualian per klip. **Watch Folder:** satu aturan berisi folder masuk, preset, folder keluar dan pilihan langsung render atau antre untuk review. CLI memakai aturan yang sama.
- Tunggu hingga penulisan selesai dan media terbaca. Abaikan file sementara serta keluaran aplikasi. Catat identitas sumber dan versi pekerjaan untuk mencegah duplikasi setelah restart. Jangan proses ulang file lama saat preset berubah kecuali diminta.
- Jika track wajib hilang, font tidak tersedia atau preset membutuhkan fitur yang tidak didukung, tandai *Perlu ditinjau* beserta satu tindakan perbaikan. Lanjutkan pekerjaan lain. Saat aplikasi dibuka kembali, tampilkan pekerjaan terputus untuk dicoba ulang dari tahap tersimpan.
- Tulis ke file sementara, cek hasil, lalu pindahkan ke tujuan yang belum terpakai. Jangan menimpa input. Pembatalan atau disk penuh tidak boleh meninggalkan file yang tampak selesai.

## 7. Urutan pengembangan dan syarat lulus

| Rilis | Fokus | Bukti siap lanjut |
|---|---|---|
| P0 — Uji mesin | Satu klip gameplay high-FPS dan satu klip bicara Indonesia/Inggris. Bandingkan motion dengan Blur v2.45, transkrip lokal, ASS highlight, ekspor H.264/AAC. | Hasil motion sesuai referensi pada frame sampel sebelum encode, teks tajam, audio sinkron. Catat waktu, RAM/VRAM, dan jumlah koreksi transkrip. |
| 0.1 — MVP | Drag & drop, Quick/Review/Batch, preset tersimpan, pilih track, Classic/Highlight/Pop, editor teks dan waktu, SRT, MP4, crop/fit 9:16, blending, contoh 5 detik. | Satu antrean berisi gameplay, tutorial, dan klip tanpa suara selesai atau memberi alasan review yang tepat. Ubah gaya dan ekspor ulang tanpa menjalankan model lagi. |
| 0.2 — Kreatif | RIFE, dedup, pengaturan bobot, gaya subtitle lengkap dan paket gaya, ASS, kamus, waveform, warna/LUT, normalisasi, latar buram, layout facecam, rasio 1:1 dan 4:5. | Preview dan ekspor cocok pada waktu uji. Tetap bisa membuat caption di PC tanpa dukungan RIFE. |
| 0.3 — Otomatisasi | Watch Folder, CLI, pemulihan antrean, pemendekan jeda opsional dengan padding, trim, beberapa keluaran per sumber. | Simulasi 20 file termasuk file yang masih ditulis, event ganda, restart, sumber rusak, dan pembatalan. Setiap target yang valid diterbitkan satu kali. |
| 1.0 — Windows | Installer, pengelolaan model, diagnostik, operasi offline, dokumentasi dan distribusi source. | Instalasi bersih Windows x64; uji CPU dan GPU yang diklaim didukung, nama path Unicode, disk penuh, rekaman OBS multitrack dan ponsel VFR. |

**Build Blur + subtitle · 30 Desember 2026.** Uji sintetis 480×270, 60 → SVP 1200 → 60 fps: Off, SRT manual dan Auto berhasil. GUI menerima video dan menyimpan MP4 serta SRT otomatis. Seperti Blur asli, video hasil SVP memakai 179 dari 180 frame durasi sumber (selisih satu frame); audio 3,008 detik. RIFE dan seluruh kombinasi GPU belum diuji.

**Arsip prototipe P0 awal · 30 Desember 2026** (i5-9300H, 16 GB, HDD, Windows 10). Angka memori, ukuran dan kecepatan berikut hanya untuk prototipe sebelum integrasi GUI Blur:

- `testsrc2`, 640×360, 120 → 60 fps, amount 1, bobot sama, gamma 1: SHA-256 gabungan semua bidang YUV dari 480 frame identik dengan skrip Blur v2.45 (`0884dd19317d319f02b11fbc729a1362563b087608901d3ff4492ecab4360424`). Video 8,000 dtk, AAC 8,433 dtk; durasi masing-masing dan isi paket AAC tetap sama.
- Suara sintetis Inggris: 22 kata sesuai naskah, tanpa koreksi teks. Satu kata berdurasi nol diberi estimasi awal hingga 120 ms lebih dini. Highlight diperiksa pada gambar. Uji terpisah `check_pipeline.py`: visual dan SRT 1,000 dtk, bunyi 0,9994 dtk.
- Satu render CLI tanpa cache transkrip: 9,2 dtk, puncak sampel memori privat gabungan worker 715,8 MiB (interval ~100 ms), `nvidia-smi` melaporkan 0 MiB pada GTX 1050 Ti (jalur CPU). Jendela diminimalkan 60 dtk: 1,47 MiB privat saat akhir, tanpa kenaikan waktu CPU terukur. EXE 866.816 byte; EXE + runtime lokal dan model ~298 MiB, di luar Python, arsip setup, media dan cache.
- P0 belum lulus uji footage nyata: perlu gameplay high-FPS serta rekaman bicara Indonesia/Inggris untuk memeriksa akurasi ujaran dan waktu kata. Installer dan startup belum diukur.

**Uji sinkronisasi yang menentukan:** buang jeda 00:05–00:07. Kata pada 00:09 harus muncul pada 00:07 di preview, SRT, ASS, dan MP4. Ulangi dengan banyak potongan. Target selisih pemetaan maksimal satu frame terhadap referensi manual; akurasi pengenalan kata dinilai terpisah.

**Setelah 1.0, berdasarkan kebutuhan nyata:** deteksi pembicara dan warna per suara, terjemahan, sensor kata, penekanan kata kunci, emoji, penghapusan filler, deteksi scene dan highlight, pelacakan wajah, auto zoom, upscaling, perbaikan suara, mixing dan ducking audio pengguna. Pertimbangkan editor node hanya bila urutan proses tetap menghalangi alur kerja yang terbukti sering dipakai.
