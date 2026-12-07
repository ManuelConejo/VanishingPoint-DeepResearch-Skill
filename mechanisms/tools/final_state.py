#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Compute final state without network. final_state.py CAMPAIGN PACKAGE. CAMPAIGN-BUDGET.json: missions, register (MISSIONS.tsv), folders (missions), max_brief_words (900), and start_utc/duration_seconds for time exhausted. END.json: exact reason and reason_detail for a decided stop. Prepare COUNT-SUMMARY.json, FINAL-CORRECTIONS.json and the public summary. Does not close the campaign: assemble the candidate, close and copy with handover, then assemble --final. Verify evidence by content, never mtime.'
import sys, argparse, csv, datetime, hashlib, json, re, subprocess, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path, read_json
from diagnostics import diagnostics
def error(p,word,problem,action,line=1):
    raise ValueError(diagnostics(p,line,word,problem,action))
def table(p,fields):
    p=safe_path(p)
    with p.open(encoding='utf-8',newline='') as f:
        t=csv.DictReader(f,delimiter='\t')
        if not set(fields)<=set(t.fieldnames or []) or len(set(t.fieldnames))!=len(t.fieldnames):error(p,','.join(fields),'missing or duplicate columns','correct the TSV header')
        rows=list(t)
        for n,x in enumerate(rows,2):
            if None in x or any(v is None for v in x.values()):error(p,'TSV','invalid width','correct the columns',n)
        return rows
def relative(r,name):
    p=Path(name)
    if p.is_absolute() or '..' in p.parts:error(r,name,'path outside campaign','supply a relative path within the campaign')
    return safe_path(Path(r)/p)
def counts(campaign,package):
    r=safe_path(campaign)
    p=safe_path(package)
    config=read_json(r/'CAMPAIGN-BUDGET.json')
    cap=config['missions']
    if type(cap) is not int or cap<0:error(r/'CAMPAIGN-BUDGET.json','missions','invalid cap','supply a non-negative integer')
    register=relative(r,config.get('register','MISSIONS.tsv'))
    dirs=relative(r,config.get('dirs','missions'))
    log=table(register,['mission','state'])
    for n,x in enumerate(log,2):
        path=Path(x['mission'])
        if path.name!=x['mission']:
            declared=safe_path(path if path.is_absolute() else r/path)
            if declared!=dirs/path.name:error(register,x['mission'],'mission attached to another directory','attach the register to the folder actually submitted',n)
    ids={Path(x['mission']).name for x in log if x['state'] in ('submitted','reserve','command','end','recorded')}
    if any(not x['mission'].strip() for x in log):error(register,'mission','identifier empty','provide the mission')
    paths={x.name:x for x in dirs.iterdir() if x.is_dir()} if dirs.is_dir() else {}
    if set(paths)!=ids:error(register,','.join(sorted(ids^set(paths))) or 'mission','register and folders differ','reconcile every mission submission with its folder')
    finished=failures=in_progress=0
    for i,d in paths.items():
        end=d/'FINISHED'
        local=[x for x in log if Path(x['mission']).name==i and x['state']=='end']
        if end.exists():
            code=end.read_text(encoding='utf-8').strip()
            if code and not re.fullmatch('\\d+',code):error(end,code,'invalid end code','record the actual workstation return')
            if not (d/'STARTS').is_file():error(end,code,'end without a start','supply the actual start marker')
            bad=code not in ('','0')
            receipt=[x['state'] for x in log if Path(x['mission']).name==i and x['state'] in ('failure_broker','receipt_a_check')]
            if receipt and ((receipt[-1]=='failure_broker')!=bad):error(register,i,'return differs from DONE','reconcile the observed return and the register')
        elif local:
            detail=local[-1]['detail']
            codes=re.findall('(?:rc_chain|stop|collection)=(\\d+)',detail)
            if len(codes)!=3:error(register,i,'incomplete local end','record the three actual returns')
            bad=any(v!='0' for v in codes) or bool(re.search('rc_child=(?!0\\b|unknown\\b)\\S+',detail))
        else:
            in_progress+=1
            continue
        if bad:failures+=1
        else:finished+=1
    if len(ids)>cap:error(register,str(len(ids)),'mission cap exceeded','correct the summary and declare the overrun')
    def lines(n,fields):return table(p/n,fields) if (p/n).exists() else []
    seen=lines('mechanisms/SEEN.tsv',['repo'])
    codes, aliases = r / 'repos/CODES.tsv', {}
    if codes.exists():aliases={x['code']:x['repo'] for x in table(codes,['code','repo'])}
    repos={aliases.get(x['repo'],x['repo']) for x in seen if x['repo']}
    from check_excerpts import read_excerpts
    from _tools2 import Refusal
    try:excerpts=read_excerpts(p/'EXCERPTS.tsv',100000000,1000000,fields=('excerpt_id',)) if (p/'EXCERPTS.tsv').exists() else []
    except Refusal as e:error(p/'EXCERPTS.tsv','TSV',str(e),'correct the raw fields without CSV quoting')
    for x in excerpts:
        if '_error' in x:error(p/'EXCERPTS.tsv',x.get('excerpt_id','TSV'),'invalid width','correct the raw TSV fields',x['_line'])
    grid=lines('tally/GRID.tsv',['case_id','mech_id'])
    if len({x['excerpt_id'] for x in excerpts})!=len(excerpts):error(p/'EXCERPTS.tsv','excerpt_id','duplicate','deduplicate identifiers')
    if len({(x['case_id'],x['mech_id']) for x in grid})!=len(grid):error(p/'tally/GRID.tsv','case_id,mech_id','pair double','keep one row per pair')
    return dict(missions=len(ids),finished=finished,failures=failures,in_progress=in_progress,remaining=cap-len(ids),cap=cap,
                repos_read=len(repos),excerpts=len(excerpts),pairs=len(grid))
