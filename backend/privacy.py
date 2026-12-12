"""Local import checks and authenticated encryption for portable backups."""
import hashlib
import json
import os
import re
import time

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from fastapi import HTTPException
from .storage import DATA, dump, uid

HEADER = b'BioReview\x01'
SESSION = AESGCM.generate_key(bit_length=256)
MODEL = re.compile(r'ChatGPT|OpenAI|GPT[- ]?\d[\w.-]*|DeepSeek|通义千问|Qwen|文心一言|豆包|Kimi|Claude|Gemini|智谱|ChatGLM|Llama|百川|讯飞星火',re.I)
FIELDS = re.compile(r'^(?:姓名|患者姓名|病人姓名|住院号|就诊号|病案号|手机号|联系电话|身份证号?|patient[_ ]?name|phone|mobile|medical_record_number|mrn)$',re.I)
RULES = [
    ('身份证',re.compile(r'(?<!\d)\d{17}[\dXx](?!\d)')),
    ('电话',re.compile(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d[- ]?\d{4}[- ]?\d{4}(?!\d)')),
    ('邮箱',re.compile(r'(?<![\w.+-])[\w.+-]{1,128}@[\w.-]{1,255}\.[A-Za-z]{2,}')),
    ('就诊编号',re.compile(r'(?:住院号|就诊号|门诊号|病案号|病历号|身份证号?|MRN)\s*[:：]?\s*[\w-]{3,}',re.I)),
    ('姓名',re.compile(r'(?:姓名|患者名|病人名)\s*[:：]?\s*[\u4e00-\u9fff·]{2,6}')),
]
def scan(rows, personal=False, identities=False):
    hits, total, replacements = [], 0, {}
    def process(value, field, index):
        nonlocal total
        if isinstance(value,dict):
            return {k:process(v,k,index) for k,v in value.items()}
        if isinstance(value,list): return [process(v,field,index) for v in value]
        if value is None or not str(value).strip(): return value
        text = str(value)
        def mask(kind, match):
            nonlocal total
            total+=1
            model = kind=='模型线索'
            if len(hits)<100:
                hits.append(dict(row=index,field=field,kind=kind,
                                 excerpt=match if model else '••••'))
            if model: return '[匿名模型]' if identities else match
            if not personal: return match
            if match not in replacements: replacements[match]=f'[隐私{len(replacements)+1:04}]'
            return replacements[match]
        if FIELDS.fullmatch(str(field)) and not re.fullmatch(r'\[隐私\d+\]',text): text=mask('身份字段',text)
        else:
            for label,pattern in RULES:
                text=pattern.sub(lambda m:mask(label,m[0]),text)
        # Keep source model columns for the owner's unblinding key.
        if str(field).lower() not in ('response_id','model','model_name','provider','模型','厂商','回答编号'):
            text=MODEL.sub(lambda m:mask('模型线索',m[0]),text)
        return text if text!=str(value) else value
    cleaned=[{k:process(v,k,i) for k,v in row.items()} for i,row in enumerate(rows,1)]
    return cleaned,dict(hits=hits,total=total)


def encrypt(data,password):
    if not isinstance(password,str) or len(password)<10:
        raise HTTPException(422,'备份口令至少 10 个字符')
    salt,nonce=os.urandom(16),os.urandom(12)
    key=hashlib.scrypt(password.encode(),salt=salt,n=2**16,r=8,p=1,dklen=32,maxmem=128*1024**2)
    return HEADER+salt+nonce+AESGCM(key).encrypt(nonce,data,HEADER)


def decrypt(data,password):
    if not data.startswith(HEADER): return data
    if not password: raise HTTPException(422,'该备份已加密，请输入备份口令')
    block=data[len(HEADER):]
    try:
        key=hashlib.scrypt(password.encode(),salt=block[:16],n=2**16,r=8,p=1,dklen=32,maxmem=128*1024**2)
        return AESGCM(key).decrypt(block[16:28],block[28:],HEADER)
    except (InvalidTag,ValueError) as exc:
        raise HTTPException(422,'口令不正确或文件已损坏') from exc


def stage(pid,rows,filename,raw):
    folder=DATA/pid
    folder.mkdir(exist_ok=True)
    for path in folder.glob('*.preview'):
        if path.stat().st_mtime<time.time()-86400: path.unlink(missing_ok=True)
    token=uid()
    nonce=os.urandom(12)
    meta=dump(dict(rows=rows,filename=filename)).encode()
    payload=len(meta).to_bytes(8,'big')+meta+raw
    (folder/(token+'.preview')).write_bytes(nonce+AESGCM(SESSION).encrypt(nonce,payload,token.encode()))
    return token


def staged(pid,token):
    try:
        blob=(DATA/pid/(token+'.preview')).read_bytes()
        data=AESGCM(SESSION).decrypt(blob[:12],blob[12:],token.encode())
        size=int.from_bytes(data[:8],'big')
        meta=json.loads(data[8:8+size])
        return meta['rows'],meta['filename'],data[8+size:]
    except (FileNotFoundError,InvalidTag,ValueError) as e:
        raise HTTPException(404,'预览已失效，请重新选择文件') from e
