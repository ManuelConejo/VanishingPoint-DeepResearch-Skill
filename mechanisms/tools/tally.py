#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I tally.py GRID.tsv CASES.tsv MECHANISMS.tsv EXCERPTS.tsv USAGE_OUTPUT.tsv [--counted-status present]. Read columns from TEMPLATE-GUIDED-TALLY.md: GRID case_id, mech_id, status, excerpt_id; CASES case_id, status (success, counter-case or not_measured); MECHANISMS mech_id; EXCERPTS excerpt_id. Exactly one row per (case, mechanism), with status present, partial, absent, contrary, or prescribed in typed mode. Require an existing excerpt_id for present, partial, contrary and prescribed. Accept prescribed explicitly or derive it from present plus brief kind; never count it as present. Output one row per mechanism: mech_id; success counts (present_successes, partial_successes, absent_successes, contrary_successes); counter-case counts; totals across all cases. N in present_in_N_successes is present_successes, never the total. --counted-status present (default and only allowed mode) keeps partial separate; partial never counts as presence. 4.5: --typed-evidence requires kind and read_by_program in GRID. A present brief or documentation counts as prescribed; partial requires code executing part of the procedure. Accept legacy grids with a warning for 4.4 compatibility only. Return 1 on any inconsistency. Excerpt existence proves no validity: also run check_excerpts.py before treating a grid as checked.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, write_tsv, index_unique, read_tsv, options_table, Path
from check_excerpts import read_excerpts
STATUSES = ('present', 'partial', 'absent', 'contrary')
KINDS = ('code executed by the system', 'prompt or text meant for a model', 'configuration', 'documentation')
class DocOnlyPartial(Refusal,ValueError):
    def __init__(self,message):Refusal.__init__(self,'partial_doc',message)
DOC_EXTENSIONS = ('.md','.rst','.txt','.adoc','.html','.htm','.pdf')
# These are names in studied repositories, rather than skill folders.
DOC_DIRS = ('docs','doc','documentation','prompts','instructions','consignes','plans','design')
def refuse_partial_doc(lines,excerpts,rules=None):
    rules=rules or dict(extensions=DOC_EXTENSIONS,dirs=DOC_DIRS)
    extensions={x.casefold() for x in rules['extensions']}
    dirs={x.casefold() for x in rules['dirs']}
    def doc(x):
        p=Path(x.get('path','').replace('\\','/').casefold())
        return p.suffix in extensions or bool(set(p.parts[:-1]) & dirs)
    errors=[]
    for n,x in enumerate(lines,2):
        if x.get('status')!='partial':continue
        ids=[x.get('excerpt_id','')]+[i.strip() for i in x.get('associated_excerpts','').split(';') if i.strip()]
        if ids and all(i in excerpts and doc(excerpts[i]) for i in ids):
            errors.append('line '+str(n)+' ('+x.get('case_id','?')+'/'+x.get('mech_id','?')+') : '+', '.join(excerpts[i]['path'] for i in ids))
    if errors:raise DocOnlyPartial('partial without executed code: '+' ; '.join(errors)+' ; design documents and advice = prescribed')
def refuse_briefs_partial(lines, path):
    mistakes=[f"line {n} ({x.get('case_id','?')}/{x.get('mech_id','?')}/{x.get('excerpt_id','?')})"
            for n,x in enumerate(lines,2) if x.get('kind')==KINDS[1] and x.get('status')=='partial' and x.get('excerpt_id')]
    if mistakes:
        raise Refusal('partial_brief',str(path)+' : '+', '.join(mistakes)+ ' : a brief is prescribed, never partial; '+str(len(mistakes))+
                    ' pairs ; migration explicit : correct explicitly the grid source GRID.tsv NEW_DIR')
def type_status(line):
    if not line['excerpt_id']:
        return line['status']
    kind, read_flag = line['kind'], line['read_by_program']
    if kind not in KINDS or read_flag not in ('yes', 'no'):
        raise Refusal('invalid_kind', 'evidence kind and read_by_program yes/no required')
    status = line['status']
    if status == 'prescribed' and kind not in (KINDS[1],KINDS[3]):
        raise Refusal('invalid_kind', 'prescribed reserved for briefs')
    if kind == KINDS[1] and status == 'partial':
        raise Refusal('partial_brief', 'a brief is prescribed, never partial')
    if status == 'present':
        if kind in (KINDS[1],KINDS[3]):
            return 'prescribed'
        if kind not in (KINDS[0], KINDS[2]) or read_flag != 'yes':
            return 'partial'
    return status
