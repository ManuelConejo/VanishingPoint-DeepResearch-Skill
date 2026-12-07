#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Register without launching: missions.py ACTION DIR --register MISSIONS.tsv. Actions: register (after prepare.py), depart (observed start), receive (observed end and descendants stopped by host). One attempt per folder. register: --max-words N (default 900), required private --names LIST; check the copy with check_outgoing.py under an unprivileged identity. --track code or papers and --reason for search; host checks budget and confinement. depart: recheck name guard, cap and hashes before attesting start. receive: --code N --stop-confirmed; collect even after failure, check names and TSV, record actual return. Neither launch nor stop agent processes. Input: prepared folder with manifest, brief, inputs and reply. Output: MISSIONS.tsv, STARTS, FINISHED, intake and manifest, track mix for search.'
import sys, argparse, csv, hashlib, json, subprocess, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path
from track_mix import prepare_search, finish_dir_search
def call(n,*args):
    p=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name(n+'.py')),*map(str,args)],capture_output=True,text=True)
    if p.returncode:raise ValueError(p.stderr or p.stdout)
    return p.stdout.strip()
def manifest(d):
    with (d/'MANIFEST.tsv').open(newline='') as f:rows=list(csv.DictReader(f,delimiter='\t'))
    if not rows:raise ValueError('manifest empty')
    for x in rows:
        q=Path(x['path'])
        if q.is_absolute() or '..' in q.parts:raise ValueError('path outside mission')
        if hashlib.sha256(safe_path(d/q).read_bytes()).hexdigest()!=x['sha256']:raise ValueError('hash differs')
def main():
    p=Parser(description=__doc__)
    p.add_argument('action',choices=['register','depart','receive'])
    p.add_argument('dir',type=Path)
    p.add_argument('--register',required=True,type=Path)
    p.add_argument('--names',required=True,type=Path)
    p.add_argument('--max-words',type=int,default=900)
    p.add_argument('--track',choices=['code','papers'])
    p.add_argument('--reason',default='')
    p.add_argument('--code',type=int)
    p.add_argument('--stop-confirmed',action='store_true')
    a=p.parse_args()
    try:
        d=safe_path(a.dir)
        register=safe_path(a.register)
        r=register.parent
        lock=safe_path(register.with_suffix('.lock')).open('a')
        __import__('fcntl').flock(lock,__import__('fcntl').LOCK_EX)
        if d.parent!=r/'missions':raise ValueError('mission under missions beside the register required')
        with register.open(newline='') if register.exists() else __import__('io').StringIO('') as f:rows=list(csv.DictReader(f,delimiter='\t'))
        states=[x['state'] for x in rows if x['mission']==d.name]
        if a.action=='register' and states:raise ValueError('attempt already registered; new folder required')
        if a.action=='depart' and states!=['submitted']:raise ValueError('mission not ready or already started')
        if a.action=='receive' and (not (d/'STARTS').is_file() or (d/'FINISHED').exists()):raise ValueError('start absent or already received')
        if a.action in ('register','depart'):
            manifest(d)
            call('brief',d/'PROMPT.txt','--check','--max-words',a.max_words)
            call('check_outgoing',a.names,d)
            if (d/'STARTS').exists() or (d/'FINISHED').exists():raise ValueError('folder already used')
        if a.action=='register':
            if a.track:prepare_search(r,d.name,a.track,a.reason)
            state='submitted'
            detail='search:'+a.track if a.track else 'check or production'
        elif a.action=='depart':
            with (d/'STARTS').open('x') as f:f.write(call('clock')+'\n')
            state, detail = 'command', 'start observed by host'
        else:
            if a.code is None or a.code<0 or not a.stop_confirmed:raise ValueError('real code and descendant termination required')
            call('collect',d/'reply',d/'intake','--manifest',d/'INTAKE.tsv')
            call('check_outgoing',a.names,d/'intake','--intake')
            with (d/'FINISHED').open('x') as f:f.write(str(a.code)+'\n')
            searches=r/'log/SEARCHES.json'
            if searches.exists() and d.name in json.loads(searches.read_text()):finish_dir_search(r,d.name,d/'reply')
            state='failure_broker' if a.code else 'receipt_a_check'
            detail='stop confirmed by host; rc='+str(a.code)
        new=not register.exists()
        with register.open('a',newline='') as f:
            w=csv.writer(f,delimiter='\t')
            if new:w.writerow(['date_utc','mission','state','detail'])
            w.writerow([call('clock'),d.name,state,detail])
        print(state)
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
if __name__=='__main__':raise SystemExit(main())
