#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'UTC clock; write dated messages and their provenance receipt. clock.py [--message TEXT --out MESSAGES-TO-THE-PERSON.md --campaign DIR]'
import sys, argparse, datetime, hashlib, json, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
TIME=re.compile('(?<!\\d)([0-2]?\\d):([0-5]\\d)(?::([0-5]\\d))?')
ISO=re.compile('\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d(?:\\.\\d+)?(?:Z|[+-]\\d\\d:\\d\\d)')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def start_campaign(r):
    dates=[]
    r=Path(r)
    for p in (r/'HANDOVER.md',r/'MISSIONS.tsv',r/'CAMPAIGN-BUDGET.json'):
        if p.exists():
            dates.extend(datetime.datetime.fromisoformat(x.replace('Z','+00:00')) for x in ISO.findall(p.read_text()))
    return min(dates) if dates else None
def check_messages(root,file=None):
    r=Path(root)
    p=Path(file or r/'MESSAGES-TO-THE-PERSON.md')
    if not p.exists():return
    text=p.read_text()
    start=start_campaign(r)
    if start:
        for line in text.splitlines():
            dates=ISO.findall(line)
            if dates:
                if any(datetime.datetime.fromisoformat(x.replace('Z','+00:00'))<start for x in dates):raise ValueError('time before the logged start')
            else:
                for h,m,s in TIME.findall(line):
                    if (int(h),int(m),int(s or 0))<(start.hour,start.minute,start.second):raise ValueError('time before the logged start')
    q=r/'CLOCK-MESSAGES.jsonl'
    rec=[] if not q.exists() else [json.loads(x) for x in q.read_text().splitlines()]
    if any(hashlib.sha256(x['block'].encode()).hexdigest()!=x['sha256'] for x in rec):raise ValueError('clock receipt altered')
    if text!=''.join(x['block'] for x in rec):raise ValueError('time or message without a clock tool receipt')
def write_message(r,output,message):
    r=Path(r)
    p=Path(output)
    if TIME.search(message):raise ValueError('no manual time in the message; time added by the clock tool')
    check_messages(r,p)
    block='## '+now()+'\n\n'+message+'\n\n'
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('a') as f:f.write(block)
    with (r/'CLOCK-MESSAGES.jsonl').open('a') as f:f.write(json.dumps(dict(block=block,sha256=hashlib.sha256(block.encode()).hexdigest()),ensure_ascii=False)+'\n')
if __name__=='__main__':
    p=Parser(description=__doc__)
    p.add_argument('--message')
    p.add_argument('--out', dest='output',type=Path)
    p.add_argument('--campaign',type=Path,default=Path.cwd())
    a=p.parse_args()
    try:
        if a.message is not None:
            if not a.output:raise ValueError('--out required')
            write_message(a.campaign,a.output,a.message)
        else:print(now())
    except (OSError,ValueError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
