"""Offline translation checks; --fleurs adds a bilingual text benchmark (no audio or ASR)."""
import argparse
from collections import Counter
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from translation import sentences, translate


def chrf(references, outputs):
    """Corpus chrF2, character orders 1–6, case-sensitive, ignoring whitespace."""
    def grams(text, n):
        text = ''.join(text.split())
        return Counter(text[i:i+n] for i in range(len(text) - n + 1))

    precision = recall = orders = 0
    for n in range(1, 7):
        matches = expected = predicted = 0
        for reference, output in zip(references, outputs, strict=True):
            ref, hyp = grams(reference, n), grams(output, n)
            matches += (ref & hyp).total()
            expected += ref.total()
            predicted += hyp.total()
        if expected and predicted:
            precision += matches / predicted
            recall += matches / expected
            orders += 1
    return 500 * precision * recall / (orders * (4 * precision + recall)) if precision else 0


def references(split):
    from check_asr import indonesian_text, sample

    def by_id(path):
        rows = (line.split('\t') for line in path.read_text('utf-8').splitlines())
        return {int(row[0]): row[2] for row in rows}

    digest = {'dev': '9d57ee7e91e9d4c92edb39f6bbea668ef8dc2a3ff96eb510d5580b2ad05d17ec',
              'test': '74c046239374deeb60fa63f258f907388093a32bcaa3140965f70ef05c79f7ca'}
    en = by_id(sample(f'fleurs-en-{split}.tsv', f'en_us/{split}.tsv', digest[split]))
    idn = by_id(indonesian_text(split))
    ids = sorted(en.keys() & idn.keys())
    assert len(ids) == {'dev': 147, 'test': 328}[split]
    return [en[i] for i in ids], [idn[i] for i in ids]


def benchmark(split):
    en, idn = references(split)
    for source, target, texts, refs in [('en', 'id', en, idn), ('id', 'en', idn, en)]:
        start = time.perf_counter()
        outputs = translate(texts, source, target)
        elapsed = time.perf_counter() - start
        print(f'FLEURS {split} {source}->{target}: {len(outputs)} texts, chrF2 {chrf(refs, outputs):.2f}, {elapsed:.2f}s', flush=True)


