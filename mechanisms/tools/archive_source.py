#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: archive_source.py URL PAGES_DIR [--interval SECONDS]. One attempt, declared agent, per-host lock and wait in PAGES_DIR. Public HTTP(S) only; --allow-local is reserved for local tests. Refusal/challenge/login/paywall/limit persistently stops this host, writes an agent_note receipt and returns 1; write manual reading in the indicated note.txt. No browser, environment proxy, retry or automatic redirect. Extract HTML with html2txt.py; decode plain text; reject other formats. Hash bytes and text; the current page establishes no earlier date. Lift a false stop: URL PAGES_DIR --lift-stop "documented reason". Log UNLOCKS.jsonl; send no request and modify no receipt. Reuse an existing receipt: a new campaign requires a new PAGES_DIR.'
import sys, argparse, datetime, fcntl, hashlib, http.client, ipaddress, json, math, pathlib, re, socket, ssl, subprocess, tempfile, time, urllib.parse
sys.dont_write_bytecode=True
from html.parser import HTMLParser
INTERVAL, TIMEOUT = 2.0, 20.0
MAX_BYTES, USER_AGENT, STOP_REASONS = 5 * 1024 * 1024, 'Documentary-research/4 (public archiving, one attempt)', ()
class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.form = 0
        self.password = False
        self.tags = []
        self.text = []
        self.in_script = False
        self.scripts_internal = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        if tag == 'form': self.form += 1
        if tag == 'input' and self.form and a.get('type', '').lower() == 'password':
            self.password = True
        if tag == 'script':
            self.scripts.append(a.get('src', ''))
            self.in_script = True
    def handle_endtag(self, tag):
        if tag == 'script': self.in_script = False
        if tag == 'form': self.form = max(0, self.form - 1)
    def handle_data(self, data):
        self.text.append(data)
        if self.in_script: self.scripts_internal.append(data)
def barrier(content, headers, patterns=()):
    if headers.get('cf-mitigated', '').lower() == 'challenge':
        return True
    if any(re.search(m, str(headers), re.I) for m in patterns):
        return True
    p = Structure()
    p.feed(content)
    p.close()
    if any(re.search('\\b(?:window\\.)?_cf_chl_opt\\s*=', script) for script in p.scripts_internal):
        return True
    if p.password or any(re.search('/(?:cdn-cgi/challenge-platform|[^ ]*captcha)/', u, re.I) for u in p.scripts):
        return True
    if p.tags == ['html']:
        return bool(re.fullmatch('\\s*(?:Verify you are human\\. CAPTCHA|Subscribe to continue reading)\\s*', ''.join(p.text), re.I))
    return False