EXCERPT_REQUIRED = ('present', 'partial', 'contrary')
CASE_STATUSES = {'success': 'successes', 'counter-case': 'counter_case', 'not_measured': 'unmeasured_cases'}
COLUMNS = (['mech_id'] + [s + '_successes' for s in STATUSES] + [s + '_counter_case' for s in STATUSES] +
            [s + '_unmeasured_cases' for s in STATUSES] + list(STATUSES))
COUNTED_STATUS = 'present'
def main():
    p = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('grid','case','mechanisms','excerpts','output'):
        p.add_argument(name, type=Path)
    p.add_argument('--typed-evidence', action='store_true', help='require kind and read_by_program on every pair with an excerpt (4.5)')
    p.add_argument('--counted-status', choices=('present',), default=COUNTED_STATUS)
    p.add_argument('--doc-rules',type=Path,help='JSON : extensions and dirs documentary')
    options_table(p)
    a = p.parse_args()
    try:
        output = distinct_destination(a.output, [a.grid, a.case, a.mechanisms, a.excerpts])
        def read(path, fields):
            return read_tsv(path, fields, a.max_bytes, a.max_lines)
        case = index_unique(read(a.case, ['case_id', 'status']), 'case_id')
        for line in case.values():
            if line['status'] not in CASE_STATUSES:
                raise Refusal('unknown_case_status', 'expected case status: success, counter-case or not_measured')
        mechanisms = index_unique(read(a.mechanisms, ['mech_id']), 'mech_id')
        lines_excerpts = read_excerpts(a.excerpts, a.max_bytes, a.max_lines, fields=('excerpt_id',))
        if any('_error' in line for line in lines_excerpts):
            raise Refusal('invalid_schema', 'invalid excerpt width')
        excerpts = index_unique(lines_excerpts, 'excerpt_id')
        grid = read(a.grid, ['case_id','mech_id','status','excerpt_id'])
        refuse_briefs_partial(grid,a.grid)
        import json
        refuse_partial_doc(grid,excerpts,json.loads(a.doc_rules.read_text()) if a.doc_rules else None)
        with a.grid.open(encoding='utf-8') as f:
            header = f.readline().strip().split('\t')
        typed = a.typed_evidence or any(c in header for c in ('kind','read_by_program'))
        if typed and not {'kind','read_by_program'} <= set(header):
            raise Refusal('missing_kind', 'kind and read_by_program required in 4.5')
        if not typed:
            print('WARNING: format 4.4 without kind; counts unchecked for 4.5', file=sys.stderr)
        statuses = (*STATUSES, 'prescribed') if typed else STATUSES
        if not case or not mechanisms:
            raise Refusal('invalid_grid', 'non-empty case and mechanism reference sets required')
        seen = set()
        counts = {m: Counter() for m in mechanisms}
        for line in grid:
            c, m, status, excerpt = (line[k] for k in ('case_id','mech_id','status','excerpt_id'))
            if c not in case or m not in mechanisms:
                raise Refusal('unknown_pair', 'unknown case or mechanism')
            if (c,m) in seen:
                raise Refusal('duplicate_pair', 'duplicate case/mechanism pair')
            if status not in statuses:
                raise Refusal('unknown_status', 'unknown tally status')
            if (status in (*EXCERPT_REQUIRED, 'prescribed') and not excerpt) or (excerpt and excerpt not in excerpts):
                raise Refusal('missing_excerpt', 'required excerpt absent from the reference set')
            if typed:
                status = type_status(line)
            seen.add((c,m))
            counts[m][status + '_' + CASE_STATUSES[case[c]['status']]] += 1
            counts[m][status] += 1
        if len(seen) != len(case) * len(mechanisms):
            raise Refusal('incomplete_grid', 'missing case/mechanism pair')
        columns_typed = COLUMNS + ['prescribed_' + suffix for suffix in CASE_STATUSES.values()] + ['prescribed'] if typed else COLUMNS
        columns = [c for c in columns_typed if any(l['status'] == 'not_measured' for l in case.values()) or 'unmeasured_cases' not in c]
        write_tsv(output, columns, ([m, *[counts[m][k] for k in columns[1:]]] for m in mechanisms))
        print(len(seen), 'pairs checked;', sum(1 for l in case.values() if l['status'] == 'success'), 'successes,',
              sum(1 for l in case.values() if l['status'] == 'counter-case'), 'counter-case,',
              sum(1 for l in case.values() if l['status'] == 'not_measured'), 'unmeasured cases')
        return 0
    except (Refusal, OSError, ValueError, UnicodeError) as e:
        print('REFUSED [' + (e.code if isinstance(e, Refusal) else 'invalid_input') + '] : ' +
              (str(e) if isinstance(e, Refusal) else 'invalid input or output'), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