def check_timing():
    import rendr
    from captions import align_pauses
    items = [{'text': text, 'offsets': {'from': a, 'to': b}} for a, b, text in [
        (100, 500, 'Tunggu.'), (500, 700, 'Di'), (700, 3400, 'sini'), (3400, 3800, 'saja.')]]
    align_pauses(items, '', [(100, 750), (3000, 3800)])
    with tempfile.TemporaryDirectory(dir=rendr.LOCAL) as work, patch.object(rendr, 'LOCAL', Path(work)), \
            patch.object(rendr, 'transcribe', return_value=(items, 'id')):
        tmp = Path(work)
        with patch('translation.translate', return_value=['Wait.', 'Right here.']) as engine, \
                patch.object(rendr, 'subtitle_stage') as stage:
            for vertical, offset in [(False, 0), (True, 0.25)]:
                outputs = rendr.auto_captions(None, 1, 'auto', 'en', tmp, offset, 'highlight', vertical)
            engine.assert_called_once_with(['Tunggu.', 'Di sini saja.'], 'id', 'en')
            assert [event.args[0] for event in stage.call_args_list] == [rendr.TRANSLATE, rendr.WRITE_SRT, rendr.WRITE_SRT]
            engine.return_value = ['Tunggu.', 'Di sini saja.']
            assert rendr.translated_lines(['Wait.', 'Right here.'], 'en', 'id') == engine.return_value
            assert engine.call_count == 2
        source = outputs['source.srt'].read_text('utf-8').splitlines()
        target = outputs['srt'].read_text('utf-8').splitlines()
        assert source[1::4] == target[1::4] == ['00:00:00,350 --> 00:00:00,750', '00:00:03,250 --> 00:00:04,050']
        assert source[2::4] == ['Tunggu.', 'Di sini saja.'] and target[2::4] == ['Wait.', 'Right here.']
        ass = (tmp / 'captions.ass').read_text('utf-8')
        assert ass.count('Dialogue:') == 2 and 'Right here.' in ass and r'{\c' not in ass
        spans = []
        scaled = rendr.auto_captions(None, 1, 'auto', 'en', tmp, 0.25, 'highlight', True, srt_scale=2, spans=spans)
        assert spans == [(350, 750), (3250, 4050)]
        for path in scaled.values():
            assert path.read_text('utf-8').splitlines()[1::4] == ['00:00:00,700 --> 00:00:01,500',
                                                                  '00:00:06,500 --> 00:00:08,100']
        assert (tmp / 'captions.ass').read_text('utf-8') == ass
        outputs = rendr.auto_captions(None, 1, 'auto', 'id', tmp, 0, 'highlight', False)
        assert list(outputs) == ['srt'] and r'{\c' in (tmp / 'captions.ass').read_text('utf-8')
        mixed = [{'text': text, 'language': lang, 'offsets': {'from': i*1500, 'to': i*1500+500}}
                 for i, (lang, text) in enumerate([('en', 'Go!'), ('id', 'Ayo!'), ('en', 'Go!')])]
        (tmp / 'captions.ass').unlink()
        with patch.object(rendr, 'transcribe', return_value=(mixed, 'mixed')), \
                patch('translation.translate', return_value=['Maju!']) as translate_en:
            outputs = rendr.auto_captions(None, 1, 'mixed', 'id', tmp, 0.25, 'classic', False, srt_only=True)
            translate_en.assert_called_once_with(['Go!'], 'en', 'id')
            assert not (tmp / 'captions.ass').exists()
            source = outputs['source.srt'].read_text('utf-8').splitlines()
            target = outputs['srt'].read_text('utf-8').splitlines()
            assert source[2::4] == ['Go!', 'Ayo!', 'Go!'] and target[2::4] == ['Maju!', 'Ayo!', 'Maju!']
            assert source[1::4] == target[1::4] and target[1].startswith('00:00:00,250')
    print('OK: source and translation aligned, no word highlights on translation, cache reused across layouts.')


def check():
    check_timing()
    assert chrf(['abc def'], ['abcdef']) == 100 and chrf(['abc', 'xyz'], ['xyz', 'abc']) == 0
    assert list(sentences('Dr. Lee works at the U.N. office. Ready?')) == ['Dr. Lee works at the U.N. office.', 'Ready?']
    assert translate([], 'id', 'en') == []
    assert translate(['Halo'], 'id', 'id') == ['Halo']
    try:
        translate(['Hello'], 'auto', 'id')
    except ValueError:
        pass
    else:
        raise AssertionError('Source language must be resolved before translation')
    for source, target, lines, keywords in [
        ('en', 'id', ['Don’t shoot! That’s my teammate.', 'We need 25 more seconds.',
                      'Press the red button to start recording.', 'Wait for 3–5 minutes.',
                      'We walked 80 km (50 mi) in two days.'],
         [('jangan', 'tembak', 'tim'), ('25', 'detik'), ('tombol', 'merah', 'rekam'), ('3-5', 'menit'), ('80 km', '50 mil')]),
        ('id', 'en', ['Jangan matikan komputer.', 'Belok kanan setelah jembatan.', 'Kita butuh 25 detik lagi.',
                      'Tunggu 3–5 menit.', 'Kami berjalan sejauh 80 km (50 mil) selama dua hari.'],
         [("n't", 'off', 'computer'), ('right', 'after', 'bridge'), ('25', 'seconds'), ('3-5', 'minutes'), ('80 km', '50 miles')])]:
        inputs = [lines[0], '🎮', '  ', '12:35', *lines[1:]]
        original = inputs.copy()
        outputs = translate(inputs, source, target)
        assert original == inputs and outputs[1:4] == inputs[1:4]
        for text, result, required in zip(lines, [outputs[0], *outputs[4:]], keywords, strict=True):
            assert all(word in result.casefold() for word in required), (text, result)
            print(f'{text} -> {result}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fleurs', nargs='?', const='dev', choices=['dev', 'test'], help='Compare 147 dev or 328 test pairs')
    args = parser.parse_args()
    check()
    if args.fleurs:
        benchmark(args.fleurs)