def check_reason(campaign,package,summary):
    r=Path(campaign)
    p=Path(package)
    f=r/'END.json'
    end=read_json(f)
    reason=end.get('reason')
    if reason=='mission budget exhausted':
        if summary['remaining'] or summary['in_progress']:error(f,reason,'missions remain or are active','use the actual reason; preserve the computed balance')
    elif reason=='time exhausted':
        c=read_json(r/'CAMPAIGN-BUDGET.json')
        try:
            start=datetime.datetime.fromisoformat(c['start_utc'])
            duration=c['duration_seconds']
            if start.tzinfo is None or not isinstance(duration,(int,float)) or not 0<duration<float('inf'):raise ValueError('invalid time')
            now=datetime.datetime.fromisoformat(subprocess.check_output([sys.executable,'-I',str(Path(__file__).with_name('clock.py'))],text=True).strip().replace('Z','+00:00'))
            if now<start+datetime.timedelta(seconds=duration):raise ValueError('deadline not reached')
        except (KeyError,ValueError,TypeError,OverflowError):error(f,reason,'deadline absent or not reached','supply actual start_utc and duration_seconds or use decided stop')
    elif reason=='computed stop':
        q=p/'mechanisms/CURVE.tsv'
        rows=table(q,['stop']) if q.exists() else []
        if not rows or rows[-1]['stop']!='true':error(f,reason,'last curve without a stop','recompute the curve or use decided stop')
    elif reason=='decided stop':
        if not end.get('reason_detail','').strip():error(f,reason,'decision reason absent','explain the closure choice')
    else:error(f,str(reason),'unknown or ambiguous end reason','choose mission budget exhausted, time exhausted, computed stop or decided stop')
    return end
def corrections(package):
    p, result = Path(package), []
    for q in sorted(p.rglob('REVIEW-ARBITRATION*.tsv')):
        confirmations, conf = q.parent / 'CONFIRMATIONS.tsv', {}
        if confirmations.exists():
            for x in table(confirmations,['remark_id','piece','excerpt','sha256','checker']):
                if x['remark_id'] in conf:error(confirmations,x['remark_id'],'confirmation double','keep one confirmation per remark')
                conf[x['remark_id']]=x
        rows, ids = table(q, ['remark_id', 'decision', 'piece', 'excerpt']), set()
        for n,x in enumerate(rows,2):
            if x['remark_id'] in ids:error(q,x['remark_id'],'remark double','keep one arbitration per remark',n)
            ids.add(x['remark_id'])
            if x['decision'] not in ('corrected','withdrawn'):continue
            c, confirmation = conf.get(x['remark_id']), 'not confirmed'
            if c:
                target=relative(p,c['piece'])
                if not c['checker'].strip() or not c['excerpt'].strip() or c['excerpt'] not in target.read_text(encoding='utf-8') or hashlib.sha256(target.read_bytes()).hexdigest()!=c['sha256']:
                    error(confirmations,x['remark_id'],'confirmation absent or stale','have the corrected evidence reread and cite its passage with a hash')
                from review import confirm_scope
                target_exact=(c['piece']==x['piece'] and c.get('corrected_sentence')==x['excerpt'])
                if target_exact and confirm_scope(c,p):confirmation='confirmed by '+c['checker']
            result.append(dict(register=q.relative_to(p).as_posix(),remark_id=x['remark_id'],decision=x['decision'],piece=x['piece'],excerpt=x['excerpt'],confirmation=confirmation))
        if set(conf)-ids:error(confirmations,','.join(sorted(set(conf)-ids)),'confirmation without a remark','attach each confirmation to its arbitration')
    return result
