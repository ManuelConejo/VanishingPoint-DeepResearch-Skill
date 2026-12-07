#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Rename a label in all text evidence; originals go into retired/. rename.py DIR PREVIOUS NEW; recompute fact classes and checks after editing. Stale hashes are never presented as revalidated.'
import sys, argparse, hashlib, json, shutil, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
def rename(root,previous,new):
    if not previous.strip() or not new.strip() or previous==new:raise ValueError('two distinct names required')
    if any(c in previous+new for c in '\t\r\n'):raise ValueError('single-line label without tabs required')
    def change(x):
        if isinstance(x,str):return x.replace(previous,new)
        if isinstance(x,list):return [change(v) for v in x]
        if isinstance(x,dict):return {change(k):change(v) for k,v in x.items()}
        return x
    r, changes = Path(root), []
    for p in sorted(r.rglob('*')):
        if p.is_symlink():raise ValueError('link forbidden')
        parts=p.relative_to(r).parts
        if any(x in ('retired','repos','pages','missions') or x.endswith('-check') or x.startswith(('evidence-','EXCERPT-CHECK-evidence')) for x in parts) or p.suffix not in ('.md','.tsv','.txt','.json'):continue
        t=p.read_text(encoding='utf-8')
        if p.suffix=='.json':
            object=json.loads(t)
            corrected=change(object)
            if corrected!=object:changes.append((p,t,json.dumps(corrected,ensure_ascii=False,indent=2)+'\n'))
        elif previous in t:changes.append((p,t,t.replace(previous,new)))
    if not changes:raise ValueError('name absent')
    backup=r/'retired'/('renaming-'+hashlib.sha256((previous+'\n'+new).encode()).hexdigest()[:12])
    for p,t,corrected in changes:
        q=backup/p.relative_to(r)
        q.parent.mkdir(parents=True,exist_ok=True)
        if q.exists():raise ValueError('backup existing ; other attempt required')
    for p,t,corrected in changes:
        q=backup/p.relative_to(r)
        shutil.copyfile(p,q)
        p.write_text(corrected,encoding='utf-8')
    return len(changes)
if __name__=='__main__':
    p=Parser(description=__doc__)
    p.add_argument('dir',type=Path)
    p.add_argument('previous')
    p.add_argument('new')
    a=p.parse_args()
    try:print(rename(a.dir,a.previous,a.new),'evidence modified; recompute checks')
    except (OSError,ValueError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
