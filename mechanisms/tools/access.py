#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Shared access lock for all transports, persisted in SKILL_WORK. access.py resume URL DECISION.json [--work DIR]. The decision contains service, utc_date, decision=resume and reason. No automatic unlocking.'
import sys, argparse, fcntl, datetime, hashlib, json, math, os, subprocess, urllib.error, urllib.parse, urllib.request, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, Path
class AccessLock(Refusal,ValueError):
    def __init__(self,message):Refusal.__init__(self,'service_locked',message)
def root(work=None):return Path(work or os.environ.get('SKILL_WORKDIR') or Path.cwd()).absolute()
def service(url):
    if hasattr(url,'full_url'):url=url.full_url
    u=urllib.parse.urlsplit(url)
    h=(u.hostname or '').lower()
    if not h:raise ValueError('service absent')
    if h in ('api.github.com','github.com','codeload.github.com','raw.githubusercontent.com'):h='github.com'
    if h in ('export.arxiv.org','arxiv.org'):h='arxiv.org'
    return h+(':'+str(u.port) if u.port else '')
def lock_path(url,work=None):return root(work)/'.access-locks'/(hashlib.sha256(service(url).encode()).hexdigest()+'.json')
def check(url,work=None):
    if lock_path(url,work).exists():
        record(url, 'skipped', 'access_lock', work=work)
        raise AccessLock('service access lock '+service(url)+' ; variable '+variable(url)+' ; written, dated decision required')
def note_refusal(url,status,headers=None,work=None):
    try:
        pause=float((headers or {}).get('Retry-After','nan'))
        readable=math.isfinite(pause) and pause>=0
    except (ValueError,TypeError):readable=False
    if status!=403 and not (status==429 and not readable):return
    p=lock_path(url,work)
    p.parent.mkdir(parents=True,exist_ok=True)
    time=subprocess.check_output([sys.executable,'-I',str(Path(__file__).with_name('clock.py'))],text=True).strip()
    try:
        with p.open('x') as f:json.dump(dict(service=service(url),status=status,date_utc=time),f)
    except FileExistsError:pass
def variable(url):
    host = service(url).split(':')[0]
    return {'github.com': 'VP_GITHUB_TOKEN', '127.0.0.1': 'VP_GITHUB_TOKEN',
            'api.openalex.org': 'OPENALEX_KEY'}.get(host, '')

def record(url, status, reason='', work=None, **fields):
    """Append names and fixed outcome codes only; never URLs, headers or errors."""
    allowed = {'variable', 'engine', 'track', 'candidates'}
    entry = dict(service=service(url), status=status, reason=reason,
                 variable=variable(url), **{'date_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()})
    entry.update({k: v for k, v in fields.items() if k in allowed})
    p = root(work) / 'access-requests.jsonl'
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    if status in ('skipped', 'degraded'):
        print(json.dumps({k: entry[k] for k in ('service', 'status', 'reason', 'variable')}), file=sys.stderr)

def open(url,*args,work=None,transport=None,**kwargs):
    from _host import sc, credential
    from _tools2 import Refusal
    check(url,work)
    req = url if hasattr(url, 'full_url') else urllib.request.Request(url)
    name, token = credential(req.full_url)
    if name and not token:
        record(req, 'degraded', 'credential_missing', work=work, variable=name)
    headers = dict(req.header_items())
    # Detect placeholders even if the broker was disabled after key resolution.
    placeholders = sc.kb.PH_RE.search(req.full_url) or any(sc.kb.PH_RE.search(str(v)) for v in headers.values())
    try:
        if placeholders:
            if not sc.kb.active():
                raise Refusal('broker_unavailable', 'VP_KEY_BROKER unavailable; variable '+name)
            response = sc.kb.open_request(req)
        else:
            if os.environ.get('VP_OFFLINE') == '1' and urllib.parse.urlsplit(getattr(url, 'full_url', url)).hostname != '127.0.0.1':
                record(url, 'skipped', 'offline', work=work)
                raise Refusal('offline', 'offline: service skipped; variable '+variable(url))
            response = (transport or urllib.request.urlopen)(url,*args,**kwargs)
        record(req, 'active', work=work)
        return response
    except urllib.error.HTTPError as e:
        note_refusal(url,e.code,e.headers,work)
        record(req, 'skipped', 'service_refusal_HTTP_'+str(e.code), work=work)
        raise
    except Exception:
        record(req, 'skipped', 'transport_unavailable', work=work)
        raise
def resume(url,decision,work=None):
    p=lock_path(url,work)
    previous=json.loads(p.read_text())
    d=json.loads(Path(decision).read_text())
    try:
        date=datetime.datetime.fromisoformat(d['date_utc'].replace('Z','+00:00'))
        start=datetime.datetime.fromisoformat(previous['date_utc'].replace('Z','+00:00'))
        valid=(date.tzinfo is not None and date>=start and d['service']==service(url) and d['decision']=='resume' and d['reason'].strip())
    except (KeyError,ValueError,TypeError):valid=False
    if not valid:raise ValueError('written, dated, reasoned handover decision required for this service')
    retired=p.parent/'retired'
    retired.mkdir(exist_ok=True)
    ident=hashlib.sha256(Path(decision).read_bytes()).hexdigest()[:16]
    target=retired/(p.stem+'-'+ident+'.json')
    if target.exists():raise ValueError('handover decision already used')
    (retired/(ident+'-decision.json')).write_text(json.dumps(d,ensure_ascii=False)+'\n')
    p.rename(target)
if __name__=='__main__':
    p=Parser(description=__doc__)
    p.add_argument('action',choices=['resume'])
    p.add_argument('url')
    p.add_argument('decision',type=Path)
    p.add_argument('--work',type=Path)
    a=p.parse_args()
    try:
        resume(a.url,a.decision,a.work)
        print('Decision recorded; lock moved into retired/.')
    except (OSError,ValueError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
