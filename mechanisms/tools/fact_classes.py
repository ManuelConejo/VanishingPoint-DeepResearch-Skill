#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Compute fact classes without voting. fact_classes.py DIR QUEUE.tsv. Evidence: judgment/CANDIDATES.tsv and DECISIONS.tsv, tally/GRID.tsv, SAMPLE.tsv, SUPPORT-OPINIONS.tsv, SUPPORT.json, EXCERPTS.tsv, EXCERPT-CHECK.json and MEASURES.tsv (header-only accepted). MIN_SYSTEMS=2, configurable with --min-systems; attach parameters to output.'
import sys, argparse, csv, hashlib, json, re, unicodedata, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, Path
from common_v4 import safe_path, write_json, write_tsv, read_json, read_tsv, QUEUE_FIELDS, ranked_list
from tally import type_status
MIN_SYSTEMS=2
CLASSES=('coded in several systems, support validated', 'coded in one system, support validated',
         'coded below the several-systems threshold, support validated',
         'coded, support not validated','backed by papers only','prescribed only','neither coded nor prescribed', 'support contested','discarded')
NO_SHEET={'support contested','discarded'}
def hash(p):return hashlib.sha256(safe_path(p).read_bytes()).hexdigest()
def table(p,fields):
    with safe_path(p).open(encoding='utf-8',newline='') as f:
        l=csv.DictReader(f,delimiter='\t')
        if not set(fields)<=set(l.fieldnames or []) or len(set(l.fieldnames))!=len(l.fieldnames):raise ValueError('missing or duplicate columns: '+str(p))
        rows=list(l)
        for n,r in enumerate(rows,2):
            if None in r or any(v is None for v in r.values()):raise ValueError(str(p)+' : line '+str(n)+' : malformed line')
        return rows
def index(rows,key):
    if any(not r[key].strip() for r in rows) or len({r[key] for r in rows})!=len(rows):raise ValueError('empty or duplicate identifiers: '+key)
    return {r[key]:r for r in rows}
