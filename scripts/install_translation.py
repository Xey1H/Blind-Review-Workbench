"""Download the public model once; review text is never used by this installer."""
import hashlib
import io
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.offline_translation import MODEL_DIR

MODEL_URL = 'https://argos-net.com/v1/translate-en_zh-1_9.argosmodel'
SHA256 = '433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab'
PREFIX = 'translate-en_zh-1_9/'
FILES = ('metadata.json', 'README.md', 'sentencepiece.model', 'model/config.json', 'model/model.bin', 'model/shared_vocabulary.json')


def install():
    if all((MODEL_DIR / name).is_file() for name in FILES):
        print('Offline English-Chinese model is already installed:', MODEL_DIR)
        return
    cached = ROOT / 'data' / 'models' / 'translate-en_zh-1_9.argosmodel'
    if cached.is_file() and hashlib.sha256(cached.read_bytes()).hexdigest() == SHA256:
        archive = cached.read_bytes()
    else:
        import httpx
        print('Downloading public translation model (about 71 MB); no project text is sent.', flush=True)
        with httpx.Client(follow_redirects=True, timeout=180) as client:
            response = client.get(MODEL_URL)
            response.raise_for_status()
            archive = response.content
    if hashlib.sha256(archive).hexdigest() != SHA256:
        raise RuntimeError('Model checksum mismatch; installation stopped.')
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        # Extract only the fixed inference assets; no executable or sentence-splitter downloads.
        for name in FILES:
            target = MODEL_DIR / name
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.part')
            temporary.write_bytes(package.read(PREFIX + name))
            os.replace(temporary, target)
    print('Offline English-Chinese model installed:', MODEL_DIR)


if __name__ == '__main__':
    install()
