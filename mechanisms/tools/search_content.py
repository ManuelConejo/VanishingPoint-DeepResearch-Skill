#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I search_content.py "QUERY" OUTPUT.tsv [--engine {without_key,forge}] [--n N] [--api-address URL]. Keyless by default: public SSE stream, one literal query quoted with patternType:literal (typed operators remain part of the searched text). Expect event: matches followed by data: {json} (object or list). Each result contains repository (owner/repo, optionally prefixed by github.com/, or full_name/name object), path and lineMatches: [{line: text}]. Also accept chunkMatches: [{content: text}] or lines: [text]. Ignore extra fields, unknown events and colon comments; accept BOM, CRLF, multiline data, blank-line or new-event separation, and final event without a blank line. A progress event with done=true (or event: done) ends the stream; premature EOF, error or reported limit refuses all publication even after results. Informative excluded-fork/excluded-archive exclusions are not service limits. Forge mode requires host-resolved VP_GITHUB_TOKEN, never a cleartext key. Columns: repo, path, fragment. Bounded responses; no retry or redirect.'
import sys, argparse, json, time, urllib.error, urllib.request, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, write_tsv, positive, relative, no_links, Path
from access import open
from urllib.parse import urlencode
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _interface41 import ERRORS, Interface, HTTPRefusal, show_refusal, repo_name, options_interface
API_ADDRESS, API_ADDRESS_NO_KEY = 'https://api.github.com/search/code', 'https://sourcegraph.com/.api/search/stream'
HARMLESS_OMISSIONS = ('excluded-fork', 'excluded-archive', 'repository-fork', 'repository-archive', 'shard-match-limit', 'document-match-limit')
ENGINE, RESULT_COUNT, PER_PAGE, MAX_PER_PAGE = 'without_key', 100, 100, 100
MAX_PAGES, FIELDS = 10, ('repo', 'path', 'fragment')
def fragment(text):
    return text.replace('\t', ' ').replace('\r', ' ').replace('\n', ' ⏎ ')
def stream_lines(interface, url):
    'Bounded, incremental reading: an SSE refusal closes the response immediately.'
    headers = {'Accept':'text/event-stream', 'User-Agent':'search-doc-tools42'}
    if interface.secret:
        headers['Authorization'] = 'Bearer ' + interface.secret
    interface.protect(url)
    query = urllib.request.Request(url, headers=headers)
    try:
        with open(query, timeout=interface.a.timeout,transport=interface.transport.open) as response:
            if response.headers.get('X-RateLimit-Remaining') == '0':
                raise Refusal('rate_limited', 'rate limit reached, no retry')
            total = 0
            while True:
                line = response.readline(interface.a.max_bytes - total + 1)
                total += len(line)
                if total > interface.a.max_bytes:
                    raise Refusal('too_big', 'stream exceeds the byte cap')
                if not line:
                    break
                yield line.decode('utf-8-sig').rstrip('\r\n')
    except urllib.error.HTTPError as e:
        status = e.code
        e.close()
        raise HTTPRefusal(status) from None
def events(lines):
    name, data = 'message', []
    for line in lines:
        if not line or line.startswith('event:'):
            if data:
                yield name, '\n'.join(data)
            name, data = 'message', []
        if line.startswith(':') or not line:
            continue
        field, _, value = line.partition(':')
        if value.startswith(' '):
            value = value[1:]
        if field == 'event':
            name = value.strip()
        elif field == 'data':
            data.append(value)
    if data:
        yield name, '\n'.join(data)
def result_stream(item):
    if not isinstance(item, dict):
        raise Refusal('invalid_response', 'unstructured code result')
    if item.get('type', 'content') in ('repo', 'path'):
        return None
    repo = item.get('repository')
    if isinstance(repo, dict):
        repo = repo.get('full_name', repo.get('name'))
    if not isinstance(repo, str) or not isinstance(item.get('path'), str):
        raise Refusal('invalid_response', 'repo and file path required')
    repo = repo_name(repo.removeprefix('github.com/'))
    path = relative(item['path'])
    if 'lineMatches' in item:
        texts, field = item['lineMatches'], 'line'
    elif 'chunkMatches' in item:
        texts, field = item['chunkMatches'], 'content'
    else:
        texts, field = item.get('lines'), None
    if not isinstance(texts, list) or not texts:
        raise Refusal('invalid_response', 'lines of content absent')
    if field:
        if any(not isinstance(t, dict) or not isinstance(t.get(field), str) for t in texts):
            raise Refusal('invalid_response', 'lines of content invalid')
        texts = [t[field] for t in texts]
    if any(not isinstance(t, str) for t in texts):
        raise Refusal('invalid_response', 'non-text content lines')
    return repo, path, ' … '.join(fragment(t) for t in texts)
