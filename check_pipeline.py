"""Offline sync check with a flash, a delayed audio track and a subtitle at 1 s."""
from array import array
from itertools import product
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
from unittest.mock import patch
import wave

from captions import align_pauses, phrases, validate_manual, write_captions
from rendr import FF, LIB, LOCAL, main, mixed_speech, native_dir, probe, review, save_outputs, transcribe


def check_captions(folder):
    # Overlapping starts, separate punctuation, a pause hidden inside word estimates and a zero-length word.
    items = [{'text': text, 'offsets': {'from': a, 'to': b}} for a, b, text in [
        (100, 450, 'Halo'), (450, 450, ','), (410, 700, 'Dr.'), (700, 1360, 'Ayu'),
        (1430, 1990, 'ayo'), (2100, 2100, 'kita'), (2100, 2550, 'mulai'), (2550, 2550, '!'),
        (2550, 2900, 'Sekarang.')]]
    align_pauses(items, 'lavfi.silence_start=1.0\nlavfi.silence_end=1.8\n')
    groups = list(phrases(items, 100))
    assert [(g[0][0], g[-1][1], ' '.join(w[2] for w in g)) for g in groups] == [
        (200, 1150, 'Halo, Dr. Ayu'), (1850, 2650, 'ayo kita mulai!'), (2650, 3000, 'Sekarang.')]
    words = [w for g in groups for w in g]
    assert all(b - a >= 10 for a, b, _ in words) and all(x[1] <= y[0] for x, y in zip(words, words[1:]))
    write_captions(folder, groups, 'highlight', False)
    assert '00:00:01,850 --> 00:00:02,650' in (folder / 'captions.srt').read_text('utf-8')
    events = [s.split(',')[1:3] for s in (folder / 'captions.ass').read_text('utf-8').splitlines() if s.startswith('Dialogue:')]
    assert len(events) == len(words) and all(a < b for a, b in events)
    assert all(x[1] <= y[0] for x, y in zip(events, events[1:]))
    frames = sp.check_output([*FF, '-f', 'lavfi', '-i', 'color=black:s=320x180:r=20:d=3.1',
                              '-vf', 'subtitles=captions.ass', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], cwd=folder)
    size = 320 * 180
    visible = [i for i in range(62) if max(frames[i*size:(i+1)*size]) > 150]
    assert visible == [*range(4, 23), *range(37, 60)], visible
    # Whisper can place a word entirely inside a pause, just before the next word.
    pair = [{'text': 'Buka', 'offsets': {'from': 1550, 'to': 1700}},
            {'text': 'pintu.', 'offsets': {'from': 1700, 'to': 2100}}]
    align_pauses(pair, 'lavfi.silence_start=0\nlavfi.silence_end=1.8\n')
    first, last = next(phrases(pair))
    assert first[0] == 1750 and first[0] < first[1] == last[0] < last[1] == 2100
    # The first two words of a new sentence precede a word spanning a long pause.
    cut = [{'text': text, 'offsets': {'from': a, 'to': b}} for a, b, text in [
        (100, 900, 'Selesai.'), (900, 1050, ''), (1050, 1150, 'Di'),
        (1100, 1350, 'sisi'), (1350, 4900, 'lain,')]]
    align_pauses(cut, '', [(100, 1400), (4500, 5000)])
    before, after = phrases(cut, 250, translating=True)
    assert before == [(350, 1150, 'Selesai.')] and ' '.join(w[2] for w in after) == 'Di sisi lain,'
    assert after[0][0] == 4700 and after[-1][1] == 5150 and after[0][1] == after[1][0] < after[2][0]
    assert cut[2]['offsets']['from'] == 1050
    cut[3]['text'] = 'sisi!'
    assert len(list(phrases(cut))) == 3  # A completed utterance belongs before the pause.
    line = 'Hello, welcome to the video editor.'
    speech = [{'text': w, 'offsets': {'from': i*300, 'to': i*300+300}} for i, w in enumerate(line.split())]
    assert len(list(phrases(speech))) == 1
    assert [' '.join(w[2] for w in g) for g in phrases(speech, portrait=True)] == [
        'Hello, welcome', 'to the video editor.']
    print('OK: word timing, punctuation, non-overlapping highlights, blank frames throughout pause.')


