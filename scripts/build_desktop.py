"""Run from the checkout after building frontend/dist. Keys stay outside the repository."""
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root))
from backend.version import VERSION

reviewer='--reviewer' in sys.argv
name_base='BioReview-Reviewer' if reviewer else 'BioReview'
dist=root/'release'
work=root/'build'/name_base
work.mkdir(parents=True,exist_ok=True)
private=Path(os.environ.get('BIOREVIEW_SIGNING_KEY',str(Path.home()/'.bioreview-builder'/'release.key')))
if not private.exists():
    private.parent.mkdir(parents=True,exist_ok=True)
    with private.open('xb') as f:
        private.chmod(0o600)
        f.write(Ed25519PrivateKey.generate().private_bytes_raw())
key=Ed25519PrivateKey.from_private_bytes(private.read_bytes())
pub=work/'release.pub'
pub.write_bytes(key.public_key().public_bytes_raw())
args=[sys.executable,'-m','PyInstaller','--onefile','--noconfirm','--clean','--name',name_base,
      '--specpath',str(work),'--workpath',str(work/'temp'),'--distpath',str(dist),'--paths',str(root),
      '--collect-all','keyring',
      '--collect-submodules','uvicorn','--hidden-import','multipart','--hidden-import','python_multipart',
      '--exclude-module','torch','--exclude-module','tensorflow','--exclude-module','pandas',
      '--exclude-module','matplotlib','--exclude-module','tkinter']
if reviewer:
    marker=work/'reviewer.mode'
    marker.write_text('reviewer')
    args+=['--add-data',f'{marker}{os.pathsep}.','--exclude-module','ctranslate2','--exclude-module','sentencepiece']
else:
    args+=['--collect-all','ctranslate2','--collect-all','sentencepiece']
for module in ('advanced','agreement','comparison','reproduce'):
    args+=['--add-data',f'{root/"backend"/(module+".py")}{os.pathsep}backend']
for name,dest in [(pub,'.'),('frontend/dist','frontend/dist'),('LICENSE','.'),('THIRD_PARTY_NOTICES.md','.'),
                  ('licenses','licenses')]:
    args+=['--add-data',f'{root/name}{os.pathsep}{dest}']
for name in ('starter.json',) if reviewer else ('starter.json','clinical.json','pairwise.json','evidence.json','import_template.csv','import_template.xlsx'):
    args+=['--add-data',f'{root/"examples"/name}{os.pathsep}examples']
for name in () if reviewer else ('metadata.json','README.md','sentencepiece.model','model/config.json','model/model.bin','model/shared_vocabulary.json'):
    path=Path('data/models/en-zh')/name
    if (root/path).is_file():
        args+=['--add-data',f'{root/path}{os.pathsep}{path.parent}']
subprocess.run(args+[str(root/'scripts/desktop.py')],check=True)
binary=dist/(name_base+('.exe' if os.name=='nt' else ''))
target=f'{platform.system()}-{platform.machine()}' + ('-reviewer' if reviewer else '')
payload=json.dumps(dict(version=VERSION,target=target)).encode()+b'\n'+binary.read_bytes()
(dist/f'BioReview-{VERSION}-{target}.brupdate').write_bytes(key.sign(payload)+payload)
binary.with_suffix('.sha256').write_text(hashlib.sha256(binary.read_bytes()).hexdigest()+'  '+binary.name+'\n',encoding='ascii')
print('Built',binary)