def search_stream(interface, a):
    query = urlencode({'q':'context:global patternType:literal ' + json.dumps(a.query, ensure_ascii=False), 'v':'V3', 'display':a.n})
    lines, seen = [], set()
    a.omissions = []
    stream = stream_lines(interface, interface.url + '?' + query)
    try:
        for name, text in events(stream):
            if name in ('error', 'alert', 'limit'):
                raise Refusal('service_refused', 'search refused by the service, no retry')
            if name not in ('matches', 'progress', 'done'):
                continue
            try:
                content = json.loads(text)
            except ValueError:
                raise Refusal('invalid_response', 'Unreadable stream JSON') from None
            if name == 'matches':
                items = content if isinstance(content, list) else [content]
                for item in items:
                    result = result_stream(item)
                    if result is None:
                        continue
                    repo, path, excerpt = result
                    identifier = (repo.lower(), path)
                    if identifier not in seen and len(lines) < a.n:
                        seen.add(identifier)
                        lines.append([interface.mask(v) for v in (repo, path, excerpt)])
            else:
                if not isinstance(content, dict) or ('done' in content and not isinstance(content['done'], bool)):
                    raise Refusal('invalid_response', 'invalid stream progress')
                skipped = content.get('skipped', [])
                if not isinstance(skipped, list) or any(not isinstance(s, dict) for s in skipped):
                    raise Refusal('invalid_response', 'invalid omission list')
                for omission in skipped:
                    if omission not in a.omissions:
                        a.omissions.append(omission)
                if (content.get('limitHit') or content.get('timedOut') or any(s.get('severity') == 'error' for s in skipped)):
                    raise Refusal('incomplete_response', 'limit or omission announced by the service')
                if any(s.get('severity') not in ('info', 'error') and s.get('reason') not in HARMLESS_OMISSIONS for s in skipped):
                    a.partial = True
                if content.get('error'):
                    raise Refusal('service_refused', 'search refused by the service')
                if name == 'done' or content.get('done'):
                    return lines
        raise Refusal('incomplete_response', 'stream interrupted before its announced end')
    finally:
        stream.close()
def search_forge(interface, a):
    lines, seen = [], set()
    for page in range(1, a.max_pages + 1):
        if page > 1:
            time.sleep(a.wait)
        query = urlencode({'q':a.query, 'per_page':a.per_page, 'page':page})
        content = interface.json(interface.url + '?' + query, 'application/vnd.github.text-match+json')
        if not isinstance(content.get('items'), list):
            raise Refusal('invalid_response', 'result list absent')
        if content.get('incomplete_results'):
            raise Refusal('incomplete_response', 'incomplete search announced by the service')
        items = content['items']
        if len(items) > a.per_page:
            raise Refusal('invalid_response', 'page exceeds the requested size')
        for item in items:
            if (not isinstance(item, dict) or not isinstance(item.get('repository'), dict) or
                    not isinstance(item['repository'].get('full_name'), str) or not isinstance(item.get('path'), str)):
                raise Refusal('invalid_response', 'invalid code result')
            repo = repo_name(item['repository']['full_name'])
            path = relative(item['path'])
            matches = item.get('text_matches', [])
            if not isinstance(matches, list) or any(not isinstance(m,dict) or not isinstance(m.get('fragment'),str) for m in matches):
                raise Refusal('invalid_response', 'fragments of code invalid')
            identifier = (repo.lower(), path)
            if identifier in seen:
                continue
            seen.add(identifier)
            excerpt = ' … '.join(fragment(m['fragment']) for m in matches)
            lines.append([interface.mask(v) for v in (repo, path, excerpt)])
            if len(lines) >= a.n:
                break
        if len(lines) >= a.n or len(items) < a.per_page:
            break
    return lines
def main():
    p = Parser(description=__doc__)
    p.add_argument('query')
    p.add_argument('output', type=Path)
    p.add_argument('--engine', choices=('without_key', 'forge'), default=ENGINE)
    p.add_argument('--n', type=positive, default=RESULT_COUNT)
    p.add_argument('--per-page', type=positive, default=PER_PAGE)
    p.add_argument('--max-per-page', type=positive, default=MAX_PER_PAGE)
    p.add_argument('--max-pages', type=positive, default=MAX_PAGES)
    options_interface(p, None)
    a = p.parse_args()
    if a.api_address is None:
        a.api_address = API_ADDRESS_NO_KEY if a.engine == 'without_key' else API_ADDRESS
    try:
        interface = Interface(a, required=a.engine == 'forge')
        interface.protect(a.query, a.output, interface.url)
        if a.per_page > a.max_per_page or not a.query.strip():
            raise Refusal('invalid_option', 'non-empty query and bounded pagination required')
        output = no_links(a.output)
        omissions_output = no_links(output.with_suffix(output.suffix + '.omissions.json')) if a.engine == 'without_key' else None
        from access import record
        record(interface.base, 'discovery', engine=a.engine)
        lines = search_stream(interface, a) if a.engine == 'without_key' else search_forge(interface, a)
        write_tsv(output, FIELDS, lines)
        omissions = getattr(a, 'omissions', [])
        if a.engine == 'without_key':
            omissions_output.write_text( interface.mask(json.dumps(omissions, ensure_ascii=False, indent=2)) + '\n', encoding='utf-8')
            for omission in omissions:
                print('Omission :', interface.mask(json.dumps(omission, ensure_ascii=False)))
        if getattr(a, 'partial', False):
            print('PARTIAL RESULT: service warning reported (see omissions); do not infer absence.', file=sys.stderr)
        print(len(lines), 'files found')
        return 0
    except ERRORS as e:
        return show_refusal(e)
if __name__ == '__main__':
    sys.exit(main())
