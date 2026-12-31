"""Isolated CPU Silero pass for mixed speech, using the pinned whisper.cpp 1.8.7 ABI."""
import ctypes as c
import json
from pathlib import Path
import subprocess as sp
import sys
import wave


class Context(c.Structure):
    _fields_ = [('threads', c.c_int), ('gpu', c.c_bool), ('device', c.c_int)]


class Params(c.Structure):
    _fields_ = [('threshold', c.c_float), ('speech', c.c_int), ('silence', c.c_int),
                ('max_seconds', c.c_float), ('pad', c.c_int), ('overlap', c.c_float)]


def detect(model, ffmpeg):
    lib = c.CDLL(str(Path(model).parents[1] / 'whisper.dll'))
    lib.whisper_version.restype = c.c_char_p
    if lib.whisper_version() != b'1.8.7':
        raise RuntimeError('Unexpected whisper.cpp version')
    lib.whisper_vad_default_params.restype = Params
    lib.whisper_vad_init_from_file_with_params.restype = c.c_void_p
    lib.whisper_vad_segments_from_samples.restype = c.c_void_p
    lib.whisper_vad_segments_get_segment_t0.restype = c.c_float
    lib.whisper_vad_segments_get_segment_t1.restype = c.c_float
    params = lib.whisper_vad_default_params()
    # The standalone v1.8.7 VAD CLI mistakenly sets min speech for both duration flags.
    params.silence, params.pad = 500, 200
    with wave.open('speech.wav', 'rb') as audio:
        n = audio.getnframes()
    if not n:
        return []
    data = (c.c_float * n)()
    with sp.Popen([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', 'speech.wav', '-f', 'f32le', '-'],
                  stdout=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as proc:
        if proc.stdout.readinto(data) != 4*n or proc.stdout.read() or proc.wait():
            raise ValueError('Incomplete audio for Silero')
    ctx = c.c_void_p(lib.whisper_vad_init_from_file_with_params(model.encode(), Context(4, False, 0)))
    if not ctx:
        raise RuntimeError('Cannot load Silero')
    try:
        spans = c.c_void_p(lib.whisper_vad_segments_from_samples(ctx, params, data, n))
        if not spans:
            raise RuntimeError('Silero failed')
        try:
            return [(round(lib.whisper_vad_segments_get_segment_t0(spans, i) * 10),
                     round(lib.whisper_vad_segments_get_segment_t1(spans, i) * 10))
                    for i in range(lib.whisper_vad_segments_n_segments(spans))]
        finally:
            lib.whisper_vad_free_segments(spans)
    finally:
        lib.whisper_vad_free(ctx)


if __name__ == '__main__':
    print(json.dumps(detect(*sys.argv[1:])))