def check_mixed(folder):
    with wave.open(str(folder / 'speech.wav'), 'wb') as audio:
        audio.setparams((1, 2, 16000, 0, 'NONE', ''))
        audio.writeframes(bytes(4 * 32000))
    spans = [(250, 750), (1250, 1750), (2750, 3250)]

    def decode(cmd, cwd, **kwargs):
        assert cmd == ['-oj', '250.wav', '2750.wav']
        for name, length in [('250.wav', 24000), ('2750.wav', 8000)]:
            with wave.open(str(Path(cwd) / name)) as part:
                assert part.getnframes() == length
            word = {'text': 'Go!', 'offsets': {'from': 100, 'to': 600}}
            data = {'result': {'language': 'en'}, 'transcription': [word]}
            (Path(cwd) / (name + '.json')).write_text(json.dumps(data))

    with patch('rendr.run_speech', side_effect=decode):
        assert list(phrases(mixed_speech(folder, [], spans))) == [[(350, 850, 'Go!')], [(2850, 3250, 'Go!')]]
        assert not mixed_speech(folder, [], [])
    print('OK: mixed-language spans, original timestamps and repeated speech.')


def check_batch(folder, src):
    manual = folder / 'uji ü.srt'
    for bad in ['', '1\n00:00:00,100 --> 00:00:00,000\nTerbalik', '1\n00:00:00,000 --> 00:00:01,000\n',
                '1\n00:00:00,000 --> 00:00:00,500\nSatu\n2\n00:00:00,500 --> 00:00:01,000\nDua']:
        manual.write_text(bad, encoding='utf-8')
        try:
            validate_manual(manual)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed SRT accepted')
    manual.write_text('1\n00:00:00,000 --> 00:00:00,500\nBaris 1\nBaris 2\n', encoding='utf-8-sig')
    validate_manual(manual)
    silent = folder / 'tanpa audio.mp4'
    sp.run([*FF, '-i', src, '-an', '-c:v', 'copy', silent], check=True)
    broken = folder / 'rusak.mp4'
    broken.write_bytes(b'broken')
    out = folder / 'batch'
    out.mkdir()
    # A video player may load a private draft automatically if its stem matches a new MP4.
    draft = out / 'tanpa audio - Rendr.srt'
    draft.write_bytes(b'previous draft')
    result = sp.run([sys.executable, Path(__file__).with_name('rendr.py'), silent, broken, silent,
                     '--auto', '--out', out], capture_output=True)
    assert result.returncode == 1 and b'1/3 gagal' in result.stderr, result.stderr
    assert set(out.iterdir()) == {draft, out / 'tanpa audio - Rendr (2).mp4', out / 'tanpa audio - Rendr (3).mp4'}
    assert draft.read_bytes() == b'previous draft'
    for video in out.glob('*.mp4'):
        v, a, _ = probe(video)
        assert not a and v['nb_frames'] == '120'
    # Fail after the first move and ensure no orphaned SRT is visible.
    try:
        save_outputs(out, 'incomplete', {'srt': manual, 'mp4': folder / 'missing.mp4'})
    except FileNotFoundError:
        assert manual.is_file() and not list(out.glob('incomplete.*'))
    else:
        raise AssertionError('Published incomplete export')

    def growing_recording(source, video, audio, duration, tmp, subtitle, args):
        (tmp / 'render.mp4').write_bytes(b'outdated')
        with source.open('ab') as file:
            file.write(b'next packet')

    previous = set(out.iterdir())
    with patch('rendr.encode', side_effect=growing_recording):
        try:
            main([str(silent), '--out', str(out)])
        except ValueError as exc:
            assert 'Video berubah' in str(exc) and set(out.iterdir()) == previous
        else:
            raise AssertionError('Exported a changing recording')
    print('OK: invalid SRT, mixed batch, isolated drafts, rollback and changing input.')


def check_review(folder, src, session):
    # OBS-like second track: 500 ms late, 250 ms missing packets, tone after 500 ms of samples.
    multi = folder / 'game mic.mkv'
    sp.run([*FF, '-i', src, '-f', 'lavfi', '-i',
            'sine=frequency=920:sample_rate=16000:duration=0.1,adelay=500,apad=whole_dur=1.25',
            '-map', '0:v', '-map', '0:a:0', '-map', '1:a', '-c:v', 'copy', '-c:a', 'pcm_s16le',
            '-filter:a:1', r'asetpts=PTS+0.5/TB+gte(T\,0.25)*0.25/TB', multi], check=True)
    session.touch()
    existing = folder / f'{multi.stem} - Rendr.source.srt'
    existing.write_bytes(b'prior correction')
    old_video = folder / f'{multi.stem} - Rendr (2).mp4'
    old_video.write_bytes(b'previous video')
    before = set(folder.iterdir())
    words = [{'text': 'Draft.', 'offsets': {'from': 750, 'to': 850}}]
    argv = ['-c', str(multi), '--track', '2', '--out', str(folder)]
    with patch.dict(os.environ, RENDR_SESSION=str(session)), patch.object(sys, 'argv', argv), \
            patch('rendr.transcribe', return_value=(words, 'en')) as asr, patch('rendr.encode') as encoder:
        try:
            review()
        except SystemExit as exc:
            assert exc.code == 0
        encoder.assert_not_called()
        assert asr.call_args.args[1] == 2
    reply = Path(str(session) + '.review')
    draft = Path(reply.read_text('utf-16-le'))
    assert draft == folder / f'{multi.stem} - Rendr (3).srt' and old_video.read_bytes() == b'previous video'
    assert set(folder.iterdir()) - before == {draft, reply}
    assert existing.read_bytes() == b'prior correction'
    assert '00:00:01,250 --> 00:00:01,350\nDraft.' in draft.read_text('utf-8')
    if '--ai' in sys.argv:
        with tempfile.TemporaryDirectory(dir=folder) as work:
            assert not transcribe(multi, 2, 'en', Path(work), use_cache=False)[0]
            with wave.open(str(Path(work) / 'speech.wav')) as mic:
                pcm = array('h', mic.readframes(mic.getnframes()))
                onset = next(i for i, sample in enumerate(pcm) if abs(sample) > 1000) / mic.getframerate()
                assert abs(onset - 0.75) < 0.002, onset
        print('OK: delayed mic on track 2, packet gap preserved, no false dialogue.')
    return draft


