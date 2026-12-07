#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Role: compute Source coverage from TOPIC access, discovery and freeze records.
--index appends the block once, or refuses an existing differing block.
Final assembly recomputes from the campaign and requires matching packaged records.
Return codes: 0 success; 1 missing, malformed or differing records/block; 2 usage.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
import pathlib
import re
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _host import HOST, check_keys


def records(topic):
    paths = [topic / 'access-start.json']
    if not paths[0].is_file():
        raise ValueError('access-start.json missing; run capabilities before discovery')
    paths += [p for p in (topic / 'access-requests.jsonl',) if p.exists()]
    paths += sorted((topic / '.access-locks').glob('*.json'))
    paths += sorted((topic / 'repos').rglob('receipt.json'))
    for pattern in ('SEARCH*.tsv', 'CONTENT*.tsv', 'HARVEST*.tsv'):
        paths += sorted((topic / 'repos').glob(pattern))
    return paths


def block(topic):
    paths = records(topic)
    start = json.loads(paths[0].read_text(encoding='utf-8'))
    rep, caps = start['keys'], start['capabilities']
    events = [json.loads(line) for p in paths if p.suffix == '.jsonl'
              for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]
    active = sorted({e['service'] for e in events if e['status'] == 'active'})
    missing_keys, capabilities = set(), set()
    services = defaultdict(set)
    for plugin in rep['plugins']:
        for item in plugin['skipped'] + plugin['degraded']:
            missing_keys.add(f"{item['source']} - {item['variable']} {item['state']} ({item['reason']}); {item['free']}; {item['url']}")
    for e in events:
        if e['status'] in ('skipped', 'degraded'):
            detail = (e.get('variable') or 'no key variable') + ': ' + e['reason']
            if e['reason'] == 'credential_missing':
                missing_keys.add(e['service'] + ' - ' + detail)
            else:
                services[e['service']].add(detail)
    for p in paths:
        if p.parent.name == '.access-locks':
            lock = json.loads(p.read_text(encoding='utf-8'))
            later = sum(e['service'] == lock['service'] and e['reason'] == 'access_lock' for e in events)
            services[lock['service']].add(f"access lock after HTTP {lock['status']} on {lock['date_utc']}; {later} later calls refused")
    if caps['git'] == 'absent':
        capabilities.add('git absent: archive fallback only (actual freezes counted below)')
    if not caps['families']:
        capabilities.add('second model family: none, same family: reduced independence')
    for name in ('agent_network', 'sub_agents', 'web_search'):
        if caps[name] != 'available':
            capabilities.add(name.replace('_', ' ') + ': ' + caps[name] + ' (declared by the host)')
    for plugin in rep['plugins']:
        plugin['file'] = str(HOST / plugin['file'])
    suggestions = check_keys.suggest(rep, start['question'], maxi=len(check_keys.CATALOGUE))
    lines = ['## Source coverage', 'Active: ' + (', '.join(active) or 'none recorded') + '.']
    for heading, items in (('Keys missing:', missing_keys),
                           ('Services refused or locked:', {name + ': ' + '; '.join(sorted(details))
                                                          for name, details in services.items()}),
                           ('Capabilities missing:', capabilities)):
        lines.append(heading)
        lines.extend('- ' + item for item in sorted(items or {'none'}))
    lines.append('Suggestions: ' + (' | '.join(s['text'] for s in suggestions) if suggestions else 'none.'))
    counts = {}
    for prefix, track in (('SEARCH', 'project'), ('CONTENT', 'content'), ('HARVEST', 'lists')):
        found, measured = set(), False
        for p in paths:
            if p.suffix == '.tsv' and p.name.startswith(prefix):
                measured = True
                with p.open(encoding='utf-8', newline='') as f:
                    found.update(r['repo'] for r in csv.DictReader(f, delimiter='\t'))
        counts[track] = str(len(found)) if measured else 'not recorded'
    refusals = Counter(e['service'] for e in events if e['reason'].startswith('service_refusal_'))
    engines = sorted({e['engine'] for e in events if e.get('engine')})
    frozen = Counter(json.loads(p.read_text(encoding='utf-8')).get('track', 'git')
                     for p in paths if p.name == 'receipt.json')
    lines.append('Effect: repository candidates by project {project}, by content {content}, by lists {lists}; '.format(**counts)
                 + 'engine actually used: ' + (', '.join(engines) or 'not recorded')
                 + '; refusals ' + str(sum(refusals.values())) + ' (' + (', '.join(k + ': ' + str(v) for k, v in sorted(refusals.items())) or 'none recorded')
                 + '); repositories frozen by git ' + str(frozen['git']) + ', by archive ' + str(frozen['archive']) + '.')
    return '\n'.join(lines) + '\n'


def extract(text):
    matches = re.findall(r'^## Source coverage\n.*?(?=^## |\Z)', text, flags=re.M | re.S)
    return matches[0].split('<!-- MECHANICAL-BLOCK:end -->')[0].rstrip() + '\n' if len(matches) == 1 else ''


def verify(topic, package):
    expected = block(topic)
    if extract((package / 'INDEX.md').read_text(encoding='utf-8')) != expected:
        raise ValueError('Source coverage missing or differs from run records')
    for path in records(topic):
        copy = package / path.relative_to(topic)
        if not copy.is_file() or copy.read_bytes() != path.read_bytes():
            raise ValueError('Source coverage record missing or differs: ' + str(path.relative_to(topic)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('topic', type=pathlib.Path)
    p.add_argument('--index', type=pathlib.Path)
    a = p.parse_args()
    try:
        text = block(a.topic)
        if a.index:
            original = a.index.read_text(encoding='utf-8')
            if '## Source coverage' in original:
                if extract(original) != text:
                    raise ValueError('existing Source coverage differs; correct the records/index before assembly')
            else:
                a.index.write_text(original.rstrip() + '\n\n<!-- MECHANICAL-BLOCK:start -->\n' + text + '<!-- MECHANICAL-BLOCK:end -->\n', encoding='utf-8')
        print(text, end='')
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        print('REFUSED: missing, malformed or differing source coverage records/block', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
