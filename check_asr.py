"""Measure Indonesian ASR on FLEURS dev (groups 0–2) or test (group 3)."""
import argparse
import hashlib
from itertools import islice
import json
from pathlib import Path
import re
import subprocess as sp
import tarfile
import tempfile
import time
import wave

from rendr import FF, LOCAL, transcribe
from captions import phrases

BASE = 'https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/'
DATA = LOCAL / 'check'
GROUPS = (('dev', 0, 8), ('dev', 8, 16), ('dev', 16, 21), ('test', 0, 19))


def sample(name, remote, digest):
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / name
    part = path if path.exists() else DATA / (name + '.part')
    if part != path:
        sp.run(['curl.exe', '-fLsS', '--retry', '2', '--range', '0-12582911', '--max-filesize', '12582912',
                '-o', part.name, BASE + remote], cwd=part.parent, check=True)
    with part.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != digest:
            raise ValueError(f'Unexpected FLEURS sample: {part}')
    if part != path:
        part.rename(path)
    return path


def indonesian_dev():
    return sample('fleurs-dev.tsv', 'id_id/dev.tsv', '8377bf6d8738491b7b0672de47e42123ce07b069a0db920ab6300e3ecce02c18')


def indonesian_text(split):
    if split == 'dev':
        return indonesian_dev()
    return sample('fleurs-test.tsv', 'id_id/test.tsv', '824cad6367283d95f545911eec051c488c182baa13a63227c6330af3c8f80741')


def errors(reference, hypothesis):
    row = list(range(len(hypothesis) + 1))
    for i, word in enumerate(reference, 1):
        prev, row = row, [i]
        for j, other in enumerate(hypothesis, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j-1] + (word != other)))
    return row[-1]


def words(text):
    return re.findall(r'\w+', text.casefold())


def prepare(folder, group, noise):
    split, first, stop = GROUPS[group]
    tsv = indonesian_text(split)
    digest = {'dev': 'e4e291611bdbcebe77138e66f8c2aba7d14ca9880fd93568c7f9e2251e6af4fd',
              'test': '24fac30b3349e1d3d22da5888878482432ce9a4bc97b7c4a63f5774d86adbf42'}
    archive = sample(f'fleurs-{split}-part.tgz', f'id_id/audio/{split}.tar.gz', digest[split])
    refs = {r[1]: r[2] for r in (line.split('\t') for line in tsv.read_text('utf-8').splitlines())}
    reference = []
    gaps = []
    gap = 3 if noise else 2 if split == 'test' else 0
    src = folder / 'reference.wav'
    with tarfile.open(archive, 'r|gz') as tar, wave.open(str(src), 'wb') as out:
        out.setparams((1, 2, 16000, 0, 'NONE', ''))
        files = (entry for entry in tar if entry.isfile() and entry.name.endswith('.wav'))
        for entry in islice(files, first, stop):
            if gap and reference:
                gaps.append(round(out.getnframes() / 16) + gap * 500)
                out.writeframes(bytes(gap * 16000 * 2))
            reference.append(refs[Path(entry.name).name])
            audio = sp.check_output([*FF, '-f', 'wav', '-i', '-', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                                    input=tar.extractfile(entry).read())
            out.writeframes(audio)
        duration = out.getnframes() / 16000
    assert len(reference) == stop - first and duration > 0
    if noise:
        mixed = folder / 'noisy.wav'
        sp.run([*FF, '-i', src, '-f', 'lavfi', '-i', 'anoisesrc=c=pink:r=16000:a=0.12:s=154',
                '-f', 'lavfi', '-i', 'sine=f=70:r=16000', '-filter_complex',
                "amix=inputs=3:duration=first:weights='1 1 0.25':normalize=0", mixed], check=True)
        src = mixed
    return src, words(' '.join(reference)), duration, gaps


def check(folder, group, large=False, noise=False):
    src, expected, duration, gaps = prepare(folder, group, noise)
    start = time.monotonic()
    items, _ = transcribe(src, 1, 'id', folder, use_cache=False, large=large)
    elapsed = time.monotonic() - start
    model = Path(json.loads((folder / 'words.json').read_bytes())['params']['model']).name
    text = ' '.join(i['text'].strip() for i in items)
    count = errors(expected, words(text))
    print(f'FLEURS id_id/{GROUPS[group][0]} group {group}, {model}: {count}/{len(expected)} word errors (WER {count/len(expected):.2%}), '
          f'{duration:.2f}s audio, {elapsed:.2f}s elapsed, RTF {elapsed/duration:.2f}')
    print(text)
    if gaps:
        cues = list(phrases(items))
        covered = sum(any(g[0][0] <= t < g[-1][1] for g in cues) for t in gaps)
        print(f'Captions at gap midpoints: {covered}/{len(gaps)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', type=int, choices=range(len(GROUPS)), default=0)
    parser.add_argument('--noise', action='store_true', help='Mix seeded pink noise, 70 Hz rumble and 3 s gaps')
    parser.add_argument('--large', action='store_true', help='Compare with Large v3 Q5 (1.08 GB on first use)')
    args = parser.parse_args()
    if args.large:
        from setup import fetch
        fetch('models/ggml-large-v3-q5_0.bin', 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-q5_0.bin',
              'd75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1')
    assert errors(words('A b c d'), words('a C x')) == 2
    DATA.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        check(Path(tmp), args.group, args.large, args.noise)
