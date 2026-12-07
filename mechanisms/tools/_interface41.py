# SPDX-License-Identifier: Apache-2.0
'Bounded public transport, without redirects; one pause on an explicit service delay.'
import sys, http.client, json, math, time, os, re, urllib.error, urllib.parse, urllib.request, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, duration, positive, Path
from access import open, record
from _host import credential
WAIT, TIMEOUT = 2.0, 30.0
MAX_RESPONSE_BYTES, SECRET_MARK = 8 * 1024 * 1024, '[key masked]'
REPO_NAME = re.compile('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
ERRORS = (Refusal, OSError, ValueError, UnicodeError, http.client.HTTPException)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
class HTTPRefusal(Refusal):
    def __init__(self, status):
        self.status = status
        super().__init__('http_refused', f'interface refused, HTTP {status}, no new attempt')
def address(value, local=True):
    u = urllib.parse.urlsplit(value)
    if (u.scheme not in ('http', 'https') or not u.hostname or (u.scheme == 'http' and (not local or u.hostname != '127.0.0.1')) or
            u.username is not None or u.password is not None or u.query or u.fragment or
            '\\' in value or any(c.isspace() or ord(c) < 32 for c in value) or (u.port is not None and not 1 <= u.port <= 65535)):
        raise Refusal('invalid_interface', 'HTTPS address without credentials required; HTTP reserved for 127.0.0.1 in tests')
    return value.rstrip('/')
def options_interface(p, defect):
    p.add_argument('--api-address', default=defect)
    p.add_argument('--wait', type=float, default=WAIT)
    p.add_argument('--timeout', type=duration, default=TIMEOUT)
    p.add_argument('--max-bytes', '--max-response-bytes', type=positive, default=MAX_RESPONSE_BYTES)
class Interface:
    def __init__(self, a, required=False, values=()):
        self.a = a
        self.base = address(a.api_address)
        self.variable, self.secret = credential(a.api_address)
        if required and not self.secret:
            record(a.api_address, 'skipped', 'credential_missing', variable='VP_GITHUB_TOKEN')
            raise Refusal('missing_key', 'VP_GITHUB_TOKEN absent (credential_missing): skipped')
        if self.secret and any(self.secret in str(v) for v in (a.api_address, *values)):
            raise Refusal('exposed_key', 'key forbidden in addresses, inputs and paths')
        if any(c in self.secret for c in '\r\n'):
            raise Refusal('invalid_key', 'invalid interface key')
        self.url = self.base
        wait = getattr(a, 'wait', 0.0)
        if not math.isfinite(wait) or wait < 0:
            raise Refusal('invalid_option', 'finite non-negative wait required')
        self.transport = urllib.request.build_opener(NoRedirect())
    def mask(self, text):
        return str(text).replace(self.secret, SECRET_MARK) if self.secret else str(text)
    def protect(self, *values):
        if self.secret and any(self.secret in str(v) for v in values):
            raise Refusal('exposed_key', 'key forbidden in inputs, addresses and paths')
    def read(self, url, accept='application/vnd.github+json', maximum=None):
        self.protect(url)
        headers = {'Accept': accept, 'User-Agent': 'search-doc-tools41'}
        if self.secret: headers['Authorization'] = 'Bearer ' + self.secret
        query = urllib.request.Request(url, headers=headers)
        maximum = self.a.max_bytes if maximum is None else maximum
        for attempt in range(2):
            try:
                with open(query, timeout=self.a.timeout,transport=self.transport.open) as response:
                    if response.headers.get('X-RateLimit-Remaining') == '0':
                        raise Refusal('rate_limited', 'rate limit reached, stop without retrying')
                    data = response.read(maximum + 1)
                break
            except urllib.error.HTTPError as e:
                status=e.code
                pause=e.headers.get('Retry-After')
                try:pause=float(pause) if pause is not None else None
                except ValueError:pause=None
                e.close()
                if attempt==0 and status in (429,503) and pause is not None and math.isfinite(pause) and 0<=pause<=60:
                    time.sleep(pause)
                    continue
                raise HTTPRefusal(status) from None
        if len(data) > maximum:
            raise Refusal('too_big', 'response exceeds the byte cap')
        return data
    def json(self, url, accept='application/vnd.github+json'):
        content = json.loads(self.read(url, accept))
        if not isinstance(content, dict):
            raise Refusal('invalid_response', 'object JSON expected')
        return content
def report(e):
    import sys
    code = e.code if isinstance(e, Refusal) else 'invalid_input'
    message = str(e) if isinstance(e, Refusal) else 'invalid network, input or output'
    print(f'REFUSED [{code}] : {message}', file=sys.stderr)
def repo_name(value):
    if not REPO_NAME.fullmatch(value) or any(p in ('.', '..') for p in value.split('/')):
        raise Refusal('invalid_repo', 'owner/project repo name required')
    return value
def show_refusal(e):
    report(e)
    return 1
MAX_PAUSE = 60
def query_bounded(url,open=None,sleep=None,pause_max=MAX_PAUSE):
    open=open or urllib.request.build_opener(NoRedirect()).open
    sleep=sleep or time.sleep
    for attempt in range(2):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'bibliography/4.11'})
            with globals()['open'](req,timeout=40,transport=open) as response:
                data=response.read(8*1024*1024+1)
                if len(data)>8*1024*1024:raise ValueError('response exceeds the cap')
                return json.loads(data)
        except urllib.error.HTTPError as e:
            code=e.code
            if attempt or code not in (429,503):raise
            wait=e.headers.get('Retry-After','unreadable')
            try:wait=float(wait)
            except ValueError:
                e.close()
                raise ValueError('unreadable service delay: batch closed') from None
            if not 0<=wait<float('inf'):
                e.close()
                raise ValueError('invalid service delay: batch closed')
            if wait>pause_max:
                e.close()
                raise ValueError('requested pause exceeds the bound; batch closed without shortening the service delay') from None
            e.close()
            sleep(wait)
    raise ValueError('service unavailable after the bounded pause')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

if __name__ == '__main__':
    import argparse
    Parser(description=__doc__).parse_args()
