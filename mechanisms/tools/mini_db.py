#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Role: targeted bibliographic mini-database. Fetch only the public paper API subset needed by a search (topic, period, subfield), anonymously or with a broker-held key, without a rented machine; query locally with BM25 and citations. Useful outside an existing local database, for newer months, or without a database. mini_db.py harvest <base.sqlite> [--search "words"] [--filter "service filter"] [--since YYYY-MM-DD] [--max 20000]: add matching works, creating the database if needed. Replay with other terms or filters; ignore duplicates. Filters follow the documented service schema. mini_db.py search <base.sqlite> "FTS5 query" [-n 40]: BM25 (title x3, abstract x1), AND OR NOT "phrase" prefix*. mini_db.py work|refs|citing <base.sqlite> IDENTIFIER; mini_db.py info <base.sqlite>: counts, years, abstract share and share without references. Return codes: 0 success; 1 local error; 2 usage; 3 reserved; 4 access lock or HTTP refusal without retry; 5 transient errors exhausted. OPENALEX_KEY is resolved only by VP, including its active key broker; missing credentials produce degraded receipts. Limits: 200 works per request, a few requests per second and an anonymous daily quota (--max 20000 means 100 requests); many preprints have no reference list.'
import sys, json, os, re, sqlite3, time, urllib.parse, urllib.request, urllib.error, pathlib
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from access import open
if '-h' in sys.argv[1:] or '--help' in sys.argv[1:]:
    print(__doc__)
    sys.exit(0)
a = sys.argv[1:]
if len(a) < 2 or a[0] not in ('harvest', 'search', 'work', 'refs', 'citing', 'info'):
    print(__doc__, file=sys.stderr)
    sys.exit(2)
cmd, db = a[0], a[1]
from _host import paper_request, paper_json, sc
opt = lambda n, d=None: (a[a.index(n) + 1] if n in a else d)
c = sqlite3.connect(db)
c.executescript('CREATE TABLE IF NOT EXISTS meta(id TEXT PRIMARY KEY, doi TEXT, title TEXT, year INT, date TEXT, type TEXT, cit INT, topic TEXT, subfield TEXT, reference_count INT, summary TEXT, authors TEXT);\nCREATE TABLE IF NOT EXISTS citations(src TEXT, dst TEXT, PRIMARY KEY(src,dst)); CREATE INDEX IF NOT EXISTS cd ON citations(dst);\nCREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(id UNINDEXED, title, summary);\nCREATE TABLE IF NOT EXISTS harvests(harvested_at TEXT, search TEXT, filter TEXT, added INT, seen INT);')
W = lambda u: (u or '').rsplit('/', 1)[-1]
def summary(inv):
    if not inv: return None
    m = {}
    for word, pos in inv.items():
        for p in pos: m[p] = word
    return ' '.join(m[k] for k in sorted(m))
def get(u):
    """Preserve retry bounds; access.open applies VP credentials and persistent locks."""
    from access import AccessLock
    from _tools2 import Refusal
    for trial in range(6):
        try:
            time.sleep(0.3 if sc.key('OPENALEX_KEY') else 0.6)
            with open(paper_request(u), timeout=60) as r:
                return paper_json(r)
        except Refusal:
            print('STOP OpenAlex: access lock; variable OPENALEX_KEY. Preserve partial results.', file=sys.stderr)
            sys.exit(4)
        except urllib.error.HTTPError as ex:
            if 400 <= ex.code < 500:
                print(f"STOP OpenAlex: HTTP {ex.code}; variable OPENALEX_KEY. Preserve partial results.", file=sys.stderr)
                sys.exit(4)
            error_type = type(ex).__name__
        except Exception as ex:
            error_type = type(ex).__name__
        if trial < 5: time.sleep(8 * (trial + 1))
    print('API unresponsive after six attempts: ' + error_type + '; variable OPENALEX_KEY.', file=sys.stderr)
    sys.exit(5)
