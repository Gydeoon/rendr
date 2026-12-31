"""Build editable SRT and burn-in ASS from whisper.cpp word offsets (milliseconds)."""
from bisect import bisect_right
import re


def validate_manual(path):
    """Return source-time spans in milliseconds for SRT; ASS timing stays with libass."""
    ext = path.suffix.lower()
    if ext not in ('.srt', '.ass') or not path.is_file():
        raise ValueError('Manual: pilih berkas SRT atau ASS yang tersedia.')
    if ext == '.ass':
        if not path.stat().st_size:
            raise ValueError('Berkas ASS kosong.')
        return
    try:
        text = path.read_text('utf-8-sig').strip()
    except UnicodeDecodeError as exc:
        raise ValueError('Simpan SRT sebagai UTF-8.') from exc
    stamp = r'(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})'
    spans = []
    for n, block in enumerate(re.split(r'\n[ \t]*\n+', text), 1):
        lines = block.strip().splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        match = lines and re.fullmatch(stamp + r'\s*-->\s*' + stamp + r'(?:\s+X1:.*)?', lines[0].strip())
        if not match or len(lines) < 2 or any(re.match(r'\s*\d+:.*-->', line) for line in lines[1:]) or '\0' in block:
            raise ValueError(f'SRT bagian {n}: periksa waktu, teks dan baris kosong antarbagian.')
        h, m, s, ms, h2, m2, s2, ms2 = map(int, match.groups())
        start = ((h * 60 + m) * 60 + s) * 1000 + ms
        end = ((h2 * 60 + m2) * 60 + s2) * 1000 + ms2
        if start >= end:
            raise ValueError(f'SRT bagian {n}: waktu akhir harus sesudah awal.')
        spans.append((start, end))
    return spans


def speech_intervals(vad_log):
    return [(round(float(a)*1000), round(float(b)*1000)) for a, b in
            re.findall(r'vad_segment_info: orig_start: ([\d.]+), orig_end: ([\d.]+)', vad_log)]


def align_pauses(items, metadata, speech=()):
    """Keep raw Whisper offsets; clip word estimates spanning a quiet interval to its nearer side."""
    intervals = []
    for edge, value in re.findall(r'lavfi.silence_(start|end)=([\d.e+-]+)', metadata):
        ms = round(float(value) * 1000)
        if edge == 'start':
            intervals.append([ms, float('inf')])  # No silence_end metadata for trailing silence.
        elif intervals:
            intervals[-1][1] = ms
    # Background noise can hide long gaps from FFmpeg. Use Silero's original (not compressed) clock.
    intervals.extend([a[1], b[0]] for a, b in zip(speech, speech[1:]) if b[0] - a[1] >= 1000)
    pauses = []
    for start, end in sorted(intervals):
        if pauses and start - pauses[-1][1] < 100:
            pauses[-1][1] = max(pauses[-1][1], end)
        else:
            pauses.append([start, end])
    if not pauses or pauses == [[0, float('inf')]]:
        return
    centers = [(a + b) / 2 for a, b in pauses]
    if pauses[0][0] == 0:
        centers[0] = -1  # Leading silence only has speech on the right.
    for index, item in enumerate(items):
        start, end = item['offsets']['from'], item['offsets']['to']
        i = bisect_right(centers, (start + end) / 2)
        # Whisper sometimes puts the first short word of a new sentence just before a VAD cut.
        if i and start <= pauses[i-1][0] and end >= pauses[i-1][1] and index >= 2:
            previous = items[index-1]
            onset = previous['offsets']['from']
            if (0 <= pauses[i-1][0] - onset <= 400 and previous['text'].strip()
                    and sentence_end(items[index-2]['text'].strip())):
                # Retain the shared speech interval rather than claiming a precise new onset.
                previous['speech_offsets'] = item['speech_offsets'] = {'from': pauses[i-1][1], 'to': end}
                continue
        low = pauses[i-1][1] - 50 if i else 0
        high = pauses[i][0] + 50 if i < len(pauses) else float('inf')
        if start < low or end > high:
            # Avoid a one-frame flash when Whisper put the entire word inside the pause.
            if start < low:
                start, end = low, max(end, low + 250)
            if end > high:
                start, end = max(low, min(start, high - 120)), high
            item['speech_offsets'] = {'from': start, 'to': end}


