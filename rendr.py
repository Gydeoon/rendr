"""Rendr: local Windows rendering worker and CLI."""
import argparse
from contextlib import ExitStack
import hashlib
from itertools import groupby
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time
import wave

from captions import align_pauses, phrases, speech_intervals, validate_manual, write_captions

LOCAL = Path(__file__).resolve().parent / '.local'
LIB = LOCAL / 'blur/{app}/lib'
FF = [LIB / 'ffmpeg/ffmpeg.exe', '-nostdin', '-hide_banner', '-loglevel', 'error', '-xerror', '-n']
# Blur starts VSPipe without a valid stdin; never inherit its binary video output either.
QUIET = dict(stdin=sp.DEVNULL, stderr=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW)
cancel_file = None

# WM_APP + 1 in desktop.cpp. Only the worker PID and stage cross the window boundary.
EXTRACT, DETECT, CUDA, CPU, RETRY_CPU, TRANSLATE, WRITE_SRT, READY, NO_SPEECH, NO_AUDIO = range(1, 11)


def subtitle_stage(stage):
    panel = os.environ.get('RENDR_PANEL')
    if panel:
        import ctypes
        ctypes.windll.user32.PostMessageW(int(panel), 0x8001, os.getpid(), stage)


def check_cancelled():
    if cancel_file and cancel_file.exists():
        raise KeyboardInterrupt


def native_dir(folder):
    # Blur and whisper-cli use narrow paths internally, unlike Python and FFmpeg.
    if str(folder).isascii():
        return folder
    from _winapi import GetShortPathName
    short = GetShortPathName(str(folder))
    if not short.isascii():
        raise ValueError(r'Pindahkan folder Rendr ke jalur ASCII, misalnya D:\Rendr.')
    return Path(short)


def run_speech(cmd, cwd, *, stdout=sp.DEVNULL):
    check_cancelled()
    # Windows will not deliver Ctrl+C to a CREATE_NO_WINDOW worker; interrupt the wait ourselves.
    with sp.Popen(cmd, cwd=cwd, stdout=stdout, **QUIET) as proc:
        try:
            while True:
                try:
                    out, err = proc.communicate(timeout=0.25)
                    break
                except sp.TimeoutExpired:
                    check_cancelled()
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        result = sp.CompletedProcess(cmd, proc.returncode, out, err)
        result.check_returncode()
        return result


