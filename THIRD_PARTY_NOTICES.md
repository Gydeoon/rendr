# Rendr — asal kode dan dependensi

Rendr menggunakan [f0e/blur v2.45](https://github.com/f0e/blur/tree/6fd0eccf7bf1c142a80473a8b0b937558e498975), revisi `6fd0eccf7bf1c142a80473a8b0b937558e498975`, oleh f0e dan kontributor Blur. Lisensi GNU GPL versi 3, lihat [LICENSE](LICENSE). Rendr menggunakan GPLv3. Tanpa jaminan.

30 Desember 2026 — `setup.py` mengekstrak [rilis Windows](https://github.com/f0e/blur/releases/tag/v2.45) ke `.local/`, mempertahankan EXE asli dan menambahkan tahap opsional sebelum `video.set_output()` di salinan `lib/blur.py`. `desktop.cpp` menampung jendela Blur di dalam Rendr. `overlay.py` menerapkan layout dan subtitle **sesudah** pemrosesan asli. Skrip dan dependensi upstream: [VapourSynth](https://github.com/f0e/blur/tree/v2.45/src/vapoursynth), [build Windows](https://github.com/f0e/blur/blob/v2.45/ci/build-dependencies-windows.ps1).

Catatan prototipe awal (`motion.py`, digantikan mesin asli):

- `blur.py`, `blur/weighting.py`, `blur/blending.py`: jendela ganjil berpusat, replikasi frame batas, bobot sama, gamma 1. Rendr membatasi jendela ke 3–25 frame dan memakai `std.Expr` API 4 sebagai pengganti Akarin API 3.
- `blur/interpolate.py`: pemilihan frame menurut rasio FPS; Rendr memakai pecahan rasional, `SelectEvery` untuk rasio bulat, dan `FrameEval` untuk lainnya. Interpolasi dan deduplikasi belum diaktifkan.
- Input BestSource dan output Y4M ke FFmpeg berjalan melalui API Python VapourSynth. Pembanding lokal menggunakan skrip asli Blur, VapourSynth R77, BestSource R11 dan Akarin v0.96g3.

`setup.py` mengarahkan log Python ke stderr agar tidak mencemari aliran Y4M dan memuat URL/versi serta SHA-256 dependensi eksternal. Biner, model dan font tidak disertakan dalam repositori. Lisensi hulu:

| Komponen | Asal |
|---|---|
| 7zr 26.04, ekstraksi saat setup | [7-Zip standalone reduced, public domain](https://www.7-zip.org/download.html) |
| innounp 2.72, ekstraksi lokal | [Jürgen Rathlev](https://github.com/jrathlev/InnoUnpacker-Windows-GUI/tree/aa211ee002394ce74dcffa2c35aac22454deaf06/innounp-2), GPL menurut bagian *Copyrights and licensing* di `innounp.htm` dalam `.local/innounp.zip`. |
| Runtime bawaan Blur v2.45 | [VapourSynth R70, LGPL-2.1](https://github.com/vapoursynth/vapoursynth/tree/R70), [CPython 3.12, PSF](https://docs.python.org/3.12/license.html), [FFmpeg cdbb5f1b93, GPL-3.0-or-later](https://ffmpeg.org/legal.html) menurut `ffmpeg.exe -L` pada build Windows ini. Plugin dan model bawaan mengikuti lisensi masing-masing; lihat [skrip dependensi Blur](https://github.com/f0e/blur/blob/6fd0eccf7bf1c142a80473a8b0b937558e498975/ci/build-dependencies-windows.ps1). |
| SubText R5, libass | [SubText, MIT, © 2021 VapourSynth](https://github.com/vapoursynth/subtext/blob/R5/LICENSE), [libass, ISC](https://github.com/libass/libass/blob/master/COPYING) |
| whisper.cpp v1.8.7 | [MIT](https://github.com/ggml-org/whisper.cpp/tree/v1.8.7). 31 Desember 2026: `vad.py` memakai deklarasi ABI [whisper.h](https://github.com/ggml-org/whisper.cpp/blob/v1.8.7/include/whisper.h) melalui ctypes untuk menjalankan Silero tanpa memuat model transkripsi. DLL asli. |
| Whisper Large v3 Turbo dan Large v3 multibahasa Q5_0 | [Konversi ggerganov](https://huggingface.co/ggerganov/whisper.cpp), [bobot OpenAI, MIT](https://github.com/openai/whisper#license) |
| Silero VAD v6.2.0 | [Konversi ggml-org](https://huggingface.co/ggml-org/whisper-vad), [Silero, MIT](https://github.com/snakers4/silero-vad) |
| Sampel tolok ukur `check_asr.py` dan `check_translation.py` | [Google FLEURS, id_id dan en_us](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 31 Desember 2026: gabungkan 21 rekaman Indonesia dev dan 19 test secara terpisah, tambahkan jeda dan derau sintetis opsional, normalkan teks untuk WER; pasangkan 147 teks dev dan 328 test lewat ID yang sama untuk chrF2. |
| Akselerasi opsional NVIDIA | [whisper.cpp cuBLAS 12.4 v1.8.7](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.8.7), [lisensi CUDA](https://docs.nvidia.com/cuda/archive/12.4.0/eula/index.html). 31 Desember 2026: gunakan ggml-cpu.dll dari paket CPU x64 revisi yang sama untuk kompatibilitas. |
| Terjemahan OPUS-MT (Apache-2.0) | Helsinki-NLP [EN → ID](https://huggingface.co/Helsinki-NLP/opus-mt-en-id), [ID → EN](https://huggingface.co/Helsinki-NLP/opus-mt-id-en), konversi int8 oleh sankity [4b29d6d](https://huggingface.co/sankity/opus-mt-en-id-ct2-int8/tree/4b29d6dfdee6bb89d533908b1dc0bfb2d9d6acf4), [ff748a8](https://huggingface.co/sankity/opus-mt-id-en-ct2-int8/tree/ff748a8648ab95dcb635a50639c95c3e5ec144cc). 31 Desember 2026: inferensi lokal, bobot tanpa modifikasi. |
| Runtime terjemahan x64 | [CTranslate2, MIT](https://github.com/OpenNMT/CTranslate2), [SentencePiece, Apache-2.0](https://github.com/google/sentencepiece), [NumPy, BSD](https://numpy.org/doc/stable/license.html), [PyYAML, MIT](https://github.com/yaml/pyyaml) |