def alphabet(s):return unicodedata.normalize('NFKD',s).casefold()
def order(r):return CLASSES.index(r['class']),alphabet(r['name']),r['mechanism']
def data(root):
    r=safe_path(root)
    candidates=index(read_tsv(r/'judgment/CANDIDATES.tsv',['id','neutral_description','pieces','seen_in','what_to_measure']),'id')
    if any(not c[k].strip() for c in candidates.values() for k in ('neutral_description','pieces','seen_in','what_to_measure')):raise ValueError('candidate incomplete, including seen_in')
    decisions=index(read_tsv(r/'judgment/DECISIONS.tsv',['mechanism','decision','reason','judges_opinions']),'mechanism')
    if set(candidates)!=set(decisions):raise ValueError('decision set differs from candidates')
    if any(d['decision'] not in ('keep','discard') or not d['reason'].strip() or not d['judges_opinions'].strip() for d in decisions.values()):raise ValueError('invalid decision')
    g=read_tsv(r/'tally/GRID.tsv',['case_id','mech_id','status','excerpt_id','kind','read_by_program'])
    from tally import refuse_briefs_partial
    try:refuse_briefs_partial(g,r/'tally/GRID.tsv')
    except Refusal as e:raise ValueError(str(e)) from None
    pairs=set()
    for x in g:
        pair=x['case_id'],x['mech_id']
        if pair in pairs or not x['case_id'].strip() or x['mech_id'] not in candidates:raise ValueError('unknown, empty or duplicate pair')
        pairs.add(pair)
        if x['status'] not in ('present','prescribed','partial','absent','contrary'):raise ValueError('status unknown')
        if x['status']!='absent' and not x['excerpt_id'].strip():raise ValueError('excerpt required')
        try:x['status']=type_status(x)
        except Refusal as e:raise ValueError(str(e)) from None
    report=read_json(r/'EXCERPT-CHECK.json')
    if report.get('excerpts_sha256')!=hash(r/'EXCERPTS.tsv'):raise ValueError('excerpt check absent or stale')
    from evidence import check_reference
    if 'sources' not in report or (not report['sources'] and any(x.get('present') for x in report.get('excerpts',[]))):raise ValueError('check source evidence absent')
    for ref in report['sources']:check_reference(ref,r)
    from check_excerpts import read_excerpts
    e=index(read_excerpts(r/'EXCERPTS.tsv',100000000,1000000),'excerpt_id')
    from tally import refuse_partial_doc
    refuse_partial_doc(g,e)
    checks=index(report.get('excerpts',[]),'excerpt_id')
    if set(checks)!=set(e) or report.get('errors'):raise ValueError('incomplete excerpt check')
    lost={k for k,v in checks.items() if v.get('present') is not True or 'error' in v}
    if any(x['excerpt_id'] and x['excerpt_id'] not in e for x in g):raise ValueError('excerpt outside the reference set')
    support=read_json(r/'tally/SUPPORT.json')
    for name,field in (('SAMPLE.tsv','sha256_draw'),('SUPPORT-OPINIONS.tsv','sha256_opinion')):
        if support.get(field)!=hash(r/'tally'/name):raise ValueError('stale support check: '+name)
    draw=read_tsv(r/'tally/SAMPLE.tsv',['mech_id','excerpt_id','status'])
    opinion=read_tsv(r/'tally/SUPPORT-OPINIONS.tsv',['mech_id','excerpt_id','opinion','reason'])
    from support import compute
    summary=compute(draw,opinion,support['SUPPORT_THRESHOLD'])
    for k in ('share_supporting','redo','touched','total','supports','by_status','breakdown','share_supporting_all','threshold_met','pairs_to_redo','incomplete_evidence','false_tallies_or_overbroad_mechanisms','check_limits'):
        if support.get(k)!=summary[k]:raise ValueError('support summary differs from opinions: '+k)
    grid_peers={(x['mech_id'],x['excerpt_id'],x['status']) for x in g if x['excerpt_id']}
    if any((x['mech_id'],x['excerpt_id'],x['status']) not in grid_peers for x in draw):raise ValueError('sample outside grid')
    if any(x.get('grid_sha256')!=support.get('grid_sha256') for x in draw):raise ValueError('sample history hash differs')
    from support import scope_opinion,QUESTIONS,coverage
    from evidence import check_reference
    for x in draw:
        if x.get('question')!=QUESTIONS[x['status']] or not x.get('context'):raise ValueError('support folder without a question or context: repeat the sample')
        c=json.loads(x['context'])
        if not c.get('sources') or not c.get('passage'):raise ValueError('incomplete support context')
        from support_folder import check_context
        check_context(c,r/'tally')
    claims=table(r/'SUPPORT-CLAIMS.tsv',['mech_id','excerpt_id','status']) if (r/'SUPPORT-CLAIMS.tsv').exists() else []
    for p in [r/'INDEX.md',*(r/'sheets').glob('*.md')]:
        if p.exists():
            claims.extend(dict(mech_id=m,excerpt_id=e,status=st) for m,e,st in re.findall('\\[backing:([^:\\]]+):([^:\\]]+):(partial|prescribed|contrary)\\]',p.read_text(encoding='utf-8')))
    from assembly_v4 import yaml_of_template
    for p in (r/'sheets').glob('E-*.md'):
        t=p.read_text(encoding='utf-8')
        block=re.match('---\\r?\\n(.*?)\\r?\\n---',t,re.S)
        if not block:continue
        y=yaml_of_template(block[1])
        m=str(y.get('mechanism','')).removeprefix('MECHANISM-')
        if y.get('evidence')=='prescribed' or y.get('backing_kind')=='prescription':
            explicit=[x for x in claims if x['mech_id']==m and x['status']=='prescribed']
            if not explicit:claims.extend(dict(mech_id=m,excerpt_id=x['excerpt_id'],status='prescribed') for x in g if x['mech_id']==m and x['status']=='prescribed')
    if any((x['mech_id'],x['excerpt_id'],x['status']) not in grid_peers for x in claims):raise ValueError('claim outside grid')
    bad,sampled=scope_opinion(draw,opinion,claims)
    codes={x['mech_id'] for x in g if x['status']=='present'}
    checks_codes={x['mech_id'] for x in draw if x['status']=='present'}
    sampled-=(codes-checks_codes)
    coverage_current=coverage(g,draw)
    if support.get('grid_sha256')!=hash(r/'tally/GRID.tsv'):
        added={x['mech_id'] for x in coverage_current['not_checked']+coverage_current['cases_not_checked']}
        sampled-=added
    bad.update(x['mech_id'] for x in g if x['excerpt_id'] in lost)
    measures=table(r/'MEASURES.tsv',['mech_id','value','unit','source_read','confirmed_passage','excerpt_id'])
    passages_papers={}
    for q in r.glob('*PAPERS*.json'):
        passages_papers.update({x['excerpt_id']:x for x in read_json(q).get('confirmed_passages',[])})
    measures_ok=set()
    for x in measures:
        m=x['mech_id']
        if m and m not in candidates:raise ValueError('measure outside catalogue')
        paper=passages_papers.get(x['excerpt_id'],{})
        text=e.get(x['excerpt_id'],{}).get('text','') or paper.get('passage','')
        valid=(re.fullmatch('[-+]?\\d+(?:[.,]\\d+)?',x['value']) and x['unit'].strip()
                and (x['source_read']=='yes' or x['source_read']==paper.get('url')) and x['confirmed_passage']=='yes'
                and (x['excerpt_id'] in e or paper) and x['excerpt_id'] not in lost
                and __import__('measures').number_unit_present(x['value'],x['unit'],text)
                and (not m or paper or (m,x['excerpt_id']) in {(z['mech_id'],z['excerpt_id']) for z in g})
                and all(x.get(k,'').strip() for k in ('comparator','task','equal_budget')))
        if valid:measures_ok.add(m)
        elif m:bad.add(m)
        else:raise ValueError('invalid unattached measure: '+x['excerpt_id'])
    from measures import check_coverage
    passages=[]
    for q in r.glob('*PAPERS*.json'):
        passages.extend(read_json(q).get('confirmed_passages',[]))
    check_coverage(passages,measures)
    return candidates,decisions,g,bad,sampled,measures_ok