if cmd == 'harvest':
    f = [x for x in [opt('--filter'), ('from_publication_date:' + opt('--since')) if opt('--since') else None] if x]
    mx, cur = int(opt('--max', 20000)), '*'
    seen = aj = 0
    d = {}
    if mx < 1:
        print('--max must be positive', file=sys.stderr)
        sys.exit(2)
    base = 'https://api.openalex.org/works?per-page=200&select=id,doi,title,publication_year,publication_date,type,cited_by_count,referenced_works,abstract_inverted_index,primary_topic,authorships'
    if opt('--search'): base += '&search=' + urllib.parse.quote(opt('--search'))
    if f: base += '&filter=' + urllib.parse.quote(','.join(f), safe=':,')
    while cur and seen < mx:
        d = get(base + '&cursor=' + urllib.parse.quote(cur))
        R = d.get('results') or []
        if not R: break
        for w in R:
            seen += 1
            i = W(w['id'])
            if c.execute('SELECT 1 FROM meta WHERE id=?', (i,)).fetchone(): continue
            pt = w.get('primary_topic') or {}
            r = summary(w.get('abstract_inverted_index'))
            refs = [W(x) for x in (w.get('referenced_works') or [])]
            au = '; '.join((x.get('author') or {}).get('display_name') or '' for x in (w.get('authorships') or [])[:8])
            c.execute('INSERT INTO meta VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', (i, w.get('doi'), w.get('title'), w.get('publication_year'), w.get('publication_date'), w.get('type'), w.get('cited_by_count'), pt.get('display_name'), (pt.get('subfield') or {}).get('display_name'), len(refs), r, au))
            c.execute('INSERT INTO fts VALUES(?,?,?)', (i, w.get('title') or '', r or ''))
            c.executemany('INSERT OR IGNORED INTO citations VALUES(?,?)', [(i, x) for x in refs])
            aj += 1
        c.commit()
        cur = (d.get('meta') or {}).get('next_cursor')
    c.execute("INSERT INTO harvests VALUES(datetime('now'),?,?,?,?)", (opt('--search'), ','.join(f), aj, seen))
    c.commit()
    total = (d.get('meta') or {}).get('count')
    print(f'{seen} works seen, {aj} added; total available from the service: {total}')
elif cmd == 'search':
    for r in c.execute('SELECT m.id, m.year, m.cit, m.type, m.title FROM fts JOIN meta m ON m.id=fts.id WHERE fts MATCH ? ORDER BY bm25(fts, 0, 3.0, 1.0) LIMIT ?', (a[2], int(opt('-n', 40)))): print(' | '.join(str(x) for x in r))
elif cmd == 'work':
    r = c.execute('SELECT * FROM meta WHERE id=?', (a[2],)).fetchone()
    print(json.dumps(dict(zip([x[1] for x in c.execute('PRAGMA table_info(meta)')], r)) if r else None, ensure_ascii=False, indent=1))
elif cmd in ('refs', 'citing'):
    q = 'SELECT c.dst, m.year, m.title FROM citations c LEFT JOIN meta m ON m.id=c.dst WHERE c.src=?' if cmd == 'refs' else 'SELECT c.src, m.year, m.title FROM citations c LEFT JOIN meta m ON m.id=c.src WHERE c.dst=?'
    for r in c.execute(q, (a[2],)): print(' | '.join(str(x) for x in r))
elif cmd == 'info':
    n, mn, mxa, res, without = c.execute('SELECT count(*), min(year), max(year), avg(summary IS NOT NULL), avg(reference_count=0) FROM meta').fetchone()
    print(json.dumps({'works': n, 'years': [mn, mxa], 'share_with_abstract': round(res or 0, 2), 'share_without_references': round(without or 0, 2), 'citation_links': c.execute('SELECT count(*) FROM citations').fetchone()[0], 'harvests': c.execute('SELECT * FROM harvests').fetchall()}, ensure_ascii=False, indent=1))
