#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Shared v4 tool formats, without network or external dependencies.'
import sys, pathlib, csv, hashlib, json, re, urllib.parse
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from diagnostics import diagnostics
KEY_LENGTH = 16
QUEUE_FIELDS = ['mechanism','name','class','codes','prescribed_only','support','measured_result',
               'targeted_bottleneck','hypothesis','evidence_and_limits','seen_in','prerequisites','trial_cost','what_to_measure','judges_opinions']
def safe_path(path):
    q = pathlib.Path(path).absolute()
    if any(v.is_symlink() for v in (q, *q.parents)):
        raise ValueError('linked path forbidden: ' + str(q))
    return q
def normalise_url(url):
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError('Invalid URL')
    u = urllib.parse.urlsplit(url)
    if u.scheme.lower() not in ('http', 'https') or not u.hostname:
        raise ValueError('http or https URL required')
    if u.username is not None or u.password is not None or '\\' in url:
        raise ValueError('Authenticated or ambiguous URL forbidden')
    host = u.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    port = u.port
    if port is not None and not 1 <= port <= 65535:
        raise ValueError('invalid port')
    authority = '[' + host + ']' if ':' in host else host
    if port is not None and port != (443 if u.scheme.lower() == 'https' else 80):
        authority += ':' + str(port)
    return urllib.parse.urlunsplit((u.scheme.lower(), authority, u.path or '/', u.query, ''))
def page_dir(pages, url):
    return safe_path(pathlib.Path(pages) / hashlib.sha256(normalise_url(url).encode('utf-8')).hexdigest()[:KEY_LENGTH])
def hash(read_bounded_bytes):
    return hashlib.sha256(read_bounded_bytes).hexdigest()
def read_json(path):
    return json.loads(safe_path(path).read_text(encoding='utf-8'))
def write_json(path, object):
    q = safe_path(path)
    q.parent.mkdir(parents=True, exist_ok=True)
    with q.open('x', encoding='utf-8') as f:
        json.dump(object, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
def read_tsv(path, fields):
    with safe_path(path).open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t')
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(diagnostics(path,1,'TSV','header absent or duplicate','correct the header columns'))
        if not set(fields) <= set(reader.fieldnames):
            raise ValueError(diagnostics(path,1,', '.join(sorted(set(fields)-set(reader.fieldnames))),'columns TSV absent','add the required columns'))
        lines = list(reader)
        if not lines:raise ValueError(diagnostics(path,2,'TSV','table empty','add the expected rows'))
        for n,r in enumerate(lines,2):
            if None in r or any(v is None for v in r.values()):raise ValueError(diagnostics(path,n,'TSV','malformed line','correct width and columns'))
    return lines
def write_tsv(path, fields, lines):
    q = safe_path(path)
    q.parent.mkdir(parents=True, exist_ok=True)
    with q.open('x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter='\t')
        w.writeheader()
        w.writerows(lines)
def cell_markdown(value):
    return str(value).replace('|','&#124;').replace('\r',' ').replace('\n',' ')
def read_cell_markdown(value):
    return value.replace('\\|','|').replace('&#124;','|')
def check_no_rank(text):
    for number,line in enumerate(text.splitlines(),1):
        m=re.search('(?i)\\branks?\\b|\\brank_\\w+|ordinal number|^\\s*\\d+[.)]\\s',line)
        if m:raise ValueError('line '+str(number)+' : rank or ordinal number forbidden in the delivery; use bullets')
def read_queue(path):
    check_no_rank(safe_path(path).read_text(encoding='utf-8'))
    lines = read_tsv(path, QUEUE_FIELDS)
    from fact_classes import CLASSES, order
    ids=set()
    for r in lines:
        if not r['mechanism'].strip() or r['mechanism'] in ids or r['class'] not in CLASSES:
            raise ValueError('empty/duplicate mechanism or unknown class')
        ids.add(r['mechanism'])
    return sorted(lines,key=order)
def ranked_list(lines):
    def cell(s):
        return ' '.join(s.split()).replace('|', '\\|').replace('<', '&lt;').replace('>', '&gt;')
    from fact_classes import CLASSES, order
    text='# List by class of facts\n\n'
    for class_ in CLASSES:
        rows=sorted((r for r in lines if r['class']==class_),key=order)
        if not rows:continue
        text+='## '+class_+'\n\n| '+' | '.join(QUEUE_FIELDS)+' |\n| '+' | '.join(['---']*len(QUEUE_FIELDS))+' |\n'
        text+=''.join('| '+' | '.join(cell(r[c]) for c in QUEUE_FIELDS)+' |\n' for r in rows)+'\n'
    check_no_rank(text)
    return text
if __name__ == '__main__':
    import argparse
    Parser(description=__doc__).parse_args()
