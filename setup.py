"""Install the pinned Windows runtime inside .local. No PATH or registry changes."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

LOCAL = Path(__file__).resolve().parent / '.local'
GH = 'https://github.com/'
BLUR = LOCAL / 'blur/{app}'


def fetch(name, url, checksum):
    path = LOCAL / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        print('Downloading', name, flush=True)
        part = path.with_suffix(path.suffix + '.part')
        # Windows curl may lose Unicode characters in absolute output paths.
        subprocess.run(['curl.exe', '-fLSs', '--retry', '2', '-o', part.name, url], cwd=part.parent, check=True)
    else:
        part = path
    with part.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != checksum:
            raise SystemExit(f'Checksum incorrect. Remove {part} and retry.')
    if part != path:
        part.replace(path)
    return path


def install_translation():
    requirements = Path(__file__).with_name('translation-requirements.txt')
    wheels = LOCAL / 'wheels'
    pip = [sys.executable, '-m', 'pip', '--disable-pip-version-check', '--no-cache-dir']
    pins = ['--only-binary=:all:', '--require-hashes', '-r', requirements]
    # Keep the verified wheels on the project drive for offline reinstalls.
    hashes = {line.split('sha256:')[1].strip() for line in requirements.read_text().splitlines() if 'sha256:' in line}
    for wheel in wheels.glob('*.whl'):
        with wheel.open('rb') as f:
            hashes.discard(hashlib.file_digest(f, 'sha256').hexdigest())
    if hashes:
        subprocess.run([*pip, 'download', '--dest', wheels, *pins], check=True)
    # Packages outside this private runtime (e.g. a different global NumPy) don't share its dependencies.
    subprocess.run([*pip, 'install', '--no-index', '--no-warn-conflicts', '--find-links', wheels, '--target', LOCAL / 'translate',
                    '--upgrade', *pins], check=True)
    tokenizers = {'en': 'e88300911c2c573ec5526777a1e84bae698d20925b82dcef9c7248bb0e537ed0',
                  'id': '2a8fefe71c7f26cb0c6aa1b9f0cc0f8d18006b20fe41c547af7f25b9c8333465'}
    for direction, revision, weights in (
            ('en-id', '4b29d6dfdee6bb89d533908b1dc0bfb2d9d6acf4', '2b9dc8ce6b00b40a9f1b08457fe0c8abe83b116eb88be5049d26242a41624a1b'),
            ('id-en', 'ff748a8648ab95dcb635a50639c95c3e5ec144cc', '0ccbb875f6544b2b17d76646902cf0e84915a0ecd7b3de0e115f63de19205c44')):
        source, target = direction.split('-')
        url = f'https://huggingface.co/sankity/opus-mt-{direction}-ct2-int8/resolve/{revision}/'
        for name, digest in [('config.json', '8f6496adfc930cbfecbe8281112197705c488fab47d34b4829b06d7f478909af'),
                             ('shared_vocabulary.json', '847ee565009741a6334e25486f5d17606505d387ab8f631a2c3752e165433c96'),
                             ('source.spm', tokenizers[source]), ('target.spm', tokenizers[target]), ('model.bin', weights)]:
            fetch(f'models/opus-{direction}/{name}', url + name, digest)


def install_cuda():
    package = fetch('whisper-cuda124.zip', GH + 'ggml-org/whisper.cpp/releases/download/v1.8.7/whisper-cublas-12.4.0-bin-x64.zip',
                    'ce5e66c7e45985f497e3a81c9d33723f19b3118993b47f53b8351df5cbb20402')
    folder = LOCAL / 'cuda124'
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as z:
        for name in z.namelist():
            if name.endswith(('.dll', '/whisper-cli.exe')) and not name.endswith('/ggml-cpu.dll'):
                with z.open(name) as source, (folder / Path(name).name).open('wb') as dest:
                    shutil.copyfileobj(source, dest)
    # The CUDA package's CPU backend can require instructions unavailable on older i5s.
    shutil.copyfile(LOCAL / 'ggml-cpu.dll', folder / 'ggml-cpu.dll')


def install(ai, translate=False, cuda=False):
    if translate and (sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32):
        raise SystemExit('Translation setup requires Python 3.12 x64 on Windows.')
    seven = fetch('7zr.exe', GH + 'ip7z/7zip/releases/download/26.04/7zr.exe',
                  '256feca8e274e5da655e2a284fabafd9f554365eb164862089dacd4e8276d282')
    unpack = fetch('innounp.zip', 'https://raw.githubusercontent.com/jrathlev/InnoUnpacker-Windows-GUI/'
                   'aa211ee002394ce74dcffa2c35aac22454deaf06/innounp-2/bin/innounp-2.zip',
                   'd987918fa192bd05c775492be3f49b73cba526d74102c6bf7d81839c6ca445fa')
    with zipfile.ZipFile(unpack) as z:
        z.extract('innounp.exe', LOCAL)
        z.extract('isunzstd.dll', LOCAL)
    installer = fetch('blur-installer.exe', GH + 'f0e/blur/releases/download/v2.45/blur-Windows-Installer-x64.exe',
                      'fe9c30fefae035c4edb1ef22fea2792e0cf69cccdf952f864f5305a61f40892b')
    subprocess.run([LOCAL / 'innounp.exe', '-x', '-y', '-q', '-d' + str(BLUR.parent), installer, r'{app}\*'],
                   stdout=subprocess.DEVNULL, check=True)
    sub = fetch('subtext.7z', GH + 'vapoursynth/subtext/releases/download/R5/subtext-r5.7z',
                'f430033ff4d0facb85e051bd1bc5fb747954c96a9f6f71a9b35e4d532ba66747')
    subprocess.run([seven, 'e', sub, '-o' + str(LOCAL), '-y', r'win64\SubText.dll'], check=True)
    script = BLUR / 'lib/blur.py'
    source = script.read_bytes()
    if hashlib.sha256(source).hexdigest() != '4ee1c9b22fc3f0c2231b2b93683b8dd7c3ca71132f007be43bbc28108eb7e1e6':
        raise SystemExit('Unexpected Blur script. Close Rendr and retry setup.')
    source = source.replace(b'import sys', b'import sys\nsys.stdout = sys.stderr  # Rendr: keep stdout strictly Y4M')
    script.write_bytes(source.replace(b'video.set_output()', b'''# Rendr, 2026-12-30: optional subtitles after all Blur filters (GPLv3).
import os
if os.environ.get('RENDR_SESSION'):
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
    from overlay import apply
    video = apply(video, video_path, settings, Path(os.environ['RENDR_SESSION']), fps_num != -1)
video.set_output()'''))
    for folder in ('renders', 'work', 'settings/blur'):
        (LOCAL / folder).mkdir(exist_ok=True, parents=True)
    config = LOCAL / 'settings/blur/blur.cfg'
    if not config.exists():
        # Blur 2.45 strips spaces when parsing the output prefix.
        output = str(LOCAL / 'renders')
        prefix = output if output.isascii() and ' ' not in output else ''
        config.write_text(f'check for updates: false\noutput prefix: {prefix}\n', encoding='utf-8')
    if ai or translate or cuda:
        whisper = fetch('whisper.zip', GH + 'ggml-org/whisper.cpp/releases/download/v1.8.7/whisper-bin-x64.zip',
                        'd9627486e1c34a03745880485593473e047294260ce9a3cb0aa8deaf15b99af6')
        with zipfile.ZipFile(whisper) as z:
            for name in z.namelist():
                if name.endswith(('.dll', '/whisper-cli.exe')):
                    (LOCAL / Path(name).name).write_bytes(z.read(name))
        fetch('models/ggml-large-v3-turbo-q5_0.bin', 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin',
              '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2')
        fetch('models/ggml-silero-v6.2.0.bin', 'https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin',
              '2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987')
    if cuda:
        install_cuda()
    if translate:
        install_translation()
    print('Ready:', LOCAL)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--ai', action='store_true', help='Include whisper.cpp, Large v3 Turbo Q5 and Silero VAD')
    parser.add_argument('--translate', action='store_true', help='Include --ai and offline English/Indonesian translation')
    parser.add_argument('--cuda', action='store_true', help='Include --ai and NVIDIA CUDA 12.4 acceleration')
    args = parser.parse_args()
    install(args.ai, args.translate, args.cuda)