def compute(root,min_systems=MIN_SYSTEMS):
    if type(min_systems) is not int or min_systems<2:raise ValueError('MIN_SYSTEMS must be an integer >= 2')
    candidates,decisions,g,bad,sampled,measures=data(root)
    draw=table(Path(root)/'tally/SAMPLE.tsv',['mech_id','excerpt_id'])
    opinion=table(Path(root)/'tally/SUPPORT-OPINIONS.tsv',['mech_id','excerpt_id','opinion'])
    rejected={(x['mech_id'],x['excerpt_id']) for x in opinion if x['opinion']=='does not support'}
    checks={(a['mech_id'],a['excerpt_id']) for a in draw}
    opinion_ok={(x['mech_id'],x['excerpt_id']) for x in opinion if x['opinion']=='supports'}
    present_supported={x['mech_id'] for x in draw if x.get('status')=='present' and (x['mech_id'],x['excerpt_id']) in opinion_ok}
    report=read_json(Path(root)/'EXCERPT-CHECK.json') if (Path(root)/'EXCERPT-CHECK.json').exists() else {}
    papers={x['excerpt_id'] for x in report.get('excerpts',[]) if x.get('source_kind')=='page' and x.get('present')}
    rows=[]
    for m,c in candidates.items():
        lines=[x for x in g if x['mech_id']==m]
        codes={x['case_id'] for x in lines if x['status']=='present' and (m,x['excerpt_id']) not in rejected}
        prescribed={x['case_id'] for x in lines if x['status']=='prescribed'}-codes
        if codes and m not in present_supported:sampled.discard(m)
        support='contested' if m in bad else 'validated' if m in sampled else 'unchecked'
        d=decisions[m]
        if d['decision']=='discard':class_='discarded'
        elif support=='contested':class_='support contested'
        elif codes and support=='validated':
            class_=CLASSES[0] if len(codes)>=min_systems else CLASSES[1] if len(codes)==1 else CLASSES[2]
        elif codes:class_='coded, support not validated'
        elif any(x['excerpt_id'] in papers for x in lines) or papers & set(re.findall('[\\w-]+',c.get('pieces',''))):class_='backed by papers only'
        elif prescribed:class_='prescribed only'
        else:class_='neither coded nor prescribed'
        rows.append(dict(mechanism=m,name=c.get('name') or c['neutral_description'],**{'class': class_},
            codes=str(len(codes)),prescribed_only=str(len(prescribed)),support=support,
            measured_result='yes' if m in measures and support!='contested' else 'no',
            targeted_bottleneck=c.get('targeted_bottleneck','not supplied'),hypothesis=c['neutral_description'],
            evidence_and_limits='tally and checks; '+d['reason']+' ; unchecked pairs: '+str(sum((x['mech_id'],x['excerpt_id']) not in checks for x in lines if x['excerpt_id'])),seen_in=c['seen_in'],
            prerequisites=c.get('prerequisites','not supplied'),trial_cost=c.get('trial_cost','not established'),
            what_to_measure=c['what_to_measure'],judges_opinions=d['judges_opinions']))
    return sorted(rows,key=order)
def main():
    p=Parser(description=__doc__)
    p.add_argument('dir',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--min-systems',type=int,default=MIN_SYSTEMS)
    a=p.parse_args()
    try:
        rows=compute(a.dir,a.min_systems)
        q=safe_path(a.output)
        listing=q.with_name('LIST-BY-CLASS.md')
        param=q.with_name('CLASSES-PARAMETERS.json')
        if any(x.exists() for x in (q,listing,param)):raise ValueError('output exists; new folder required')
        from common_v4 import check_no_rank
        check_no_rank('\n'.join(str(v) for row in rows for v in row.values()))
        from support import coverage
        write_json(q.with_name('SUPPORT-COVERAGE.json'),coverage(read_tsv(a.dir/'tally/GRID.tsv',['mech_id','excerpt_id','status']),read_tsv(a.dir/'tally/SAMPLE.tsv',['mech_id','excerpt_id','status'])))
        write_tsv(q,QUEUE_FIELDS,rows)
        listing.write_text(ranked_list(rows),encoding='utf-8')
        write_json(param,dict(MIN_SYSTEMS=a.min_systems))
        print(len(rows),'mechanisms by fact class')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