def probe(path):
    data = sp.check_output([LIB / 'ffmpeg/ffprobe.exe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path], **QUIET)
    info = json.loads(data)
    streams = info['streams']
    video = next((s for s in streams if s['codec_type'] == 'video' and not s['disposition']['attached_pic']), None)
    if video is None:
        raise ValueError('Berkas tidak berisi video. Pilih berkas video lain.')
    return video, [s for s in streams if s['codec_type'] == 'audio'], info['format']


def speech_offset(tracks, info, track):
    if not tracks:
        raise ValueError('Video tidak memiliki track audio. Pilih video dengan suara.')
    if not 1 <= track <= len(tracks):
        raise ValueError(f'Track suara {track} tidak tersedia. Video ini memiliki {len(tracks)} track audio.')
    # Blur maps the source audio relative to the container start, not the first video frame.
    start = float(info.get('start_time', 0))
    return float(tracks[track-1].get('start_time', start)) - start


def read_cache(path):
    try:
        return json.loads(path.read_text('utf-8'))
    except (FileNotFoundError, ValueError):
        return None


def save_cache(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete_on_close=False) as f:
        json.dump(data, f, separators=(',', ':'))
        f.close()
        os.replace(f.name, path)


def mixed_speech(tmp, command, intervals):
    # Re-detect language after substantial pauses without carrying over earlier dialogue.
    spans = []
    for start, end in intervals:
        if spans and start - spans[-1][1] < 1000:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    items = []
    with wave.open(str(tmp / 'speech.wav'), 'rb') as audio:
        for i in range(0, len(spans), 32):
            batch = spans[i:i+32]
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                files = []
                for start, end in batch:
                    name = f'{start}.wav'
                    files.append(name)
                    audio.setpos(start * 16)
                    with wave.open(str(Path(work) / name), 'wb') as part:
                        part.setparams(audio.getparams())
                        for pos in range(start, end, 30000):
                            part.writeframesraw(audio.readframes(min(30000, end - pos) * 16))
                run_speech([*command, '-oj', *files], work)
                for name, (start, end) in zip(files, batch):
                    result = json.loads((Path(work) / (name + '.json')).read_bytes())
                    for word in result['transcription']:
                        if word['text'].strip():
                            times = {k: min(end, start + t) for k, t in word['offsets'].items()}
                            items.append({'text': word['text'], 'offsets': times, 'language': result['result']['language']})
    return items


def source_id(src):
    stat = src.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def check_source(src, before):
    if source_id(src) != before:
        raise ValueError('Video berubah saat diproses. Tunggu rekaman atau penyalinan selesai lalu coba lagi.')


def transcribe(src, track, language, tmp, *, use_cache=True, large=False):
    """Return source words and the actual spoken language, including on cache hits."""
    model = LOCAL / 'models' / ('ggml-large-v3-q5_0.bin' if large else 'ggml-large-v3-turbo-q5_0.bin')
    vad = LOCAL / 'models/ggml-silero-v6.2.0.bin'
    if not model.is_file() or not vad.is_file() or not (LOCAL / 'whisper-cli.exe').is_file():
        raise ValueError('Komponen transkripsi belum lengkap. Jalankan python setup.py --ai.')
    models = native_dir(model.parent)
    model, vad = models / model.name, models / vad.name
    vad_flags = ['--vad', '-vm', str(vad), '-vsd', '500', '-vp', '200']
    options = ['-ml', '1', '-sow', '-sns']
    before = source_id(src)
    gpu = LOCAL / 'cuda124/whisper-cli.exe'
    engines = [LOCAL / 'whisper-cli.exe']
    if gpu.is_file() and os.environ.get('RENDR_CPU') != '1':
        engines.insert(0, gpu)
    for engine in engines:
        backend = ['-nfa'] if engine == gpu else []
        flags = ['-l', language, *options, *vad_flags, *backend]
        key = json.dumps([str(src), before, track, flags, model.name, '1.8.7', 'pauses-v6'])
        cache = LOCAL / 'cache' / (hashlib.sha256(key.encode()).hexdigest() + '.json')
        if use_cache:
            saved = read_cache(cache)
            if isinstance(saved, dict) and isinstance(saved.get('words'), list) and saved.get('language'):
                print('Using saved transcript')
                return saved['words'], saved['language']
        if engine == engines[0]:
            subtitle_stage(EXTRACT)
            # Restore gaps in the mic packets before measuring silence; add the track start only at export.
            filters = ('aresample=16000:async=1:osf=s16:ochl=mono,asetpts=N/SR/TB,'
                       'silencedetect=n=-40dB:d=0.45,ametadata=mode=print:file=pauses.txt')
            run_speech([*FF, '-i', src, '-map', f'0:a:{track-1}', '-af', filters, 'speech.wav'], tmp)
            check_source(src, before)
            if language == 'mixed':
                subtitle_stage(DETECT)
                worker = Path(__file__).resolve().with_name('vad.py')
                cmd = [LIB / 'vapoursynth/python.exe', '-I', '-S', worker, vad, FF[0]]
                intervals = json.loads(run_speech(cmd, tmp, stdout=sp.PIPE).stdout)
        subtitle_stage(CUDA if engine == gpu else CPU if engine == engines[0] else RETRY_CPU)
        print('Transcribing speech locally:', 'CUDA' if engine == gpu else 'CPU', flush=True)
        try:
            command = [engine, '-m', model, '-t', '4']
            if language == 'mixed':
                command += ['-l', 'auto', *options, *backend]
                items = mixed_speech(tmp, command, intervals)
            else:
                run = run_speech([*command, *flags, '-oj', '-of', 'words', '-f', 'speech.wav'], tmp)
                result = json.loads((tmp / 'words.json').read_text('utf-8'))
                items = result['transcription']
                intervals = speech_intervals(run.stderr.decode('utf-8', errors='replace'))
                for word in items:
                    word.pop('timestamps', None)  # Same times as offsets, formatted as strings.
                if language == 'auto':
                    language = result['result']['language']
            break
        except (sp.CalledProcessError, OSError, json.JSONDecodeError):
            if engine != gpu:
                raise
            print('CUDA failed, retrying on CPU.', file=sys.stderr)
            (tmp / 'words.json').unlink(missing_ok=True)
    check_cancelled()
    check_source(src, before)
    align_pauses(items, (tmp / 'pauses.txt').read_text('utf-8'), intervals)
    if use_cache:
        save_cache(cache, {'language': language, 'words': items})
    return items, language


def translated_lines(lines, source, target):
    from translation import CACHE_VERSION, translate
    key = json.dumps([CACHE_VERSION, source, target, lines])
    cache = LOCAL / 'cache/translation' / (hashlib.sha256(key.encode()).hexdigest() + '.json')
    saved = read_cache(cache)
    if isinstance(saved, list) and len(saved) == len(lines) and all(isinstance(s, str) and s.strip() for s in saved):
        print('Using saved translation')
        return saved
    subtitle_stage(TRANSLATE)
    print(f'Translating locally: {source} -> {target}', flush=True)
    unique = list(dict.fromkeys(lines))
    by_line = dict(zip(unique, translate(unique, source, target), strict=True))
    result = [by_line[line] for line in lines]
    save_cache(cache, result)
    return result


def auto_captions(src, track, language, target, tmp, offset, style, portrait, *, srt_only=False, srt_scale=1, spans=None):
    if target and target not in ('en', 'id'):
        raise ValueError('Translation target must be en or id.')
    # Release extracted audio before translation and the final video encode.
    with tempfile.TemporaryDirectory(dir=tmp) as work:
        items, source = transcribe(src, track, language, Path(work))
    translating = bool(target and target != source)
    groups, languages = [], []
    for lang, section in groupby(items, lambda item: item.get('language', source)):
        for group in phrases(section, round(offset * 1000), portrait, translating=translating):
            groups.append(group)
            languages.append(lang)
    if not groups:
        if srt_only:
            raise ValueError('Ucapan tidak terdeteksi. Periksa suara pada track yang dipilih.')
        print('Ucapan tidak terdeteksi. Render tanpa subtitle.')
        return {}
    outputs = {'srt': tmp / 'captions.srt'}
    translations = None
    if translating and set(languages) != {target}:
        if not set(languages) <= {'en', 'id'}:
            raise ValueError('Terjemahan hanya mendukung ucapan Indonesia dan Inggris. Pilih teks Asli.')
        translations = [' '.join(w[2] for w in group) for group in groups]
        indices = [i for i, lang in enumerate(languages) if lang != target]
        source = languages[indices[0]]
        translated = translated_lines([translations[i] for i in indices], source, target)
        for i, line in zip(indices, translated, strict=True):
            translations[i] = line
        outputs['source.srt'] = tmp / 'source.srt'
        if style == 'highlight':
            print('Using Classic for translation: only phrase timings are available.')
    subtitle_stage(WRITE_SRT)
    write_captions(tmp, groups, style, portrait, translations, srt_only=srt_only, srt_scale=srt_scale)
    if spans is not None:
        spans.extend((g[0][0], g[-1][1]) for g in groups)
    return outputs


def save_outputs(folder, base, outputs):
    # Reserve the whole stem: simultaneous SRT-only and video-only exports have no file in common.
    def claim(path, flags):
        return os.open(path, flags | os.O_TEMPORARY)

    other = {'mp4', 'srt', 'source.srt'} - outputs.keys()
    n = 1
    while True:
        check_cancelled()
        name = base if n == 1 else f'{base} ({n})'
        n += 1
        targets = {ext: folder / f'{name}.{ext}' for ext in outputs}
        if any(path.exists() for path in targets.values()):
            continue
        try:
            with open(folder / f'{name}.tmp', 'xb', opener=claim), ExitStack() as rollback:
                if any((folder / f'{name}.{ext}').exists() for ext in other):
                    continue
                for ext, path in outputs.items():
                    check_cancelled()
                    target = targets[ext]
                    path.rename(target)  # On Windows this never replaces an existing file.
                    rollback.callback(target.rename, path)
                rollback.pop_all()
            break
        except FileExistsError:
            continue  # Another export claimed this name after the existence check.
    for target in targets.values():
        print('Saved:', target)
    return targets.get('srt')


def progress(stream, duration):
    for line in stream:
        if line.startswith(b'out_time_us='):
            value = line.strip().split(b'=')[1]
            if value.isdigit() and duration > 0:
                print(f'Encoding H.264   {min(99, int(value) / 10000 / duration):.0f}%', flush=True)


def encode(src, video, audio, duration, tmp, subtitle, args):
    cmd = [*FF]
    clip = None
    colors = []
    if args.blur:
        from motion import motion_command
        print('Preparing motion blur...')
        clip = motion_command(LIB, src, video, args.fps, args.blur)
        cmd += ['-f', 'yuv4mpegpipe', '-i', 'pipe:0']
        for field in ('color_primaries', 'color_transfer', 'color_space', 'color_range'):
            if video.get(field) not in (None, 'unknown', 'reserved'):
                colors += ['-' + {'color_space':'colorspace','color_transfer':'color_trc'}.get(field, field), video[field]]
    cmd += ['-i', src, '-map', '0:v:0' if clip is not None else f"0:{video['index']}"]
    if audio:
        cmd += ['-map', f'{int(clip is not None)}:a:{args.audio-1}']
        if audio[args.audio-1]['codec_name'] == 'aac':
            cmd += ['-c:a', 'copy']
        else:
            cmd += ['-c:a', 'aac', '-b:a', '192k']
    filters = []
    if args.vertical:
        filters += ['scale=1080:1920:force_original_aspect_ratio=increase', 'crop=1080:1920', 'setsar=1']
    else:
        filters += ['pad=ceil(iw/2)*2:ceil(ih/2)*2']
    if subtitle:
        filters.append('subtitles=' + subtitle)
    cmd += [*colors, '-progress', 'pipe:1', '-vf', ','.join(filters), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', 'render.mp4']
    print('Encoding H.264...')
    with ExitStack() as stack:
        pipe = stack.enter_context(sp.Popen(clip, stdout=sp.PIPE)) if clip else None
        if pipe:
            stack.callback(pipe.kill)
        ff = stack.enter_context(sp.Popen(cmd, cwd=tmp, stdin=pipe.stdout if pipe else sp.DEVNULL, stdout=sp.PIPE))
        stack.callback(ff.kill)
        if pipe:
            pipe.stdout.close()
        progress(ff.stdout, duration)
        if ff.wait() or (pipe and pipe.wait()):
            raise ValueError('Blur or FFmpeg could not encode this video.')
    result, sound, _ = probe(tmp / 'render.mp4')
    if result['codec_name'] != 'h264' or bool(audio) != bool(sound) or (sound and sound[0]['codec_name'] != 'aac'):
        raise ValueError('Output validation failed.')
    if 'duration' in video:
        frame_time = 1 / args.fps if clip is not None else 0.05
        if abs(float(result['duration']) - float(video['duration'])) > frame_time + 0.001:
            raise ValueError('Output video duration differs from source. Check frame timestamps.')


def render(args, source):
    src = source.resolve(strict=True)
    if not src.is_file():
        raise ValueError('Select a video file.')
    before = source_id(src)
    print('Analyzing', src.name)
    video, audio, info = probe(src)
    track = args.audio if args.track is None else args.track
    auto = args.auto and (audio or args.srt_only or track != 1)
    if auto:
        offset = speech_offset(audio, info, track)
    elif args.auto:
        print('Video tanpa audio. Render tanpa subtitle.')
    if (audio or args.audio != 1) and not 1 <= args.audio <= len(audio):
        raise ValueError('Output audio track not found.')
    if args.srt_only and not args.auto:
        raise ValueError('--srt-only requires --auto.')
    if args.translate and not args.auto:
        raise ValueError('--translate requires --auto.')
    if not 0 <= args.blur <= 2:
        raise ValueError('Blur amount must be between 0 and 2.')
    first_pts = float(info.get('start_time', 0))
    if not args.srt_only and args.blur and float(video.get('start_time', 0)) != first_pts:
        raise ValueError('Offset video start: turn off motion to preserve sync.')
    if not args.srt_only and video.get('color_transfer') in ('smpte2084', 'arib-std-b67'):
        raise ValueError('HDR video is not yet supported. Use an SDR source.')
    folder = args.out.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.rendr-', dir=folder) as work:
        tmp = Path(work)
        subtitle = None
        outputs = {}
        if auto:
            outputs = auto_captions(src, track, args.language, args.translate, tmp, offset, args.style,
                                    args.vertical or video['height'] > video['width'], srt_only=args.srt_only)
            if outputs:
                subtitle = 'captions.ass'
        elif args.sub:
            validate_manual(args.sub)
            subtitle = 'captions' + args.sub.suffix.lower()
            shutil.copyfile(args.sub, tmp / subtitle)
        if not args.srt_only:
            encode(src, video, audio, float(info.get('duration', 0)), tmp, subtitle, args)
            outputs['mp4'] = tmp / 'render.mp4'
        check_source(src, before)
        return save_outputs(folder, src.stem + ' - Rendr', outputs)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Rendr • offline video processing')
    parser.add_argument('sources', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, default=LOCAL / 'renders', help='Output directory')
    parser.add_argument('--blur', type=float, default=0, help='Blend amount, 0 = off, 1 = full')
    parser.add_argument('--fps', type=int, choices=[24, 30, 60], default=60, help='Motion output FPS')
    parser.add_argument('--vertical', action='store_true', help='Center crop to 1080x1920')
    captions = parser.add_mutually_exclusive_group()
    captions.add_argument('--auto', action='store_true', help='Transcribe locally and save an SRT')
    captions.add_argument('--sub', type=Path, help='Burn an SRT or ASS instead')
    parser.add_argument('--style', choices=['classic','highlight','pop'], default='highlight')
    parser.add_argument('--language', choices=['auto','id','en','mixed'], default='auto', help='Spoken language')
    parser.add_argument('--translate', choices=['id', 'en'], help='Translate --auto captions and keep the source SRT')
    parser.add_argument('--track', type=int, help='Speech track (1-based, defaults to output track)')
    parser.add_argument('--audio', type=int, default=1, help='Output audio track (1-based)')
    parser.add_argument('--srt-only', action='store_true')
    args = parser.parse_args(argv)
    start = time.monotonic()
    failed = 0
    for source in args.sources:
        try:
            srt = render(args, source)
        except (sp.CalledProcessError, OSError, ValueError, ImportError, RuntimeError) as exc:
            message = str(exc)
            if isinstance(exc, sp.CalledProcessError):
                tool = Path(exc.cmd[0]).name
                message = {'ffprobe.exe': 'Video tidak dapat dibaca. Periksa berkas atau pilih video lain.',
                           'ffmpeg.exe': 'Audio tidak dapat dibaca. Periksa track suara dan ruang kosong di disk.',
                           'whisper-cli.exe': 'Transkripsi gagal. Periksa memori dan instalasi python setup.py --ai.',
                           'python.exe': 'Deteksi jeda gagal. Coba Bahasa suara Deteksi atau periksa instalasi AI.'
                           }.get(tool, f'{tool} gagal ({exc.returncode}).')
            if len(args.sources) == 1:
                raise ValueError(message) from exc
            failed += 1
            print(f'Gagal: {source}: {message}', file=sys.stderr)
    if failed:
        raise ValueError(f'{failed}/{len(args.sources)} gagal. Hasil yang selesai tetap tersimpan.')
    print(f'Done in {time.monotonic() - start:.1f}s')
    return srt


def review():
    """Send the exact SRT path or failure to the desktop, without parsing CLI progress."""
    global cancel_file
    session = Path(os.environ['RENDR_SESSION'])
    cancel_file = Path(str(session) + '.cancel')
    try:
        result = str(main(['--auto', '--srt-only', *sys.argv[1:]]))
        status = 0
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:
        result = str(exc)
        status = 1
    finally:
        cancel_file = None
    if session.exists():
        Path(str(session) + '.review').write_text(result, encoding='utf-16-le')
    raise SystemExit(status)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Dibatalkan. Antrean dihentikan.', file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, ImportError) as exc:
        sys.exit(f'Error: {exc}')
