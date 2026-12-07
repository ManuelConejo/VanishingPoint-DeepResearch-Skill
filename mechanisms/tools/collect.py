#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: collect.py MISSION_REPLY DESTINATION --manifest MANIFEST.tsv. Read the mission reply tree; regular .md/.tsv files only. Recursively copy these files and write a relative size/SHA256 manifest. Do not automatically collect provider traces or binaries. Reject links, special objects and differing existing files. Keep each attempt destination distinct. Delete nothing; an absent expected file remains a gap to compare against the mission contract.'
import sys, argparse, csv, hashlib, pathlib, shutil
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
p=Parser(description=__doc__)
p.add_argument('source',type=pathlib.Path)
p.add_argument('destination',type=pathlib.Path)
p.add_argument('--manifest',type=pathlib.Path,required=True)
a=p.parse_args()
for q in (a.source.absolute(),a.destination.absolute()):
    if any(s.is_symlink() for s in (q,*q.parents)): p.error('linked path forbidden')
if not a.source.is_dir(): p.error('reply absent')
src=a.source.resolve()
dst=a.destination.absolute()
if dst==src or dst.is_relative_to(src) or src.is_relative_to(dst): p.error('distinct folders required')
items=[]
for q in sorted(src.rglob('*')):
    if q.is_symlink() or not (q.is_file() or q.is_dir()): p.error('linked/non-regular object')
    if not q.is_file() or q.suffix not in ('.md','.tsv'): continue
    rel=q.relative_to(src)
    d=dst/rel
    if any(v.is_symlink() for v in (d,*d.parents)): p.error('linked destination path')
    if d.exists() and d.read_bytes()!=q.read_bytes(): p.error('collision of collection')
    if q.suffix=='.tsv':
        import sys
        sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
        from package import check_tsv
        try:check_tsv(q)
        except ValueError as e:p.error(str(e))
    items.append((q,rel,hashlib.sha256(q.read_bytes()).hexdigest()))
for q,rel,sha in items:
    d=dst/rel
    d.parent.mkdir(parents=True,exist_ok=True)
    if not d.exists(): shutil.copyfile(q,d)
    if hashlib.sha256(d.read_bytes()).hexdigest()!=sha: raise ValueError('hash differs after copying')
a.manifest.parent.mkdir(parents=True,exist_ok=True)
with a.manifest.open('x',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t')
    w.writerow(['path','size','sha256'])
    w.writerows((str(rel),q.stat().st_size,sha) for q,rel,sha in items)
print(len(items),'files collected')