def check_full_range(folder, session, env):
    src = folder / 'full.mp4'
    sp.run([*FF, '-f', 'lavfi', '-i', 'color=black:s=320x180:r=60:d=1,drawbox=y=0:h=40:color=white:t=fill[bg];'
            'color=white:s=32x24:r=60:d=1[box];[bg][box]overlay=x=4*n:y=52,scale=in_range=tv:out_range=pc',
            '-f', 'lavfi', '-i', 'sine=f=880:r=48000:d=0.1,adelay=500,apad=whole_dur=1',
            '-c:a', 'aac', '-c:v', 'libx264', '-color_range', 'pc',
            '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1', src], check=True)
    sub = folder / 'edges.srt'
    sub.write_text('1\n00:00:00,000 --> 00:00:00,200\nStart\n\n2\n00:00:00,800 --> 00:00:01,000\nEnd\n')
    session.write_text(f'manual\nen\nclassic\noriginal\n{sub}', encoding='utf-16-le', newline='')
    methods = ['svp', 'rife'] if '--rife' in sys.argv else ['svp']
    encoders = ['libx264', 'h264_nvenc'] if '--nvenc' in sys.argv else ['libx264']
    for method, encoder in product(methods, encoders):
        result = folder / f'{method}-{encoder}.mp4'
        preset = result.with_suffix('.cfg')
        preset.write_text(f'interpolate: true\ninterpolated fps: 120\ninterpolation method: {method}\n'
                          'gpu decoding: false\ngpu interpolation: false\ndeduplicate: false\n'
                          f'encode preset: h264\ngpu encoding: {str(encoder == "h264_nvenc").lower()}\n')
        start = time.perf_counter()
        sp.run([native_dir(LIB.parent) / 'blur-cli.exe', '-i', src, '-o', result, '-c', preset], env=env, check=True)
        elapsed = time.perf_counter() - start
        v, audio, _ = probe(result)
        actual = v.get('tags', {}).get('encoder', '')
        assert actual.endswith(encoder), (encoder, actual)
        assert f'interpolation method: {method}\n' in preset.read_text()
        assert v['color_range'] == 'pc' and v['color_space'] == v['color_primaries'] == v['color_transfer'] == 'bt709'
        frames = sp.check_output([*FF, '-i', result, '-an', '-vf', 'extractplanes=y', '-f', 'rawvideo', '-'])
        size, count = 320 * 180, 60 if method == 'rife' else 59
        assert len(frames) == size * count and v['avg_frame_rate'] == '60/1'
        assert frames[0] >= 250 and frames[size//2] <= 5
        # The moving white box must advance and blend at its leading edge.
        row = 30 * size + 64 * 320
        assert frames[row+60] < 10 and frames[row+140] > 245 and any(20 < y < 235 for y in frames[row+150:row+162])
        visible = [i for i in range(count) if max(frames[i*size+size//2:(i+1)*size]) > 180]
        assert visible == [*range(12), *range(48, count)], visible
        pcm = sp.check_output([*FF, '-i', result, '-vn', '-f', 's16le', '-'])
        onset = next(i for i, sample in enumerate(array('h', pcm)) if abs(sample) > 1000) / int(audio[0]['sample_rate'])
        assert abs(onset - 0.5) < 1/60, onset
        print(f'OK: {method} + {encoder}, {count} frames, full-range BT.709, motion, subtitles, '
              f'audio {onset:.4f}s, wall {elapsed:.2f}s.')


def check(folder):
    check_captions(folder)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        check_mixed(Path(tmp))
    src = folder / 'uji gerak.mp4'
    sub = folder / 'uji.srt'
    sub.write_text('1\n00:00:01,000 --> 00:00:01,500\nRendr\n', encoding='utf-8')
    sp.run([*FF, '-f', 'lavfi', '-i', 'color=black:s=320x180:r=120:d=2,'
            "drawbox=y=0:h=48:color=white:t=fill:enable='gte(t,1)'",
            '-itsoffset', '0.25', '-f', 'lavfi', '-i',
            'sine=frequency=880:sample_rate=48000:duration=0.1,adelay=750,apad=whole_dur=1.75',
            '-c:v', 'libx264', '-c:a', 'aac', src], check=True)
    target = folder / 'uji gerak - Rendr.mp4'
    target.write_bytes(b'existing')
    sp.run([sys.executable, Path(__file__).with_name('rendr.py'), src, '--blur', '1',
            '--sub', sub, '--out', folder], check=True)
    assert target.read_bytes() == b'existing'
    out = folder / 'uji gerak - Rendr (2).mp4'
    video, audio, _ = probe(out)
    assert video['nb_frames'] == '120' and float(video['duration']) == 2
    assert abs(float(audio[0]['start_time']) - float(probe(src)[1][0]['start_time'])) < 0.001
    frames = sp.check_output([*FF, '-i', out, '-an', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    size = 320 * 180
    before, after = frames[59*size:60*size], frames[60*size:61*size]
    assert max(before) < 20 and 145 < after[3200] < 195, 'Expected a 2/3 white blend at 1s'
    assert max(after[size//2:]) > 200, 'Missing burned subtitle at 1s'
    pcm = sp.check_output([*FF, '-i', out, '-vn', '-af', 'aresample=first_pts=0', '-f', 's16le', '-'])
    onset = next(i for i, sample in enumerate(array('h', pcm)) if abs(sample) > 1000) / 48000
    assert abs(onset - 1) < 1/60, onset
    print(f'OK: flash and text at 1.000 s, audio at {onset:.4f} s, existing file preserved.')
    check_batch(folder, out)

    # Exercise the exact Blur script and subtitle session used by the desktop.
    session = folder / 'subtitle.cfg'
    sub = check_review(folder, out, session)
    folder = native_dir(folder)
    session = folder / session.name
    sub.write_text('1\n00:00:00,300 --> 00:00:00,800\nManual\n', encoding='utf-8')
    session.write_text(f'manual\nen\nclassic\noriginal\n{sub}', encoding='utf-16-le', newline='')
    config = folder / 'settings/blur'
    config.mkdir(parents=True)
    (config / 'blur.cfg').write_text('check for updates: false\nrife gpu number: 0\n' +
                                     ('gpu type (nvidia/amd/intel): nvidia\n' if '--nvenc' in sys.argv else ''))
    (config / '.blur-config.cfg').write_text('interpolate: true\ninterpolated fps: 240\n'
                                             'gpu decoding: false\ngpu interpolation: false\ndeduplicate: false\n')
    result = folder / 'blur.mp4'
    env = dict(os.environ, APPDATA=str(config.parent), TEMP=str(folder), TMP=str(folder), RENDR_SESSION=str(session))
    sp.run([native_dir(LIB.parent) / 'blur-cli.exe', '-i', out, '-o', result], env=env, check=True)
    v, audio, _ = probe(result)
    assert v['avg_frame_rate'] == '60/1' and audio and abs(float(v['duration']) - 2) <= 0.017
    frame = sp.check_output([*FF, '-ss', '0.5', '-i', result, '-frames:v', '1', '-an', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    assert max(frame[size//2:]) > 180, 'Manual subtitle missing in the Blur pipeline'
    print('OK: SRT-only review, edited Manual subtitle, Blur 60 -> 240 -> 60 fps, audio.')
    check_full_range(folder, session, env)

    if '--ai' in sys.argv:
        assert not transcribe(src, 1, 'id', folder, use_cache=False)[0], 'Unexpected dialogue over a tone and silence'
        noise = folder / 'noise.wav'
        sp.run([*FF, '-f', 'lavfi', '-i', 'anoisesrc=color=pink:duration=30:sample_rate=16000:amplitude=0.06:seed=154',
                '-f', 'lavfi', '-i', 'sine=f=830:d=0.14:sample_rate=16000,adelay=2500,apad=whole_dur=5,aloop=loop=5:size=80000',
                '-filter_complex', 'amix=inputs=2:duration=first', '-ar', '16000', '-ac', '1', noise], check=True)
        with tempfile.TemporaryDirectory(dir=folder) as work:
            assert not transcribe(noise, 1, 'id', Path(work), use_cache=False)[0], 'Unexpected dialogue over noise'
        with tempfile.TemporaryDirectory(dir=folder) as work:
            assert not transcribe(noise, 1, 'mixed', Path(work), use_cache=False)[0], 'Mixed speech over noise'
        print('OK: no automatic captions for silence, tones or 30s of noise.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
        check(Path(folder))
