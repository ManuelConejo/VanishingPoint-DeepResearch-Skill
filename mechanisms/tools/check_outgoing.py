#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: check_outgoing.py LIST MISSION [--intake]. Input: UTF-8 list with term, =CaseSensitiveTerm, !allowed expression. Return 0 for a readable text copy with compliant names and contents, otherwise 1. Run under a NON-root identity; no implicit public-name exception. An exception removes only the expression, never the entire line. No mutation. --intake checks a report folder without requiring PROMPT.txt; use on the received work copy before passing it to another mission.'
import sys, argparse, os, pathlib, re
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
p = Parser(description=__doc__)
p.add_argument('list', type=pathlib.Path)
p.add_argument('mission', type=pathlib.Path)
p.add_argument('--intake', action='store_true')
a = p.parse_args()
try:
    if os.geteuid() == 0: raise ValueError('check under an unprivileged identity required')
    for q in (a.list.absolute(), a.mission.absolute()):
        if any(s.is_symlink() for s in (q, *q.parents)): raise ValueError('linked path forbidden')
    terms, exceptions = [], []
    for l in a.list.read_text(encoding='utf-8').splitlines():
        l = l.strip()
        if not l or l.startswith('#'): continue
        if l in ('!', '='): raise ValueError('term/exception empty')
        if l.startswith('!'):
            exceptions.append(l[1:])
            continue
        sensitive = l.startswith('=')
        word = l[1:] if sensitive else l
        terms.append(re.compile('(?<![\\w-])' + re.escape(word) + '(?![\\w-])', 0 if sensitive else re.I))
    if not terms: raise ValueError('list without an effective term')
    sandbox = a.mission.absolute()
    if not sandbox.is_dir(): raise ValueError('dir absent')
    if not a.intake and not (sandbox / 'PROMPT.txt').is_file(): raise ValueError('brief absent')
    def check(txt):
        for exc in sorted(exceptions, key=len, reverse=True):
            txt = re.sub(re.escape(exc), '', txt, flags=re.I)
        if any(t.search(txt) for t in terms): raise ValueError('term forbidden in the copy')
    check(sandbox.name)
    def error(e): raise e
    for dir, dirs, files in os.walk(sandbox, onerror=error):
        for name in dirs + files:
            q = pathlib.Path(dir) / name
            rel = str(q.relative_to(sandbox))
            if q.is_symlink() or not (q.is_file() or q.is_dir()): raise ValueError('non-regular object')
            if any(c in rel for c in '\t\r\n'): raise ValueError('multiline/tabbed name')
            check(rel)
            if not q.is_file(): continue
            if q.suffix.lower() not in ('.md', '.tsv', '.txt'): raise ValueError('non-text extension')
            txt = q.read_text(encoding='utf-8')
            if txt.lstrip().startswith('%PDF-') or any(ord(c)<32 and c not in '\n\r\t\x0c' for c in txt):
                raise ValueError('content binary')
            check(txt)
except (OSError, UnicodeError, ValueError) as e:
    print('REFUSED :', str(e), file=sys.stderr)
    raise SystemExit(1)
print('Keeps compliant sub uid', os.geteuid())
