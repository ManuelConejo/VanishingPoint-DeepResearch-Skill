#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: bibliography.py merge PREFIX BIBLIO.tsv...; resolve REQUESTS.tsv OUTPUT.tsv [--limit 5]. Merge seven columns: identifier, year, title, role, found_by, reading, contribution. New outputs: PREFIX-OBSERVATIONS.tsv, PREFIX-MERGE.tsv, PREFIX-LINKS.tsv; preserve observations and versions. Exact W, DOI, paper IDs or URLs; aliases only in the first field. Never merge by title alone. Exclude ambiguous multiple identities from the view; preserve out-of-field candidates without implicit confirmation. Resolution: identifier/year/title to candidates and verdicts to verify against records; one query per row, at most 5 per page, no retry, stop the service after an error; empty or ambiguous responses remain unresolved. Public interface; configured broker without implicit anonymous fallback; no keys displayed. Identity proves neither reading nor backing strength. Never overwrite output.'
import sys, argparse, csv, hashlib, json, os, pathlib, re, time, unicodedata, urllib.parse, urllib.request
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from access import open
COLS=['identifier','year','title','role','found_by','reading','contribution']
ROLES={'founding','central','variant','measure','critique','antecedent','neighbour'}
READINGS, CENTRAL = {'text', 'abstract', 'title'}, {'founding', 'central', 'measure', 'critique'}
def normalised(t):
    return ' '.join(re.findall('[^\\W_]+',unicodedata.normalize('NFKC',t).casefold()))
def identifiers(t):
    ids, versions = set(re.findall('\\bW\\d+\\b', t)), []
    for d in re.findall('\\b10\\.\\d{4,9}/[^\\s"<>|,;]+',t,re.I):
        d=urllib.parse.unquote(d).rstrip('.)]}').lower()
        if not d.startswith('10.48550/arxiv.'): ids.add('doi:'+d)
    ar='(?:arxiv\\.org/(?:abs|pdf|html)/|arxiv\\s*:\\s*|10\\.48550/arxiv\\.)(\\d{4}\\.\\d{4,5}|[a-z-]+(?:\\.[A-Z]{2})?/\\d{7})(v\\d+)?'
    for ident,v in re.findall(ar,t,re.I):
        ident=ident.lower()
        ids.add('arxiv:'+ident)
        versions.append(ident+v.lower())
    for u in re.findall('https?://[^\\s<>|]+',t):
        u=u.rstrip('.,;)]}')
        if not re.search('(?:openalex\\.org/W\\d+|doi\\.org/10\\.|arxiv\\.org/(?:abs|pdf|html)/)',u,re.I): ids.add('url:'+urllib.parse.urldefrag(u)[0])
    return ids,versions
def load(path,label):
    with open(path,encoding='utf-8',newline='') as f:
        r=csv.DictReader(f,delimiter='\t')
        if r.fieldnames != COLS: raise ValueError('7-column schema required: '+str(path))
        obs=[]
        for no,row in enumerate(r,2):
            if None in row or any(v is None for v in row.values()): raise ValueError('malformed line')
            txt=' '.join(row.values())
            all,_=identifiers(txt)
            ids,ver=identifiers(row['identifier'])
            public=ids
            candidates, status = all - ids, []
            if not public: status.append('identifier_public_absent_of_first_field')
            if row['role'] not in ROLES: status.append('role_invalid')
            if row['reading'] not in READINGS: status.append('reading_invalid')
            oid=label+':'+str(no)
            obs.append(dict(row, observation_id=oid, provenance=label, file=str(path), line=str(no),
                            ids=ids, versions=';'.join(ver), candidates_outside_field=' ; '.join(sorted(candidates)), alerts=';'.join(status)))
        return obs
def written(path,fields,lines):
    with open(path,'x',encoding='utf-8',newline='') as f:
        w=csv.writer(f,delimiter='\t')
        w.writerow(fields)
        w.writerows(lines)