def render_summary(summary,end,mods):
    text='\n<!-- FINAL-STATE:start -->\n\n## Computed counts\n\n'+'\n'.join(f'- COUNT:{k}={v}' for k,v in summary.items())+'\n\nReason of end : '+end['reason']+'. '+end.get('reason_detail','')+'\n\n## Corrections after final review\n\n'+str(sum(x['confirmation']=='not confirmed' for x in mods))+' unconfirmed corrections.\n\n'
    text+='\n'.join('- '+x['register']+' / '+x['remark_id']+' : '+x['decision']+' ; '+x['piece']+' ; '+x['confirmation'] for x in mods) if mods else 'No correction recorded after final review.'
    return text+'\n\n<!-- FINAL-STATE:end -->\n'
def summary_name(r,p):return 'CAMPAIGN-SUMMARY.md'
def pieces_accounting(campaign):
    r=Path(campaign)
    budget=read_json(r/'CAMPAIGN-BUDGET.json')
    register=relative(r,budget.get('register','MISSIONS.tsv'))
    dirs, missions = relative(r, budget.get('dirs', 'missions')), {}
    if dirs.exists():
        for d in sorted(dirs.iterdir()):
            if not d.is_dir():continue
            missions[d.name]={n:safe_path(d/n).read_text(encoding='utf-8') for n in ('STARTS','FINISHED') if (d/n).exists()}
    return dict(budget=budget,end=read_json(r/'END.json'),register=table(register,['mission','state']),missions=missions,
                hashes={q.relative_to(r).as_posix():hashlib.sha256(safe_path(q).read_bytes()).hexdigest() for q in (r/'CAMPAIGN-BUDGET.json',r/'END.json',register)})
