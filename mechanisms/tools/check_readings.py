#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: check_readings.py READINGS.json PAGES_DIR OUTPUT.json [--floor N]. --from-tsv accepts raw url, passage, locator, date, relevant (yes/no), without CSV quoting. Distinct page floor defaults to 0 (no minimum); --floor 15 explicitly restores the old rule (PROTOCOL.md). Recompute both hashes and find each passage with normalised whitespace. Require locator, ISO date and true relevance; count only distinct retrieved pages. Write a summary even if a reading or floor fails. Proves neither full reading, actual relevance nor publication date. Return 0 if all checks pass, otherwise 1; no network.'
import sys, argparse, csv, datetime, pathlib, re
sys.dont_write_bytecode=True
FLOOR = 0
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from common_v4 import safe_path, page_dir, write_json, hash, read_json, normalise_url
def urls_reading(reading):
    if reading.get('url'):return [normalise_url(reading['url'])]
    ident=str(reading.get('identifier') or reading.get('source') or reading.get('arxiv') or '')
    m=re.search('(?:arxiv:|arxiv.org/(?:abs|pdf|html)/)?(\\d{4}\\.\\d{4,5}(?:v\\d+)?)',ident,re.I)
    if not m:raise ValueError('explicit address or recognised identifier required')
    return ['https://arxiv.org/'+track+'/'+m[1] for track in ('html','abs','pdf')]
def check(readings, pages, floor):
    if not isinstance(readings, list):
        return dict(floor=floor, distinct_pages=0, pages=[], accepted=[],
                    refused=[{'reading': None, 'reason': 'list of readings expected'}], floor_reached=False)
    accepted, refused, distinct = [], [], set()
    passages=[]
    for n, reading in enumerate(readings):
        try:
            if not isinstance(reading, dict):
                raise ValueError('object reading expected')
            candidates=urls_reading(reading)
            url=next((u for u in candidates if (page_dir(pages,u)/'receipt.json').is_file()),candidates[0])
            d = page_dir(pages, url)
            receipt = read_json(d / 'receipt.json')
            if receipt.get('origin') != 'retrieved_page' or receipt.get('url') != url:
                raise ValueError('retrieved page absent; agent_note never counts')
            for name, field in [('original.bin', 'original_sha256'), ('text.txt', 'text_sha256')]:
                if hash(safe_path(d / name).read_bytes()) != receipt.get(field):
                    raise ValueError('hash altered: ' + name)
            for field in ('passage', 'marker', 'date'):
                if not isinstance(reading.get(field), str) or not reading[field].strip():
                    raise ValueError(field + ' absent or empty')
            date = reading['date']
            if not re.fullmatch('[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?', date):
                raise ValueError('expected date: YYYY, YYYY-MM or YYYY-MM-DD')
            datetime.date.fromisoformat(date + ('-01-01' if len(date) == 4 else '-01' if len(date) == 7 else ''))
            if reading.get('relevant') is not True:
                raise ValueError('relevance not declared true')
            text = safe_path(d / 'text.txt').read_text(encoding='utf-8')
            if ' '.join(reading['passage'].split()) not in ' '.join(text.split()):
                raise ValueError('passage absent from the archived text')
            distinct.add(url)
            accepted.append(n)
            passages.append(dict(excerpt_id=reading.get('excerpt_id') or 'paper-'+hash((url+'\n'+reading['passage']).encode())[:16],url=url,passage=reading['passage'],marker=reading['marker'],date=reading['date']))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            refused.append({'reading': n, 'reason': str(e)})
    return dict(confirmed_passages=passages,floor=floor, distinct_pages=len(distinct), pages=sorted(distinct),
                accepted=accepted, refused=refused, floor_reached=len(distinct) >= floor,
                limit='Passage present in the retrieved page; full reading, relevance and date unproven.')
def read_readings(path, from_tsv=False):
    if not from_tsv:
        return read_json(path)
    with safe_path(path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        fields, required = reader.fieldnames, {'url', 'passage', 'marker', 'date', 'relevant'}
        if not fields or len(fields) != len(set(fields)) or not required <= set(fields):
            raise ValueError('missing or duplicate reading columns')
        readings = []
        for line in reader:
            if None in line or any(v is None for v in line.values()):
                raise ValueError('invalid TSV width')
            line['relevant'] = line['relevant'].strip().lower() == 'yes'
            readings.append(line)
    return readings
def principal():
    p = Parser(description=__doc__)
    p.add_argument('readings', type=pathlib.Path)
    p.add_argument('pages', type=pathlib.Path)
    p.add_argument('output', type=pathlib.Path)
    p.add_argument('--floor', type=int, default=FLOOR)
    p.add_argument('--from-tsv', action='store_true', help='read the raw TSV; relevant=yes becomes true, every other value stays unconfirmed')
    a = p.parse_args()
    try:
        if a.floor < 0:
            raise ValueError('non-negative floor required')
        summary = check(read_readings(a.readings, a.from_tsv), a.pages, a.floor)
        summary['readings_sha256'] = hash(safe_path(a.readings).read_bytes())
        write_json(a.output, summary)
        print(summary['distinct_pages'], 'pages distinct ;', len(summary['refused']), 'readings refused; floor', a.floor)
        return int(not summary['floor_reached'] or bool(summary['refused']))
    except (OSError, ValueError, TypeError) as e:
        print('REFUSED :', e, file=sys.stderr)
        return 1
if __name__ == '__main__':
    raise SystemExit(principal())
