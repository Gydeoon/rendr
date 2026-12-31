"""Offline OPUS-MT text translation, independent of the speech recognizer."""
from pathlib import Path
import re
import sys

from captions import sentence_end

LOCAL = Path(__file__).resolve().parent / '.local'
CACHE_VERSION = 'opus-4b29d6d-ff748a8-ct2-4.9.5-int8-beam4-v2'


def sentences(text):
    # OPUS can stop after the first sentence when given multiple sentences at once.
    words = []
    for word in text.split():
        words.append(word)
        if sentence_end(word) or len(words) >= 80:
            yield ' '.join(words)
            words = []
    if words:
        yield ' '.join(words)


def model_text(text, source):
    # OPUS can fuse digits across a Unicode dash or drop a parenthesized distance.
    text = re.sub(r'(?<=\d)[–—](?=\d)', '-', text)
    distance = r'\d+(?:[.,]\d+)? (?:km|kilomet(?:er|re)s?|mi|mil|miles?)'
    pair = r'\1 or \2' if source == 'en' else r'\1 / \2'
    return re.sub(fr'\b({distance}) \(({distance})\)', pair, text, flags=re.I)


def translate(texts, source, target):
    """Return one string per input, in source order. Pass the resolved source language."""
    if source not in ('en', 'id') or target not in ('en', 'id'):
        raise ValueError('Translation requires English (en) or Indonesian (id).')
    if isinstance(texts, str):
        raise TypeError('Expected a sequence of subtitle texts.')
    texts = list(texts)
    if source == target or not texts:
        return texts
    parts = [list(sentences(text)) for text in texts]
    # Feeding symbols alone to OPUS can produce unrelated dialogue.
    pending = [(i, j) for i, row in enumerate(parts) for j, text in enumerate(row) if any(c.isalpha() for c in text)]
    if not pending:
        return texts

    runtime = LOCAL / 'translate'
    model = LOCAL / 'models' / f'opus-{source}-{target}'
    if not runtime.is_dir() or not (model / 'model.bin').is_file():
        raise ValueError('Run python setup.py --translate first.')
    sys.path.insert(0, str(runtime))
    try:
        import ctranslate2
        import sentencepiece
    finally:
        sys.path.remove(str(runtime))
    encoder = sentencepiece.SentencePieceProcessor(model_proto=(model / 'source.spm').read_bytes())
    decoder = sentencepiece.SentencePieceProcessor(model_proto=(model / 'target.spm').read_bytes())
    # This conversion has add_source_eos=false; Marian expects one explicit end token.
    tokens = [encoder.encode(model_text(parts[i][j], source), out_type=str) + ['</s>'] for i, j in pending]
    if any(len(row) > 512 for row in tokens):
        raise ValueError('Subtitle exceeds the OPUS input limit. Split the text before translating.')
    engine = ctranslate2.Translator(str(model), device='cpu', compute_type='int8', intra_threads=3)
    results = engine.translate_batch(tokens, beam_size=4, max_batch_size=8, max_decoding_length=512,
                                     replace_unknowns=True, return_end_token=True)
    for (i, j), result in zip(pending, results, strict=True):
        output = result.hypotheses[0]
        if not output or output[-1] != '</s>':
            raise ValueError(f'Incomplete translation at subtitle {i+1}. Split the text and retry.')
        translated = decoder.decode(output[:-1]).strip()
        if not translated:
            raise ValueError(f'Empty translation at subtitle {i+1}. Check the source text.')
        parts[i][j] = translated
    for i in {i for i, _ in pending}:
        texts[i] = ' '.join(parts[i])
    return texts
