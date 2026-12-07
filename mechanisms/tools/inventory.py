#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: inventory.py ROOT OUTPUT.tsv [--previous INVENTORY.tsv] [--papers]. Read all md/tsv/txt/json/jsonl text under ROOT, without links. Write occurrence TSV and OUTPUT.tsv.manifest.tsv, including files without numbers. Record relative paths, SHA256, section, line and claim/repetition. Limits: lexical FR/EN detection, no completeness guarantee. Keep a second full reading for implicit numbers, indefinite articles and tables. Ignore URLs, DOI, paper identifiers, W identifiers, leading list/section numbers and section references; retain other heading quantities and YAML values. --papers also includes indefinite articles, marked to triage. --previous marks exact unchanged excerpts even if the file changed; substantive verdicts never transfer automatically. IDs survive moving an unchanged line; after rewording, manually reconcile new IDs using --previous.'
import sys, argparse, csv, hashlib, pathlib, re
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
p=Parser(description=__doc__)
p.add_argument('root',type=pathlib.Path)
p.add_argument('output',type=pathlib.Path)
p.add_argument('--previous',type=pathlib.Path)
p.add_argument('--papers',action='store_true')
a=p.parse_args()
# Bilingual source-text patterns are data; preserve their original vocabulary.
words='zéro|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|quarante|cinquante|soixante|cent|cents|mille|millions?|milliards?|moitié|tiers|quart|double|triple|dizaines?|centaines?|zero|two|three|four|five|seven|eight|nine|ten|eleven|twelve|twenty|thirty|hundred|thousand|half'
if a.papers: words+='|un|une|one'
rx=re.compile('(?<![\\w-])(?:[+−-]?\\d+(?:[ \\u00a0\\u202f]\\d{3})*(?:[.,]\\d+)?\\s*(?:%|‰|€|\\$|USD|×)?|'+words+')(?!\\w)',re.I)
masked=re.compile('https?://\\S+|\\b10\\.\\d{4,9}/\\S+|\\bW\\d+\\b|\\b\\d{4}\\.\\d{4,5}(?:v\\d+)?\\b|\\[S\\d+\\]|\\bE-[\\w-]+|§\\s*[\\d.,–\\- ]+|\\b(?:sections?|tableaux?|tables?|figures?|annexes?|lignes?|pages?)\\s+\\d+(?:[.,–-]\\d+)*',re.I)
def digest(t): return hashlib.sha256(t.encode()).hexdigest()
retired={}
if a.previous:
    with a.previous.open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f,delimiter='\t'): retired.setdefault((r['file'],r['excerpt'],r['value_and_unit']),[]).append(r['occurrence_id'])
cols=['occurrence_id','claim_id','file','version_sha256','section_or_field','marker','excerpt','value_and_unit','input_doing_authority','repetition_of','batch','state']
rows, manifest, first, seen = [], [], {}, {}
for f in sorted(a.root.rglob('*')):
    if f.is_symlink(): raise ValueError('link forbidden')
    if not f.is_file() or f.suffix.lower() not in ('.md','.tsv','.txt','.json','.jsonl'): continue
    if f.resolve() in {a.output.resolve(),a.previous.resolve() if a.previous else None,pathlib.Path(str(a.output)+'.manifest.tsv').resolve()}: continue
    rel=str(f.relative_to(a.root))
    txt=f.read_text(encoding='utf-8')
    sha, section, count = digest(txt), '', 0
    for no,line in enumerate(txt.splitlines(),1):
        if line.startswith('#'): section=line.lstrip('# ').strip()
        text=re.sub('^\\s*\\d+[.)]\\s+','',line)
        text=re.sub('^(\\s*#{1,6}\\s+)\\d+(?:\\.\\d+)*[.)]\\s+','\\1',text)
        text=masked.sub(lambda m:' '*len(m.group()),text)
        if re.match('^\\s*(id|mechanism|request|goes_with|can_replace|in_tension_with):',text): continue
        for m in rx.finditer(text):
            val=m.group().strip()
            excerpt=line.strip()
            key=(rel,excerpt,val)
            rank=seen.get(key,0)
            seen[key]=rank+1
            previous=retired.get(key,[])
            oid=previous[rank] if rank<len(previous) else 'O-'+digest('\x00'.join(key)+':'+str(rank))[:20]
            aid='A-'+digest(re.sub('\\s+',' ',excerpt.casefold()))[:16]
            repetition=first.setdefault(aid,oid)
            rows.append([oid,aid,rel,sha,section,'line '+str(no),excerpt,val,'', '' if repetition==oid else repetition,'','unchanged since previous' if rank<len(previous) else 'to triage' if val.casefold() in ('un','une','one') else 'inventoried'])
            count+=1
    manifest.append([rel,sha,count])
with a.output.open('x',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t')
    w.writerow(cols)
    w.writerows(rows)
with pathlib.Path(str(a.output)+'.manifest.tsv').open('x',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t')
    w.writerow(['file','sha256','occurrences'])
    w.writerows(manifest)
print(len(rows),'occurrences ;',len(manifest),'files examined')