def grouped(obs):
    parent={}
    def find(k):
        parent.setdefault(k,k)
        if parent[k]!=k: parent[k]=find(parent[k])
        return parent[k]
    for o in obs:
        keys=sorted(o['ids'])
        if not keys: keys=['local:'+hashlib.sha256((o['observation_id']+o['file']).encode()).hexdigest()[:16]]
        o['keys']=keys
        for k in keys: parent[find(k)]=find(keys[0])
    groups={}
    for o in obs: groups.setdefault(find(o['keys'][0]),[]).append(o)
    links, view = [], []
    for members in groups.values():
        keys=set(k for o in members for k in o['keys'])
        ambig=any(sum(k.startswith(pr) for k in keys)>1 for pr in ('W','doi:','arxiv:'))
        canon=min(keys,key=lambda k: (0 if k.startswith('W') else 1 if k.startswith('doi:') else 2 if k.startswith('arxiv:') else 3,k))
        state='ambiguous' if ambig else 'no_resolved' if canon.startswith('local:') else 'public'
        for o in members:
            o['canonical']=canon
            o['link_status']=state
        for k in sorted(keys): links.append([k,canon,state,'co-presence in an observation; to check'])
        if state=='public':
            ref=members[0]
            view.append([' ; '.join(sorted(keys)),*[ref[c] for c in COLS[1:]]])
    return obs,view,links
def merge(obs,prefix):
    obs,view,links=grouped(obs)
    fields=['observation_id','provenance','file','line','canonical','link_status','versions','candidates_outside_field','alerts']+COLS
    written(prefix+'-OBSERVATIONS.tsv',fields,([o[c] for c in fields] for o in obs))
    written(prefix+'-MERGE.tsv',COLS,view)
    written(prefix+'-LINKS.tsv',['alias','canonical','status','method'],links)
    return obs
def get(url):
    from _host import paper_request, paper_json
    with open(paper_request(url), timeout=30) as f: return paper_json(f)
def resolve(a):
    lines, service_unavailable = [], False
    with open(a.requests,encoding='utf-8',newline='') as f:
        r=csv.DictReader(f,delimiter='\t')
        if not set(['identifier','year','title']).issubset(r.fieldnames or []): raise ValueError('columns identifier/year/title required')
        for no,row in enumerate(r,2):
            raw=row['identifier']
            if service_unavailable:
                lines.append([no,raw,'','','','no_processes','service stopped after an error; resume separately'])
                continue
            ids,_=identifiers(raw)
            filt=None
            doi=next((x[4:] for x in sorted(ids) if x.startswith('doi:')),None)
            arxiv=next((x[6:] for x in sorted(ids) if x.startswith('arxiv:')),None)
            wid=next((x for x in sorted(ids) if x.startswith('W')),None)
            if wid: filt='ids.openalex:'+wid
            elif doi or arxiv: filt='doi:'+(doi or '10.48550/arxiv.'+arxiv)
            elif row['title']: filt='title.search:'+row['title']
            if not filt:
                lines.append([no,raw,'','','','no_resolved','no request possible'])
                continue
            url='https://api.openalex.org/works?'+urllib.parse.urlencode({'filter':filt,'per-page':a.limit,'select':'id,doi,title,publication_year'})
            try:
                time.sleep(0.6)
                d=get(url)
                candidates=d.get('results') or []
                exact=[c for c in candidates if (not row['title'] or normalised(c.get('title') or '')==normalised(row['title'])) and (not row['year'] or str(c.get('publication_year'))==row['year'])]
                unique=len(exact)==1 and (d.get('meta',{}).get('count',len(candidates))<=a.limit or doi or arxiv or wid)
                for c in candidates:
                    verdict='candidate_exact_a_check' if c in exact and unique else 'ambiguous' if c in exact else 'no_corresponding'
                    lines.append([no,raw,c.get('id',''),c.get('title',''),c.get('publication_year',''),verdict,'public record; check version'])
                if not candidates: lines.append([no,raw,'','','','no_resolved','no result'])
            except Exception as e:
                lines.append([no,raw,'','','','error',type(e).__name__])
                service_unavailable=True
    written(a.output,['line','form_raw','candidate_canonical','title','year','verdict','reserve'],lines)
def main():
    p=Parser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    f=sub.add_parser('merge')
    f.add_argument('prefix')
    f.add_argument('biblios',nargs='+')
    s=sub.add_parser('resolve')
    s.add_argument('requests')
    s.add_argument('output')
    s.add_argument('--limit',type=int,default=5)
    a=p.parse_args()
    if a.cmd=='resolve':
        if not 1<=a.limit<=5: p.error('limit between 1 and 5')
        resolve(a)
        return
    paths=a.biblios
    labels=[str(i+1) for i in range(len(paths))]
    obs=merge([o for path,label in zip(paths,labels) for o in load(path,label)],a.prefix)
if __name__=='__main__': main()
