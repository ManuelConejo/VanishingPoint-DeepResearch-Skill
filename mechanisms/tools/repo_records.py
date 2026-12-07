#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I repo_records.py LIST.txt OUTPUT.tsv. One owner/project per line. Resume already written records without retries. Stop after three HTTP refusals for distinct repos; HTTP 401/403/429 access and rate refusals stop immediately. Set redirects aside in OUTPUT.discarded.tsv. Publish each success atomically.'
import sys, argparse, csv, os, tempfile, time, pathlib
sys.dont_write_bytecode=True
from urllib.parse import quote
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, read_tsv, read_bounded_bytes, positive, Path
from _interface41 import ERRORS, Interface, show_refusal, repo_name, options_interface
API_ADDRESS, MAX_REFUSALS, MAX_LINES = 'https://api.github.com/repos', 3, 100000
MAX_LIST_BYTES = 16 * 1024 * 1024
FIELDS = ('repo','description','language','licence','stars','last_push','size_kb','archive','derived')
def publish(output, lines):
    with tempfile.TemporaryDirectory(prefix='.records-', dir=output.parent) as temp:
        new = Path(temp)/'records.tsv'
        with new.open('w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(FIELDS)
            w.writerows(lines)
        os.replace(new, output)
def main():
    p = Parser(description=__doc__)
    p.add_argument('list', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--max-refusals', type=positive, default=MAX_REFUSALS)
    p.add_argument('--max-lines', type=positive, default=MAX_LINES)
    p.add_argument('--max-list-bytes', type=positive, default=MAX_LIST_BYTES)
    options_interface(p, API_ADDRESS)
    a = p.parse_args()
    try:
        output = distinct_destination(a.output, [a.list])
        names = list(dict.fromkeys(repo_name(n).lower() for n in read_bounded_bytes(a.list,a.max_list_bytes).decode('utf-8-sig').splitlines() if n))
        if len(names) > a.max_lines:
            raise Refusal('too_big', 'too many repos in the list')
        interface = Interface(a)
        interface.protect(a.list, output, interface.url, *names)
        lines, already = [], set()
        if output.exists():
            for line in read_tsv(output, FIELDS, a.max_list_bytes, a.max_lines):
                name = repo_name(line['repo']).lower()
                if name in already:
                    raise Refusal('invalid_handover', 'duplicate repo record')
                already.add(name)
                lines.append([interface.mask(line[c]) for c in FIELDS])
        refusal, calls, redirects = 0, 0, 0
        for name in names:
            if name in already:
                continue
            if calls:
                time.sleep(a.wait)
            calls += 1
            try:
                item = interface.json(interface.url.rstrip('/') + '/' + quote(name, safe='/'))
            except Refusal as e:
                status = getattr(e, 'status', None)
                if status is not None and 300 <= status < 400:
                    redirects += 1
                    note=output.with_suffix('.discarded.tsv')
                    with note.open('a',encoding='utf-8') as f:
                        if f.tell()==0:f.write('repo\tstatus\treason\n')
                        f.write(name+'\t'+str(status)+'\trepo renamed or redirected; set aside without following\n')
                    continue
                if status is None or status in (401,403,429):
                    raise
                refusal += 1
                print(f'REFUSED [http_refused] : repo {name}, HTTP {status}', file=sys.stderr)
                if refusal >= a.max_refusals:
                    raise Refusal('repeated_refusals', 'refusal threshold reached, stop without retrying') from None
                continue
            if not isinstance(item, dict) or not isinstance(item.get('full_name'), str):
                raise Refusal('invalid_response', 'invalid repo record')
            if repo_name(item['full_name']).lower() != name:
                raise Refusal('invalid_response', 'record repo differs from the requested repo')
            licence = item.get('license') or {}
            if not isinstance(licence,dict):
                raise Refusal('invalid_response', 'invalid licence')
            values = [name, item.get('description'), item.get('language'), licence.get('spdx_id'),
                       item.get('stargazers_count'), item.get('pushed_at'), item.get('size'), item.get('archived'), item.get('fork')]
            lines.append([interface.mask('' if v is None else str(v).lower() if isinstance(v,bool) else str(v)).replace('\t',' ').replace('\r',' ').replace('\n',' ') for v in values])
            publish(output,lines)
            already.add(name)
        if not output.exists():
            publish(output,lines)
        print(len(lines), 'records available')
        return 1 if refusal or redirects else 0
    except ERRORS as e:
        return show_refusal(e)
if __name__ == '__main__':
    sys.exit(main())
