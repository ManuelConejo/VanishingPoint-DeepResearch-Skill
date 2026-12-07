#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Write HANDOVER.md by calling clock.py at write time. handover.py HANDOVER.md --step ID --done TEXT --next TEXT --missions TEXT. Append a dated log entry and preserve previous entries; no network.'
import sys, argparse, subprocess, shutil, hashlib, json, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path
def main():
    p=Parser(description=__doc__)
    p.add_argument('output',type=Path)
    for n in ('step','done','next','missions'):p.add_argument('--'+n,required=True)
    p.add_argument('--status',choices=('open','closed'),help='explicit dated status, latest takes precedence')
    p.add_argument('--deliver-to',type=Path,help='copy after closure into the work package')
    p.add_argument('--assembly',type=Path,help='JSON receipt of the compliant candidate')
    p.add_argument('--max-pointer-share',type=float)
    a=p.parse_args()
    try:
        d=safe_path(a.output)
        d.parent.mkdir(parents=True,exist_ok=True)
        from steps import check_end_step
        if a.status!='closed':check_end_step(d.parent,a.step,a.max_pointer_share)
        if a.deliver_to or (a.status=='closed' and (d.parent/'CAMPAIGN-BUDGET.json').exists()):
            from final_state import check_candidate,check_counts
            if a.status!='closed' or not a.deliver_to or not a.assembly:raise ValueError('closure: --status closed, --deliver-to and --assembly required; assemble the candidate before closing')
            check_candidate(a.assembly,a.deliver_to)
            check_counts(d.parent,a.deliver_to)
        with d.open('a',encoding='utf-8') as f:
            time=subprocess.check_output([sys.executable,'-I',str(Path(__file__).with_name('clock.py'))],text=True).strip()
            if a.status:f.write('\nStatus: '+a.status+'\n')
            f.write('\n## '+time+' — '+a.step+'\n\nDone : '+a.done+'\n\nNext : '+a.next+'\n\nMissions : '+a.missions+'\n')
        if a.deliver_to:
            q=safe_path(a.deliver_to)
            q.mkdir(parents=True,exist_ok=True)
            if q/'HANDOVER.md'!=d:shutil.copyfile(d,q/'HANDOVER.md')
            (q/'CLOSURE.json').write_text(json.dumps(dict(assembly=__import__('os').path.relpath(a.assembly.absolute(),d.parent),assembly_sha256=hashlib.sha256(a.assembly.read_bytes()).hexdigest(),handover_sha256=hashlib.sha256(d.read_bytes()).hexdigest(),date_utc=time),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        return 0
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        from diagnostics import diagnostics
        print('REFUSED :',diagnostics(a.output,1,'closure',str(e),'assemble, close then copy the handover with --deliver-to'),file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
