#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'merge_tally.py GRID.tsv CORRECTIONS.tsv NEW_DIR --mechanism M... Replace specified mechanisms across ALL historical cases. Archive replaced rows and preserve all others verbatim. Check the output with tally.py, then repeat excerpts, support and fact classes.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import read_tsv, write_tsv, safe_path, write_json
from evidence import reference
def main():
    p=Parser(description=__doc__)
    for n in ('grid','corrections','output'):p.add_argument(n,type=Path)
    p.add_argument('--mechanism',action='append',required=True)
    a=p.parse_args()
    try:
        g=read_tsv(a.grid,['case_id','mech_id','status','excerpt_id','note'])
        c=read_tsv(a.corrections,list(g[0]))
        q=safe_path(a.output)
        if q.exists() or q.is_relative_to(safe_path(a.grid)) or q.is_relative_to(safe_path(a.corrections)):raise ValueError('destination new required')
        mechanisms=set(a.mechanism)
        retired=[r for r in g if r['mech_id'] in mechanisms]
        if {r['mech_id'] for r in retired}!=mechanisms:raise ValueError('unknown mechanism')
        def key(r):return r['case_id'],r['mech_id']
        if len({key(r) for r in g})!=len(g) or len({key(r) for r in c})!=len(c):raise ValueError('pair double')
        if {key(r) for r in c}!={key(r) for r in retired}:raise ValueError('repeat all cases of every touched mechanism; no unexpected items')
        replacement={key(r):r for r in c}
        new=[replacement.get(key(r),r) for r in g]
        q.mkdir(parents=True)
        write_tsv(q/'GRID.tsv',list(g[0]),new)
        write_tsv(q/'REPLACED.tsv',list(g[0]),retired)
        write_json(q/'TALLY-REVALIDATION.json',dict(mechanisms=sorted(mechanisms),grid_before=reference(a.grid),corrections=reference(a.corrections),grid_rebuilt=reference(q/'GRID.tsv')))
        print(len(c),'pairs replaced, old rows preserved')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