def prepare(campaign,package):
    r=Path(campaign)
    p=Path(package)
    cumulative=p
    from clock import check_messages
    check_messages(r)
    b=counts(r,cumulative)
    end=check_reason(r,cumulative,b)
    mods=corrections(cumulative)
    for name,object in (('COUNT-SUMMARY.json',b),('FINAL-CORRECTIONS.json',mods),('SOURCE-ACCOUNTING.json',pieces_accounting(r))):
        q=p/name
        if q.exists():
            previous=p/'retired'
            previous.mkdir(exist_ok=True)
            q.rename(previous/(q.stem+'-'+hashlib.sha256(q.read_bytes()).hexdigest()[:12]+q.suffix))
        q.write_text(json.dumps(object,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    q=p/summary_name(r,p)
    text=q.read_text(encoding='utf-8') if q.exists() else '# What the campaign contributed\n'
    text=re.sub('\\n<!-- FINAL-STATE:start -->.*?<!-- FINAL-STATE:end -->\\n','',text,flags=re.S)
    q.write_text(text+render_summary(b,end,mods),encoding='utf-8')
    return b
def check_counts(campaign,package):
    r=Path(campaign)
    p=Path(package)
    cumulative=p
    b=counts(r,cumulative)
    delivered=read_json(p/'COUNT-SUMMARY.json')
    for k in set(b)|set(delivered):
        if b.get(k)!=delivered.get(k):error(p/'COUNT-SUMMARY.json',k,'announced count differs from the calculation','regenerate the summary from the register and folders')
    if b['in_progress']:error(p/'COUNT-SUMMARY.json','in_progress','missions still active','close and collect missions before closure')
    end=check_reason(r,cumulative,b)
    mods=corrections(cumulative)
    if read_json(p/'SOURCE-ACCOUNTING.json')!=pieces_accounting(r):error(p/'SOURCE-ACCOUNTING.json','accounting','stale accounting evidence','regenerate evidence from the register and folders')
    if read_json(p/'FINAL-CORRECTIONS.json')!=mods:error(p/'FINAL-CORRECTIONS.json','corrections','stale list','regenerate the corrections summary')
    q=p/summary_name(r,p)
    if render_summary(b,end,mods) not in q.read_text(encoding='utf-8'):error(q,'FINAL-STATE','incomplete or stale summary','regenerate counts and corrections')
    for q in [p/'INDEX.md',p/'HANDOVER.md',r/'HANDOVER.md',p/summary_name(r,p)]:
        if not q.exists():continue
        text, offset = q.read_text(encoding='utf-8'), 0
        if q.name=='HANDOVER.md':
            points=list(re.finditer('^## ',text,re.M))
            if points:
                offset=text.count('\n',0,points[-1].start())
                text=text[points[-1].start():]
        for n,line in enumerate(text.splitlines(),1+offset):
            for k,v in re.findall('COUNT:([a-z_]+)=(\\d+)',line):
                if k not in b or b[k]!=int(v):error(q,k,'announced count differs from the calculation','correct with the computed count',n)
            for m_count in re.finditer('(?<![\\d/])(\\d+)\\s+missions\\b',line):
                if int(m_count[1])!=b['missions']:error(q,m_count[0],'mission count differs from the calculation','correct with the computed count',n)
            m=re.search('(\\d+)\\s*/\\s*(\\d+)\\s+(?:missions|assigned|completed|spent)',line)
            if m and (int(m[1])!=b['missions'] or int(m[2])!=b['cap']):error(q,m[0],'mission count differs from the calculation','correct the announced summary',n)
    return b
def check_handover(campaign,package):
    r=Path(campaign)
    p=Path(package)
    work=r/'HANDOVER.md'
    delivered=p/'HANDOVER.md'
    for q in (work,delivered):
        t=safe_path(q).read_text(encoding='utf-8')
        statuses=re.findall('^Status:\\s*(\\w+)\\s*$',t,re.M)
        if not statuses or statuses[-1]!='closed':error(q,'Status','handover open or without closure','close after assembly then copy the latest handover')
    if work.read_bytes()!=delivered.read_bytes():error(delivered,'HANDOVER','handover stale relative to work','copy the exact closure handover')
def check_candidate(report,package):
    ref=read_json(report)
    p=Path(package)
    if ref.get('final') or not ref.get('compliant') or not ref.get('files'):error(report,'compliant','prior assembly absent','assemble a compliant candidate without --final')
    observed={x.relative_to(p).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob('*') if x.is_file() and x.relative_to(p).as_posix() not in ('HANDOVER.md','CLOSURE.json')}
    expected={k:v for k,v in ref['sources'].items() if k not in ('HANDOVER.md','CLOSURE.json')}
    if 'dirs' in ref and sorted(q.relative_to(p).as_posix() for q in p.rglob('*') if q.is_dir())!=ref['dirs']:error(report,'dirs','candidate stale after folder changes','redo the assembly before of close')
    if observed!=expected:error(report,'sources','candidate stale after correction','redo the assembly before of close')
    return ref
def final_check(campaign,package,source_raw=None):
    r=Path(campaign)
    p=Path(package)
    check_handover(r,p)
    b=check_counts(r,p)
    closure=read_json(p/'CLOSURE.json')
    if closure.get('handover_sha256')!=hashlib.sha256((p/'HANDOVER.md').read_bytes()).hexdigest():error(p/'CLOSURE.json','handover_sha256','stale closure','repeat closure and its copy')
    report=Path(closure['assembly'])
    if not report.is_absolute():report=r/report
    if hashlib.sha256(report.read_bytes()).hexdigest()!=closure['assembly_sha256']:error(p/'CLOSURE.json','assembly','receipt replaced','repeat assembly and closure')
    check_candidate(report,source_raw or p)
    return b
def main():
    p=Parser(description=__doc__)
    p.add_argument('campaign',type=Path)
    p.add_argument('package',type=Path)
    a=p.parse_args()
    try:
        prepare(a.campaign,a.package)
        print('Summary computed; assemble before closure.')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:
        print('REFUSED : '+diagnostics(a.campaign,1,'final state',str(e),'restore the indicated evidence then recompute'),file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
