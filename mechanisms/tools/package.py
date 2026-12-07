# SPDX-License-Identifier: Apache-2.0
'Shared checks for receiving and transporting a text package.'
import sys, csv, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
def check_tsv(p):
    with Path(p).open(encoding='utf-8',newline='') as f:
        rows=list(csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE))
    if not rows:return
    for n,x in enumerate(rows[1:],2):
        if len(x)!=len(rows[0]):raise ValueError(str(p)+' : line '+str(n)+' : '+str(len(x))+' fields at place of '+str(len(rows[0])))
def absolute_paths(text):
    t=re.sub('https?://[^\\s<>"\\\']+','',text)
    if re.search('(?<![\\w./:-])/(?!/)[\\w@~.+-]+(?:/[\\w@~.+-]+)+',t):return True
    return bool(re.search('(?<![\\w/])/(?:tmp|work|home|Users|private|var|mnt|opt|codex|root|srv|data|Volumes|media)(?:/|\\\\/)|[A-Za-z]:[\\\\/]',t))
def make_portable(root):
    'Copy external structured references into a new tree, preserving sources.'
    import hashlib
    import json
    import shutil
    import tempfile
    r, objects = Path(root), {}
    for p in r.rglob('*.json'):
        object=json.loads(p.read_text())
        if absolute_paths(p.read_text()):objects[p.relative_to(r)]=object
    if not objects:return r
    work=Path(tempfile.mkdtemp(prefix='package-portable-'))/'package'
    shutil.copytree(r,work)
    def convert(x):
        if isinstance(x,list):return [convert(v) for v in x]
        if not isinstance(x,dict):return x
        if isinstance(x.get('source'),str) and x.get('sha256') and Path(x['source']).is_absolute():
            from common_v4 import safe_path
            original=safe_path(x['source'])
            data=original.read_bytes()
            if hashlib.sha256(data).hexdigest()!=x['sha256']:raise ValueError('stale external reference')
            name=original.name+('.txt' if original.suffix=='.md' else '')
            rel=Path('evidence-linked')/x['sha256']/name
            q=work/rel
            q.parent.mkdir(parents=True,exist_ok=True)
            if not q.exists():q.write_bytes(data)
            return dict(x,source=rel.as_posix())
        return_={k:convert(v) for k,v in x.items()}
        if isinstance(return_.get('campaign'),str) and Path(return_['campaign']).is_absolute():return_['campaign']='previous campaign'
        if isinstance(return_.get('origin'),str) and Path(return_['origin']).is_absolute():
            original=Path(return_['origin'])
            ref=convert(dict(source=str(original),sha256=hashlib.sha256(original.read_bytes()).hexdigest()))
            return_['origin']=ref['source']
        return return_
    for rel,object in objects.items():(work/rel).write_text(json.dumps(convert(object),ensure_ascii=False,indent=2)+'\n')
    return work
if __name__=='__main__':
    import argparse
    Parser(description=__doc__).parse_args()
