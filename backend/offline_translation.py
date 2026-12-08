"""Local English -> Chinese inference. This module never opens a network connection."""
import os
import re
import threading
from pathlib import Path

MODEL_NAME = 'Argos en-zh 1.9 / CTranslate2 CPU'
MODEL_DIR = Path(os.getenv('BIOREVIEW_TRANSLATION_MODEL', str(Path(__file__).resolve().parent.parent / 'data' / 'models' / 'en-zh')))
_lock = threading.Lock()
_engine = None
_tokenizer = None


class OfflineTranslationUnavailable(RuntimeError):
    pass


def _load():
    global _engine, _tokenizer
    if _engine is not None:
        return
    if not (MODEL_DIR / 'model' / 'model.bin').is_file() or not (MODEL_DIR / 'sentencepiece.model').is_file():
        raise OfflineTranslationUnavailable('本地翻译模型尚未安装，请运行 scripts/install_translation.py 后重试。')
    try:
        import ctranslate2
        import sentencepiece
        # Native Windows libraries do not consistently accept Chinese directory names.
        tokenizer = sentencepiece.SentencePieceProcessor(model_proto=(MODEL_DIR / 'sentencepiece.model').read_bytes())
        files = {path.name: path.read_bytes() for path in (MODEL_DIR / 'model').iterdir() if path.is_file()}
        engine = ctranslate2.Translator('bioreview-en-zh', files=files, device='cpu', compute_type='int8', inter_threads=1, intra_threads=min(4, os.cpu_count() or 1))
    except (ImportError, RuntimeError, OSError) as exc:
        raise OfflineTranslationUnavailable('本地翻译引擎无法加载，请重新运行 scripts/setup.ps1。') from exc
    _tokenizer, _engine = tokenizer, engine


def _chunks(text):
    """Bound model input without silently truncating long material."""
    chunks, current = [], ''
    for part in re.split(r'(?<=[.!?。！？])\s+', text):
        for word in re.findall(r'\S+\s*', part + ' '):
            candidate = current + word
            if current and len(_tokenizer.encode(candidate)) > 180:
                chunks.append(current.strip())
                current = ''
            # A single very long token (e.g. an identifier) is retained verbatim.
            if len(_tokenizer.encode(word)) > 180:
                if current.strip():
                    chunks.append(current.strip())
                    current = ''
                chunks.append(word.strip())
            else:
                current += word
    if current.strip():
        chunks.append(current.strip())
    return chunks


def _prose(text):
    if not re.search(r'[A-Za-z]{2,}', text):
        return text
    leading = text[:len(text) - len(text.lstrip())]
    trailing = text[len(text.rstrip()):]
    chunks = _chunks(text.strip())
    output = []
    for chunk in chunks:
        tokens = _tokenizer.encode(chunk, out_type=str)
        if len(tokens) > 180 or not re.search(r'[A-Za-z]{2,}', chunk):
            output.append(chunk)
            continue
        result = _engine.translate_batch([tokens], beam_size=4, max_input_length=0, max_decoding_length=512)[0]
        if not result.hypotheses or not result.hypotheses[0]:
            raise RuntimeError('本地翻译未返回文本，请重试。')
        output.append(_tokenizer.decode(result.hypotheses[0]).replace('▁', ' ').strip())
    return leading + ' '.join(output) + trailing


# Keep code, URLs and Markdown syntax out of the translation model.
_INLINE = re.compile(r'(`+[^`]*`+|!?\[[^\]]*\]\([^\s)]*(?:\s+"[^"]*")?\)|https?://[^\s<>]+|<[^>]+>|\*\*|__|~~|\*|_|\|)')


def _inline(text):
    output = []
    for index, part in enumerate(_INLINE.split(text)):
        if index % 2:
            link = re.fullmatch(r'(!?)\[([^\]]*)\](\(.*\))', part)
            output.append(link[1] + '[' + _prose(link[2]) + ']' + link[3] if link else part)
        else:
            output.append(_prose(part))
    return ''.join(output)


def _markdown(text):
    output, fence = [], None
    for line in text.splitlines(keepends=True):
        marker = re.match(r'^\s*(`{3,}|~{3,})', line)
        if marker:
            char = marker[1][0]
            fence = None if fence == char else char if fence is None else fence
            output.append(line)
        elif fence or re.fullmatch(r'\s*[-*_:=|\s]+', line) or not line.strip():
            output.append(line)
        else:
            prefix = re.match(r'^(\s*(?:(?:#{1,6}|>|[-+*]|\d+[.)])\s+)*)', line)[0]
            output.append(prefix + _inline(line[len(prefix):]))
    return ''.join(output)


def translate_fields(fields):
    with _lock:
        _load()
        return {key: _markdown(value) for key, value in fields.items()}