def timed_words(items, offset=0):
    words = []
    prefix = None
    for item in items:
        text = ' '.join(item['text'].split())
        if not text:
            # A blank Whisper segment can strand a short sentence opening before a VAD gap.
            prefix = len(words) if words and sentence_end(words[-1][2]) else None
            continue
        times = item.get('speech_offsets', item['offsets'])
        start = max(0, times['from'] + offset)
        end = times['to'] + offset
        if prefix is not None and prefix < len(words):
            raw = item['offsets']['from']
            count = len(words) - prefix
            if count > 2 or raw + offset - words[prefix-1][1] > 500 or sentence_end(words[-1][2]):
                prefix = None
            elif times['from'] - raw >= 1000 and end - start >= 10 * (count + 1):
                step = (end - start) // (count + 1)
                for i in range(prefix, len(words)):
                    words[i] = start, start + step, words[i][2]
                    start += step
                prefix = None
        if words and re.fullmatch(r'[.,!?;:…%)\]”’]+', text):
            a, b, prev = words[-1]
            words[-1] = a, b, prev + text
            continue
        if end <= start:
            start = max(0, start - 120, (words[-1][0] + start) // 2 if words else 0)
        if words:
            a, b, prev = words[-1]
            if start < a + 10:
                # Share a coincident onset if both highlights can last at least one ASS tick.
                if end < a + 20:
                    words[-1] = a, max(b, end), prev + ' ' + text
                    continue
                start = (a + end) // 2
                b = start
            words[-1] = a, min(b, start), prev
        words.append((start, max(start + 10, end), text))
    return words


def sentence_end(text):
    text = text.rstrip('”’"\')]}')
    if text.casefold() in {'dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'e.g.', 'i.e.'} or re.fullmatch(r'(?:[A-Z]\.)+', text):
        return False
    return text.endswith(('.', '!', '?', '…'))


def phrases(items, offset=0, portrait=False, *, translating=False):
    # Give the translator a whole sentence or clause, independent of the display layout.
    limits = (90, 16, 8000) if translating else (30 if portrait else 42, 7, 4000)
    group = []
    for word in timed_words(items, offset):
        if group and (word[0] - group[-1][1] >= 350 or sentence_end(group[-1][2])):
            yield from split_phrase(group, *limits)
            group = []
        group.append(word)
    if group:
        yield from split_phrase(group, *limits)


def split_phrase(words, limit, max_words, max_ms):
    first = 0
    while first < len(words):
        stop = first + 1
        length = len(words[first][2])
        while stop < len(words) and stop - first < max_words:
            length += 1 + len(words[stop][2])
            duration_limit = max_ms + (250 if stop == len(words) - 1 else 0)
            if length > limit or words[stop][1] - words[first][0] > duration_limit:
                break
            stop += 1
        if stop < len(words) and stop - first >= 3:
            if stop == len(words) - 1:
                stop -= 1
            for pos in range(stop, first + 1, -1):
                prev, following = words[pos-1][2], words[pos][2]
                if prev.endswith((',', ';', ':')) or (prev.islower() and following.istitle()) or following.casefold() in {
                        'dan', 'tapi', 'karena', 'dengan', 'untuk', 'and', 'but', 'because', 'with', 'before'}:
                    stop = pos
                    break
            while stop > first + 2 and words[stop-1][2].casefold() in {
                    'di', 'ke', 'dari', 'yang', 'dalam', 'sejak', 'dan', 'untuk', 'dengan',
                    'a', 'an', 'the', 'to', 'of', 'in', 'and', 'with', 'for'}:
                stop -= 1
        yield words[first:stop]
        first = stop


def timestamp(ms, ass=False):
    seconds, rest = divmod(ms, 1000)
    minutes, sec = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    if ass:
        return f'{hour}:{minute:02}:{sec:02}.{rest // 10:02}'
    return f'{hour:02}:{minute:02}:{sec:02},{rest:03}'


def write_srt(path, groups, lines, scale=1):
    with path.open('w', encoding='utf-8') as srt:
        for i, (words, line) in enumerate(zip(groups, lines, strict=True), 1):
            start = round(words[0][0] * scale)
            end = max(start + 1, round(words[-1][1] * scale))
            srt.write(f'{i}\n{timestamp(start)} --> {timestamp(end)}\n{line}\n\n')


def write_captions(folder, groups, style, portrait, translations=None, *, srt_only=False, srt_scale=1):
    lines = [' '.join(w[2] for w in g) for g in groups]
    if translations is not None:
        write_srt(folder / 'source.srt', groups, lines, srt_scale)
        lines = translations
        if style == 'highlight':
            style = 'classic'  # Only the source has word timings.
    write_srt(folder / 'captions.srt', groups, lines, srt_scale)
    if srt_only:
        return
    width, height, size = (720, 1280, 54) if portrait else (1280, 720, 48)
    header = f'''[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Segoe UI,{size},&H00FFFFFF,&H00FFFFFF,&H00101010,&H70000000,-1,0,0,0,100,100,0,0,1,3,1,2,48,48,{height // 8},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    with (folder / 'captions.ass').open('w', encoding='utf-8') as ass:
        ass.write(header)
        for i, words in enumerate(groups):
            start, end = words[0][0], words[-1][1]
            parts = [w[2] for w in words] if style == 'highlight' else [lines[i]]
            text = [re.sub(r'[{}\\]', '', part) for part in parts]
            for j in range(len(words) if style == 'highlight' else 1):
                a, b, line = start, end, text.copy()
                if style == 'highlight':
                    a = words[j][0]
                    if j + 1 < len(words):
                        b = words[j+1][0]
                    line[j] = r'{\c&H45FAB9&}' + line[j] + r'{\r}'
                if style == 'pop':
                    line[0] = r'{\fscx85\fscy85\t(0,110,\fscx100\fscy100)}' + line[0]
                if b > a:
                    ass.write(f'Dialogue: 0,{timestamp(a, True)},{timestamp(b, True)},Main,,0,0,0,,{" ".join(line)}\n')
