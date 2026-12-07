#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: prepare.py BRIEFS MISSION --uid UID --gid GID [--private DIR]. Read BRIEFS/PROMPT.txt and neighbouring evidence, preserving the tree. Write MISSION/PROMPT.txt, inputs/, reply/, MANIFEST.tsv with relative SHA256. Copy UTF-8 md/tsv/txt only, without links or special objects. Refuse /private/ and the --private area or PRIVATE. Never replace a mission. --expected checks required mission paths before copying and explicit inputs/ paths in PROMPT.txt (without globs). Supply --expected for paths with spaces, wildcards or indirect references. Read-only modes do not replace launcher mounts or confinement. Use authorised preparation permissions; no agent launch.'
import sys, argparse, csv, hashlib, os, pathlib, shutil, tempfile, re
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
p = Parser(description=__doc__)
p.add_argument('briefs', type=pathlib.Path)
p.add_argument('mission', type=pathlib.Path)
p.add_argument('--uid', type=int, required=True)
p.add_argument('--gid', type=int, required=True)
p.add_argument('--private', default=os.environ.get('PRIVATE'))
p.add_argument('--expected',type=pathlib.Path,help='list of required mission paths, one per line, outside evidence')
a = p.parse_args()
src = a.briefs.absolute()
dst = a.mission.absolute()
def check_path(q):
    if any(x.is_symlink() for x in (q, *q.parents)): raise ValueError('link forbidden')
check_path(src)
check_path(dst)
if dst.exists() or src == dst or src in dst.parents: p.error('destination exists or is among the inputs')
if any(s.casefold() in ('private', 'private') for s in src.parts): p.error('evidence under /private/ refused')
if a.private:
    private = pathlib.Path(a.private).resolve()
    if src.resolve().is_relative_to(private): p.error('evidence in the private area')
if not (src / 'PROMPT.txt').is_file(): p.error('PROMPT.txt absent')
files = []
for q in sorted(src.rglob('*')):
    check_path(q)
    if any(s.casefold() in ('private','private') for s in q.parts): p.error('private subfolder refused')
    if a.private and q.resolve().is_relative_to(private): p.error('evidence in the private area')
    if any(c in str(q.relative_to(src)) for c in '\t\r\n'): p.error('invalid name')
    if q.is_dir(): continue
    if not q.is_file() or q.suffix.lower() not in ('.md', '.tsv', '.txt'): p.error('non-text evidence')
    txt = q.read_text(encoding='utf-8')
    if any(ord(c) < 32 and c not in '\n\r\t\x0c' for c in txt): p.error('binary check')
    files.append(q)
expected=set(re.findall('inputs/[\\w./-]+',(src/'PROMPT.txt').read_text(encoding='utf-8')))
if a.expected:
    expected.update(l.strip() for l in a.expected.read_text(encoding='utf-8').splitlines() if l.strip())
for raw in sorted(expected):
    rel=pathlib.PurePosixPath(raw.rstrip('.,;:'))
    if rel.is_absolute() or '..' in rel.parts: p.error('expected outside mission : '+raw)
    if rel==pathlib.PurePosixPath('PROMPT.txt'): target=src/'PROMPT.txt'
    elif rel.parts and rel.parts[0]=='inputs': target=src.joinpath(*rel.parts[1:])
    else: p.error('expected must start with inputs/ or be PROMPT.txt: '+raw)
    if not target.exists(): p.error('required evidence absent: '+raw)
dst.parent.mkdir(parents=True, exist_ok=True)
tmp = pathlib.Path(tempfile.mkdtemp(prefix='.preparation-', dir=dst.parent))
try:
    (tmp / 'inputs').mkdir()
    (tmp / 'reply').mkdir()
    lines = []
    for q in files:
        rel = q.relative_to(src)
        target = tmp / ('PROMPT.txt' if rel == pathlib.Path('PROMPT.txt') else pathlib.Path('inputs') / rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(q, target)
        target.chmod(0o444)
        lines.append([str(target.relative_to(tmp)), hashlib.sha256(target.read_bytes()).hexdigest()])
    with (tmp / 'MANIFEST.tsv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['path', 'sha256'])
        w.writerows(lines)
    (tmp / 'MANIFEST.tsv').chmod(0o444)
    for q in sorted((tmp / 'inputs').rglob('*'), reverse=True):
        if q.is_dir(): q.chmod(0o555)
    (tmp / 'inputs').chmod(0o555)
    tmp.chmod(0o755)
    if os.geteuid() == 0: os.chown(tmp / 'reply', a.uid, a.gid)
    elif (os.geteuid(), os.getegid()) != (a.uid, a.gid): p.error('target identity cannot be assigned')
    (tmp / 'reply').chmod(0o700)
    tmp.rename(dst)
except BaseException:
    print('Unfinished preparation preserved in', tmp)
    raise
print(dst)
