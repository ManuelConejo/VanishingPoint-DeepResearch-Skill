#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I search_repos.py "QUERY" OUTPUT.tsv [--n N] [--triage recent|stars]. Public forge interface by default. Optional VP_GITHUB_TOKEN is resolved by the host. Bound pagination and response sizes, wait between calls, no retry. Every HTTP refusal interrupts search (rc=1) without publishing partial results. --api-address accepts HTTPS or HTTP on 127.0.0.1 for tests only. Reject redirects; display neither error bodies, keys nor authenticated URLs.'
import sys, argparse, http.client, json, math, os, time, urllib.error, urllib.parse, urllib.request, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, duration, write_tsv, positive, no_links, Path
from access import open
from _host import credential
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
API_ADDRESS, RESULT_COUNT, PER_PAGE, MAX_PER_PAGE = 'https://api.github.com/search/repositories', 100, 100, 100
MAX_PAGES, WAIT, TIMEOUT = 10, 2.0, 30.0
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
FIELDS = ('repo','description','language','licence','stars','last_push','branch','url')
TRIAGES, SECRET_MARK = {'recent': 'updated', 'stars': 'stars'}, '[key masked]'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
def main():
    p = Parser(description=__doc__)
    p.add_argument('query')
    p.add_argument('output', type=Path)
    p.add_argument('--n', type=positive, default=RESULT_COUNT)
    p.add_argument('--triage', choices=TRIAGES, default='recent')
    p.add_argument('--api-address', default=API_ADDRESS)
    p.add_argument('--per-page', type=positive, default=PER_PAGE)
    p.add_argument('--max-per-page', type=positive, default=MAX_PER_PAGE)
    p.add_argument('--max-pages', type=positive, default=MAX_PAGES)
    p.add_argument('--wait', type=float, default=WAIT)
    p.add_argument('--timeout', type=duration, default=TIMEOUT)
    p.add_argument('--max-bytes', type=positive, default=MAX_RESPONSE_BYTES)
    a = p.parse_args()
    _, secret = credential(a.api_address)
    def mask(text):
        return text.replace(secret, SECRET_MARK) if secret else text
    try:
        u = urllib.parse.urlsplit(a.api_address)
        if (u.scheme not in ('http','https') or not u.hostname or (u.scheme == 'http' and u.hostname != '127.0.0.1') or
                u.username is not None or u.password is not None or u.query or u.fragment or any(c.isspace() for c in a.api_address)):
            raise Refusal('invalid_interface', 'HTTPS or local HTTP 127.0.0.1 interface required')
        if not math.isfinite(a.wait) or a.wait < 0 or a.per_page > a.max_per_page:
            raise Refusal('invalid_option', 'non-negative wait and bounded pagination required')
        if secret and (secret in a.api_address or secret in a.query or secret in str(a.output)):
            raise Refusal('exposed_key', 'key forbidden in the query, address or output path')
        output = no_links(a.output)
        headers = {'Accept':'application/vnd.github+json', 'User-Agent':'search-doc-tools2'}
        if secret:
            headers['Authorization'] = 'Bearer ' + secret
        interface, results, seen = urllib.request.build_opener(NoRedirect()), [], set()
        for page in range(1, a.max_pages + 1):
            if page > 1:
                time.sleep(a.wait)
            query = urllib.parse.urlencode({'q':a.query, 'sort':TRIAGES[a.triage], 'order':'desc', 'per_page':a.per_page, 'page':page})
            req = urllib.request.Request(a.api_address + '?' + query, headers=headers)
            try:
                with open(req, timeout=a.timeout,transport=interface.open) as response:
                    data = response.read(a.max_bytes + 1)
            except urllib.error.HTTPError as e:
                code = e.code
                e.close()
                raise Refusal('http_refused', f'interface refused, HTTP {code}, stop without retrying') from None
            if len(data) > a.max_bytes:
                raise Refusal('too_big', 'search response exceeds the cap')
            content = json.loads(data)
            if not isinstance(content, dict) or not isinstance(content.get('items'), list):
                raise Refusal('invalid_response', 'repo list absent')
            items = content['items']
            if len(items) > a.per_page:
                raise Refusal('invalid_response', 'page exceeds the requested size')
            for item in items:
                if not isinstance(item, dict) or not isinstance(item.get('full_name'), str):
                    raise Refusal('invalid_response', 'invalid repo record')
                identifier = item['full_name']
                if identifier in seen:
                    continue
                seen.add(identifier)
                licence = item.get('license') or {}
                if not isinstance(licence, dict):
                    raise Refusal('invalid_response', 'invalid licence')
                line = [identifier, item.get('description'), item.get('language'), licence.get('spdx_id'), item.get('stargazers_count'),
                         item.get('pushed_at'), item.get('default_branch'), item.get('html_url')]
                results.append([mask('' if v is None else str(v)) for v in line])
                if len(results) >= a.n:
                    break
            if len(results) >= a.n or len(items) < a.per_page:
                break
        write_tsv(output, FIELDS, results)
        print(mask(f'{len(results)} repos found'))
        return 0
    except (Refusal, OSError, ValueError, UnicodeError, http.client.HTTPException) as e:
        message = str(e) if isinstance(e, Refusal) else 'invalid network, response or output'
        code = e.code if isinstance(e, Refusal) else 'search_failure'
        print(mask('REFUSED [' + code + '] : ' + message), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