def lift_stop(a):
    url = normalise_url(a.url)
    pages = safe_path(a.pages)
    host = urllib.parse.urlsplit(url).hostname
    lock = safe_path(pages / ('.host-' + hashlib.sha256(host.encode()).hexdigest() + '.lock'))
    if not a.lift_stop.strip():
        raise ValueError('documented reason required')
    with lock.open('r+', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        state = json.load(f)
        if not state.get('stop'):
            raise ValueError('no stop for this host')
        event = dict(date_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                         host=host, previous_stop=state['stop'], reason=a.lift_stop)
        with safe_path(pages / 'UNLOCKS.jsonl').open('a', encoding='utf-8') as log:
            log.write(json.dumps(event, ensure_ascii=False) + '\n')
            log.flush()
        state.pop('stop')
        f.seek(0)
        f.truncate()
        json.dump(state, f)
        f.flush()
    from access import lock_path,resume,service
    if lock_path(url).exists():
        time=subprocess.check_output([sys.executable,'-I',str(pathlib.Path(__file__).with_name('clock.py'))],text=True).strip()
        decision=pages/'ACCESS-RESUMPTION.json'
        decision.write_text(json.dumps(dict(service=service(url),decision='resume',date_utc=time,reason=a.lift_stop),ensure_ascii=False)+'\n')
        resume(url,decision)
    print('Stop lifted and logged for', host, '; no access sent')
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from common_v4 import safe_path, page_dir, hash, write_json, read_json, normalise_url
def public_addresses(host, port, allow_local):
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise ValueError('host without an address')
    for _, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        check = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped else ip
        if not allow_local and (not check.is_global or check.is_multicast):
            raise ValueError('local, private or non-public address forbidden')
    return addresses[0][4][0]
def extract(read_bounded_bytes, type_page, encoding, timeout):
    if type_page not in ('text/html', 'application/xhtml+xml', 'text/plain'):
        raise ValueError('unsupported format: ' + type_page)
    text = read_bounded_bytes.decode(encoding or 'utf-8', errors='strict')
    if '\x00' in text:
        raise ValueError('content binary forbidden')
    if type_page == 'text/plain':
        return text
    work = pathlib.Path(tempfile.mkdtemp(prefix='extraction-page-'))
    original, output = work / 'original.html', work / 'text.txt'
    original.write_text(text, encoding='utf-8')
    r = subprocess.run([sys.executable, '-I', str(pathlib.Path(__file__).with_name('html2txt.py')),
                        str(original), str(output)], capture_output=True, timeout=timeout)
    if r.returncode:
        raise ValueError('html2txt.py failed; original preserved in ' + str(work))
    return output.read_text(encoding='utf-8')
def fetch(a):
    url = normalise_url(a.url)
    from access import check,note_refusal,record
    check(url)
    d = page_dir(a.pages, url)
    pages = safe_path(a.pages)
    pages.mkdir(parents=True, exist_ok=True)
    u = urllib.parse.urlsplit(url)
    host = u.hostname
    lock = safe_path(pages / ('.host-' + hashlib.sha256(host.encode()).hexdigest() + '.lock'))
    with lock.open('a+', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        state = json.loads(f.read() or '{}')
        if (d / 'receipt.json').exists():
            receipt = read_json(d / 'receipt.json')
            if not isinstance(receipt, dict) or receipt.get('url') != url or receipt.get('origin') not in ('retrieved_page', 'agent_note'):
                raise ValueError('invalid existing receipt; no retry')
            if receipt.get('origin') == 'retrieved_page':
                for name, field in [('original.bin', 'original_sha256'), ('text.txt', 'text_sha256')]:
                    if hash(safe_path(d / name).read_bytes()) != receipt.get(field):
                        raise ValueError('hash altered in an existing archive')
            return d, receipt
        if state.get('stop'):
            raise ValueError('host stopped: ' + state['stop'])
        receipt = dict(url=url, date_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                    http_code=None, type=None, original_sha256=None, text_sha256=None, origin='agent_note', reason='attempt interrupted; no retry')
        def remember():
            f.seek(0)
            f.truncate()
            json.dump(state, f)
            f.flush()
        connection = None
        try:
            if state.get('stop'):
                raise ValueError('host stopped: ' + state['stop'])
            port = u.port or (443 if u.scheme == 'https' else 80)
            ip = public_addresses(host, port, a.allow_local)
            wait = max(0, state.get('last', 0) + a.interval - time.time())
            if wait:
                time.sleep(wait)
            state.update(last=time.time(), stop='attempt running or interrupted')
            remember()
            connection = (http.client.HTTPSConnection(host, port, timeout=a.timeout, context=ssl.create_default_context())
                         if u.scheme == 'https' else http.client.HTTPConnection(host, port, timeout=a.timeout))
            connection._create_connection = lambda address, timeout, source_address=None: socket.create_connection(
                (ip, port), timeout, source_address)
            target = urllib.parse.urlunsplit(('', '', u.path, u.query, ''))
            d.mkdir(parents=True, exist_ok=True)
            write_json(d / 'receipt.json', receipt)
            connection.request('GET', target, headers={'User-Agent': a.user_agent, 'Accept-Encoding': 'identity'})
            with connection.getresponse() as response:
                note_refusal(url,response.status,response.headers)
                record(url, 'active' if 200 <= response.status < 300 else 'skipped', '' if 200 <= response.status < 300 else 'service_refusal_HTTP_'+str(response.status))
                receipt.update(http_code=response.status, type=response.headers.get_content_type())
                if not 200 <= response.status < 300:
                    raise ValueError('refusal HTTP ' + str(response.status) + ' ; no redirect nor new attempt')
                if response.getheader('Content-Encoding', 'identity').lower() != 'identity':
                    raise ValueError('unsupported transport encoding')
                content = response.read(a.max_bytes + 1)
                if len(content) > a.max_bytes:
                    raise ValueError('maximum page size exceeded')
                safe_path(d / 'original.bin').write_bytes(content)
                receipt['original_sha256'] = hash(content)
                if barrier(content.decode('utf-8', errors='replace'), response.headers, a.stop_reason):
                    raise ValueError('challenge, login or paywall page recognised by its structure or headers')
                text = extract(content, receipt['type'], response.headers.get_content_charset(), a.timeout)
            body_text = text.encode('utf-8')
            safe_path(d / 'text.txt').write_bytes(body_text)
            receipt['text_sha256'] = hash(body_text)
            if not text.strip():
                raise ValueError('page without usable text')
            receipt.update(origin='retrieved_page', reason='page retrieved; proves no earlier date')
            state.pop('stop', None)
        except (OSError, ValueError, http.client.HTTPException, UnicodeError, LookupError, subprocess.SubprocessError) as e:
            receipt['reason'] = str(e)
            if receipt['http_code']==200 and str(e).startswith('unsupported format'):
                state.pop('stop',None)
            else:state['stop'] = str(e)
        finally:
            if connection:
                connection.close()
            remember()
            if not (d / 'receipt.json').exists():
                raise ValueError(receipt['reason'])
            (d / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return d, receipt
def principal():
    p = Parser(description=__doc__)
    p.add_argument('url')
    p.add_argument('pages', type=pathlib.Path)
    p.add_argument('--interval', type=float, default=INTERVAL)
    p.add_argument('--timeout', type=float, default=TIMEOUT)
    p.add_argument('--max-bytes', type=int, default=MAX_BYTES)
    p.add_argument('--user-agent', default=USER_AGENT)
    p.add_argument('--stop-reason', action='append', help='pattern in headers only')
    p.add_argument('--lift-stop', metavar='REASON', help='lift a documented stop without network access; preserve receipts')
    p.add_argument('--allow-local', action='store_true', help='reserved for tests on a local server')
    a = p.parse_args()
    try:
        if not math.isfinite(a.interval) or a.interval < 0 or not math.isfinite(a.timeout) or a.timeout <= 0 or a.max_bytes < 1:
            raise ValueError('non-negative interval, strictly positive timeout and size required')
        if not a.user_agent.strip():
            raise ValueError('declared user agent required')
        a.stop_reason = list(STOP_REASONS) + (a.stop_reason or [])
        for reason in a.stop_reason:
            re.compile(reason)
        if a.lift_stop is not None:
            lift_stop(a)
            return 0
        d, receipt = fetch(a)
        if receipt['origin'] != 'retrieved_page':
            print('STOP :', receipt['reason'], '; write the note in', d / 'note.txt')
            return 1
        print('Page archived:', d, '; the retrieved page is the current page, it establishes no date.')
        return 0
    except (OSError, ValueError, TypeError, re.error) as e:
        print('REFUSED :', e, file=sys.stderr)
        return 1
if __name__ == '__main__':
    raise SystemExit(principal())
