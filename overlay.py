"""Optional final VapourSynth stage for the private copy of Blur v2.45."""
from bisect import bisect_right
from fractions import Fraction
from math import ceil
from pathlib import Path
import tempfile

from captions import validate_manual
from rendr import (LOCAL, NO_AUDIO, NO_SPEECH, READY, auto_captions, check_source, probe, save_outputs,
                   source_id, speech_offset, subtitle_stage)


def burn(video, path, spans=None):
    # SubText R5 uses 1 for full range; VapourSynth R70's _ColorRange uses 0.
    full = video.get_frame(0).props.get('_ColorRange') == 0
    composed = video.sub.TextFile(file=str(path), range=int(full))
    if not spans:
        return composed

    # Skip full-frame alpha blending in gaps. Leave centisecond rounding to libass.
    edges = []
    rate = video.fps / 1000
    for start, end in sorted(spans):
        first = int(max(0, start - 10) * rate)
        stop = ceil((end + 10) * rate)
        if edges and first <= edges[-1]:
            edges[-1] = max(edges[-1], stop)
        else:
            edges.extend((first, stop))
    if len(edges) == 2 and edges[0] == 0 and edges[1] >= video.num_frames:
        return composed
    return video.std.FrameEval(lambda n: composed if bisect_right(edges, n) % 2 else video,
                               clip_src=[video, composed])


def apply(video, src, settings, session, rendering):
    # Config previews use Blur's sample clip, not the render source or its layout.
    if not rendering:
        return video
    mode, language, style, layout, filename = session.read_text('utf-16-le').split('\n', 4)
    filename, _, target = filename.partition('\n')
    target, has_track, track_number = target.partition('\n')
    if layout == 'vertical':
        width, height = video.width, video.height
        scale = min(width / 9, height / 16)
        video = video.resize.Bicubic(width=1080, height=1920, src_width=9 * scale, src_height=16 * scale,
                                     src_left=(width - 9 * scale) / 2, src_top=(height - 16 * scale) / 2)
        video = video.std.SetFrameProps(_SARNum=1, _SARDen=1)
    if mode == 'off':
        return video
    if mode == 'auto':
        before = source_id(src)
        _, tracks, info = probe(src)
        track = int(track_number) if has_track else 1
        if not tracks and track == 1:
            subtitle_stage(NO_AUDIO)
            print('Video tanpa audio. Render tanpa subtitle.')
            return video
        offset = speech_offset(tracks, info, track)

    import vapoursynth as vs
    vs.core.std.LoadPlugin(path=str(LOCAL / 'SubText.dll'))
    fps = video.fps
    if settings['timescale']:
        # Index subtitles by source time, then restore the exact output frame rate.
        rate = fps * Fraction(str(settings['input_timescale'])) / Fraction(str(settings['output_timescale']))
        rate = rate.limit_denominator(100000)
        video = video.std.AssumeFPS(fpsnum=rate.numerator, fpsden=rate.denominator)
    if mode == 'manual':
        sub = Path(filename)
        video = burn(video, sub, validate_manual(sub))
    elif mode == 'auto':
        with tempfile.TemporaryDirectory(dir=LOCAL / 'work') as folder:
            tmp = Path(folder)
            # The ASS is indexed at source time; external SRTs play beside the retimed output.
            spans = []
            outputs = auto_captions(src, track, language, target, tmp, offset, style, video.height > video.width,
                                    srt_scale=video.fps / fps, spans=spans)
            if outputs:
                video = burn(video, tmp / 'captions.ass', spans)
                check_source(src, before)
                save_outputs(LOCAL / 'renders', src.stem + ' - blur', outputs)
            subtitle_stage(READY if outputs else NO_SPEECH)
    else:
        raise ValueError('Unknown subtitle mode.')
    if settings['timescale']:
        video = video.std.AssumeFPS(fpsnum=fps.numerator, fpsden=fps.denominator)
    return video
