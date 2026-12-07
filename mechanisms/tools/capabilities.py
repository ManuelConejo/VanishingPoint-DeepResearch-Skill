#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Role: announce VP keys and host-declared capabilities once per TOPIC, offline.
Append portable capability lines to PROTOCOL.md; write names-only access-start.json.
Return codes: 0 success or already announced; 1 records invalid; 2 usage.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _host import HOST, check_keys, snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('topic', type=pathlib.Path)
    p.add_argument('--question', default='')
    for flag in ('agent-network', 'sub-agents', 'web-search'):
        p.add_argument('--' + flag, choices=('available', 'unavailable', 'unknown'), default='unknown')
    a = p.parse_args()
    if a.topic.name == 'mechanisms':
        p.error('TOPIC must not be named mechanisms')
    a.topic.mkdir(parents=True, exist_ok=True)
    receipt = a.topic / 'access-start.json'
    if receipt.exists():
        json.loads(receipt.read_text(encoding='utf-8'))
        return 0
    rep = snapshot()
    cp = subprocess.run([sys.executable, '-B', '-I', str(HOST / 'tools/check_keys.py'), '--announce',
                         '--plugin', 'plugins/code.md', '--plugin', 'plugins/cs-ai.md'],
                        cwd=HOST, env=dict(os.environ, VP_OFFLINE='1'),
                        capture_output=True, text=True, check=True)
    caps = {'git': 'present' if shutil.which('git') else 'absent', 'families': check_keys.contradictors(),
            'agent_network': a.agent_network, 'sub_agents': a.sub_agents, 'web_search': a.web_search}
    # Keep host modes unchanged; this adapter labels only the survey announcement.
    host_lines = ['Mode: mechanism survey' if line.startswith('Mode: ') else line
                  for line in cp.stdout.rstrip().splitlines()]
    if not any(line.startswith('Mode: ') for line in host_lines):
        host_lines.append('Mode: mechanism survey')
    host_text = '\n'.join(host_lines).replace(
        'python3 -I tools/setup_keys.py <NAME>',
        'python3 -B -I "$SKILL/../tools/setup_keys.py"')
    rep['mode'] = 'mechanism survey'
    notes = [
        'Cost: hours of agent work; compute mission count before launch: '
        'python3 -I "$SKILL/tools/budget.py" MISSION-PLAN.json --budget "$BUDGET".',
        'Active means configured, not checked as reachable.',
    ]
    if any('VP_GITHUB_TOKEN' in plugin['keys_absent'] for plugin in rep['plugins']):
        notes.append('No code-host token: content search uses the keyless engine; '
                     'fewer candidate repositories and possible refusals.')
    lines = [host_text, 'Mechanism survey capabilities:', *notes,
             '  git            : ' + (caps['git'] if caps['git'] == 'present' else 'absent, archives only; repositories frozen from archives only'),
             '  Second model family: ' + (', '.join(caps['families']) or 'none (same family: reduced independence); truth check and contradictor use the same family')]
    for name, key, effect in (
            ('Agent network', 'agent_network', 'missions cannot be launched through the agent network'),
            ('Sub-agents', 'sub_agents', 'sub-agent missions cannot be launched'),
            ('Web search', 'web_search', 'discovery limited to supplied sources and direct source tools')):
        line = '  ' + name + ': ' + caps[key] + ' (declared by the host)'
        if caps[key] != 'available':
            line += '; ' + effect
        lines.append(line)
    text = '\n'.join(x for x in lines if x) + '\n'
    # Portable metadata: paths and broker sockets do not belong in a delivery.
    for plugin in rep['plugins']:
        plugin['file'] = 'plugins/' + pathlib.Path(plugin['file']).name
    if rep.get('key_broker'):
        rep['key_broker'].pop('socket', None)
    receipt.write_text(json.dumps({'keys': rep, 'capabilities': caps, 'question': a.question}, indent=2) + '\n', encoding='utf-8')
    with (a.topic / 'PROTOCOL.md').open('a', encoding='utf-8') as f:
        f.write('\n' + '\n'.join(lines[1:]) + '\n')
    print(text, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
