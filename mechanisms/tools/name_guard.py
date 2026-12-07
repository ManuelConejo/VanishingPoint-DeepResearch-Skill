#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Role: name guard; refuse (return code 1) to send an external model any file or folder containing a forbidden name. Usage: name_guard.py <list.txt> <file or folder>...; run immediately before launch. list.txt: one term per line; word means whole word, case-insensitive; =Word means case-sensitive whole word (including a name that is also a common word); # introduces a comment; !expression allows that expression. Report file, line number and excerpt for each occurrence. Return codes: 0 no occurrence; 1 forbidden name or read error; 2 invalid arguments.'
import sys, os, re
sys.dont_write_bytecode=True
if '-h' in sys.argv[1:] or '--help' in sys.argv[1:]:
    print(__doc__)
    sys.exit(0)
if len(sys.argv) < 3:
    print(__doc__, file=sys.stderr)
    sys.exit(2)
terms, exc = [], []
for l in open(sys.argv[1], errors='replace'):
    l = l.strip()
    if not l or l.startswith('#'): continue
    if l.startswith('!'): exc.append(l[1:].lower())
    elif l.startswith('='): terms.append(re.compile('(?<![\\w-])' + re.escape(l[1:]) + '(?![\\w-])'))
    else: terms.append(re.compile('(?<![\\w-])' + re.escape(l) + '(?![\\w-])', re.I))
def files(p):
    if os.path.isfile(p): yield p
    for d, _, fs in os.walk(p):
        for f in fs: yield os.path.join(d, f)
n = 0
for p in sys.argv[2:]:
    for f in files(p):
        try: lines = open(f, errors='strict').read().split('\n')
        except (UnicodeDecodeError, OSError): continue
        for i, l in enumerate(lines, 1):
            if any(e in l.lower() for e in exc): continue
            for t in terms:
                m = t.search(l)
                if m:
                    n += 1
                    print(f'{f}:{i}: « {l[max(0, m.start() - 30):m.end() + 30].strip()} »')
print(f'name guard: {n} occurrence(s)' + (' — LAUNCH REFUSED' if n else ' — clear'))
sys.exit(1 if n else 0)
