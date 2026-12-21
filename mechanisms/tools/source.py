#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bounded keyless retrieval and exact passage checks; never execute source code.

fetch URL DEST --work RUN saves source.bin, text.txt and receipt.json, refusing
destinations outside RUN, redirects, nonpublic addresses, binary formats and truncation.
All missions share RUN: URL cache, per-host serialization and a two-second cadence.
Reuses verified receipts and bytes, even offline. No local-address override exists.
Text and HTML only; seek a verified text counterpart for other formats. Refusals
(401/402/403/429/451), challenges, login and paywalls lock the host in RUN/access.json. Only a dated --lift-stop decision can unlock; Retry-After still applies.
The host guard waits for at least pacing plus transport time; a timeout has no effect, retry later.
POSIX flock recovers after a crash.
Without flock retrieval is refused explicitly; no unsafe locking fallback is used.
check DEST --quote TEXT | --quote-file FILE [--work RUN] [--start N --end N] verifies hashes, regenerates text from raw
bytes and matches whitespace-normalized, case-sensitive text in inclusive lines.
This establishes presence, not support. Return 1 on refusal, 2 on invalid arguments.
Always run with python3 -I.
"""
import argparse
from contextlib import contextmanager
import datetime
import hashlib
import http.client
from html.parser import HTMLParser
import ipaddress
import json
import math
import os
import re
from pathlib import Path
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
try:
    import fcntl
except ImportError:
    fcntl = None


sys.path.insert(0, str(Path(__file__).resolve().parent))
from _workspace import Refusal, Workspace, safe as safe_path, file_guard, require_posix
try:
    require_posix()
except Refusal as error:
    sys.exit('REFUSED: ' + str(error))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import gateway
from sources._common import user_agent
sc = gateway.sc


BLOCKS = frozenset(('address', 'article', 'aside', 'blockquote', 'br', 'dd', 'div',
                    'dl', 'dt', 'fieldset', 'figcaption', 'figure', 'footer', 'form',
                    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hr', 'li', 'main',
                    'nav', 'ol', 'p', 'pre', 'section', 'table', 'tbody', 'tfoot',
                    'thead', 'tr', 'ul'))


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        elif not self.hidden and tag in BLOCKS:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.hidden:
            self.hidden -= 1
        elif not self.hidden and tag in BLOCKS:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe(path):
    safe_path(path)
    if path.is_dir():
        def fail(error):
            raise error
        for directory, dirs, files in os.walk(path, followlinks=False, onerror=fail):
            if any((Path(directory) / name).is_symlink() for name in dirs + files):
                raise Refusal('linked paths forbidden')
    return path


def convert(raw, media, charset):
    if media not in ('text/html', 'application/xhtml+xml') and not (
            media.startswith('text/') or media in ('application/json', 'application/xml')):
        raise Refusal('unsupported format; seek verified full text')
    text = raw.decode(charset, errors='strict')
    if (any((ord(c) < 32 and c not in '\n\r\t\f') or ord(c) == 127 for c in text)
            or text.lstrip().startswith('%PDF-')):
        raise Refusal('binary content refused')
    if media in ('text/html', 'application/xhtml+xml'):
        parser = Text()
        parser.feed(text)
        parser.close()
        text = ''.join(parser.parts)
    if not text.strip():
        raise Refusal('empty source text')
    return text


NoRedirect = sc.NoRedirect


def public_addresses(host, port):
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = []
    for answer in answers:
        address = ipaddress.ip_address(answer[4][0])
        mapped = getattr(address, 'ipv4_mapped', None)
        for candidate in (address, mapped) if mapped else (address,):
            if (not candidate.is_global or candidate.is_loopback or candidate.is_private
                    or candidate.is_link_local or candidate.is_reserved
                    or candidate.is_multicast or candidate.is_unspecified):
                raise Refusal('nonpublic resolved address forbidden')
        addresses.append(str(address))
    if not addresses:
        raise Refusal('host resolved to no addresses')
    return tuple(dict.fromkeys(addresses))


def numeric_connection(address, port, timeout, source_address=None):
    """Connect a checked literal directly: no getaddrinfo, including for literals."""
    family = socket.AF_INET6 if ipaddress.ip_address(address).version == 6 else socket.AF_INET
    connection = socket.socket(family, socket.SOCK_STREAM)
    try:
        if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
            connection.settimeout(timeout)
        if source_address:
            connection.bind(source_address)
        connection.connect((address, port))
        return connection
    except BaseException:
        connection.close()
        raise


def public_opener(addresses, port):
    # Pin transport to checked numeric addresses; retain the URL host for Host/TLS.
    # Disable environment proxies, which could resolve the host independently.
    def connect(unused_address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
        last = None
        for address in addresses:
            try:
                return numeric_connection(address, port, timeout, source_address)
            except OSError as error:
                last = error
        raise last

    def factory(kind):
        def make(host, **kwargs):
            connection = kind(host, **kwargs)
            connection._create_connection = connect
            return connection
        return make

    class HTTP(urllib.request.HTTPHandler):
        def http_open(self, request):
            return self.do_open(factory(http.client.HTTPConnection), request)

    class HTTPS(urllib.request.HTTPSHandler):
        def https_open(self, request):
            return self.do_open(factory(http.client.HTTPSConnection), request,
                                context=self._context)

    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), HTTP(), HTTPS())


@contextmanager
def access_guard(work, wait=10, name='.access-guard'):
    if fcntl is None:
        raise Refusal('retrieval unavailable: POSIX flock required on this system')
    with file_guard(Workspace(work), safe_path(work / name), wait):
        yield


def normalized_url(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        valid = (parsed.scheme in ('http', 'https') and parsed.hostname
                 and parsed.username is None and parsed.password is None and not parsed.fragment
                 and not any(ord(c) <= 32 or ord(c) == 127 for c in url))
        valid = valid and not sc.credential_url(url)
    except ValueError:
        valid = False
    if not valid:
        raise Refusal('public HTTP(S) URL without credentials or fragment required')
    host = parsed.hostname.lower().rstrip('.')
    authority = ('[' + host + ']') if ':' in host else host
    if port != (443 if parsed.scheme == 'https' else 80):
        authority += ':' + str(port)
    url = urllib.parse.urlunsplit((parsed.scheme, authority, parsed.path or '/', parsed.query, ''))
    return url, host, port


def verified(fs, dest):
    receipt = fs.json(dest / 'receipt.json')
    raw, text = fs.read(dest / 'source.bin'), fs.read(dest / 'text.txt')
    if (digest(raw) != receipt['raw_sha256'] or digest(text) != receipt['text_sha256']
            or convert(raw, receipt['media'], receipt['charset']).encode('utf-8') != text):
        raise Refusal('source content differs from raw receipt')
    return receipt


def lift_stop(url, work, reason):
    url, host, port = normalized_url(url)
    if not reason.strip():
        raise Refusal('documented reason required')
    fs = Workspace(work)
    fs.read(work / 'access.json')  # missing read-only input must not create folders
    with access_guard(work, name='.host-' + digest(host.encode())):
        with access_guard(work):
            states = fs.json(work / 'access.json')
            state = states.get(host, {})
            if not state.get('locked'):
                raise Refusal('no stop for this host')
            if state.get('retry_until', 0) > time.time():
                raise Refusal('Retry-After still in force')
            event = dict(date_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                         host=host, previous_stop=state.get('reason'), reason=reason)
            with fs.open(work / 'UNLOCKS.jsonl', 'ab') as stream:
                stream.write((json.dumps(event) + '\n').encode())
                stream.flush()
                os.fsync(stream.fileno())
            state.update(locked=False, reason=None)
            fs.save(work / 'access.json', states, replace=True)
    # Existing receipts and attempted URL entries are deliberately unchanged.


def _fetch(url, dest, work, limit=4194304, timeout=20, plugins=(), event=None, reading='partial', retry_outage=False):
    url, host, port = normalized_url(url)
    if type(limit) is not int or limit <= 0 or not math.isfinite(timeout) or timeout <= 0:
        raise Refusal('positive byte and time limits required')
    safe(dest)
    safe_path(work)
    fs = Workspace(work)
    relative = fs.relative(dest)  # all output, locks and state stay under the shared run
    key = digest(url.encode())
    journal = work / 'access.json'
    with access_guard(work, wait=2 * timeout + 12, name='.host-' + digest(host.encode())):
        with access_guard(work):
            states = fs.json(journal) if journal.exists() else {}
            state = states.setdefault(host, {})
            cached = state.setdefault('pages', {}).get(key)
            if cached:
                if cached['status'] == 'ok':
                    previous = work / cached['dest']
                    safe(previous)
                    verified(fs, previous)
                    return previous
                kind = cached.get('failure_kind', 'unclassified')
                if not (retry_outage and cached['status'] == 'failed' and kind == 'outage'):
                    hint = 'use --retry-outage with a new destination' if kind == 'outage' else 'no automatic retry'
                    if state.get('locked'): hint = 'host locked, no automatic retry'
                    raise Refusal(f"cached unsuccessful attempt ({kind}: {cached.get('reason')}); {hint}")
            if dest.exists():
                raise Refusal('destination already exists; reuse cached source')
            if state.get('locked'):
                raise Refusal('host locked after refusal; no automatic retry')
            if state.get('retry_until', 0) > 0 and state['retry_until'] > time.time():
                raise Refusal('Retry-After still in force; retry later')
        if os.environ.get('VP_OFFLINE') == '1':
            raise Refusal('offline: retrieval disabled')
        policy = gateway.page_access(host, plugins)
        addresses = () if policy else public_addresses(host, port)
        pause = max(0, 2 - (time.time() - max(state.get('last', 0), sc.shared_last(work, host))))
        if pause > 2:
            raise Refusal('clock moved backwards; request refused')
        if pause:
            time.sleep(pause)  # short global journal guard is free; host remains exclusive
        state.update(last=time.time(), locked=True, reason='attempt interrupted')
        state['pages'][key] = dict(status='attempted', dest=str(relative))
        with access_guard(work):
            states = fs.json(journal) if journal.exists() else {}
            states[host] = state
            fs.save(journal, states, replace=True)
        receipt = dict(reading=reading, url=url, host=host, route='page', gap_id=(event or {}).get('gap_id'), user_agent=None, stop=None, url_sha256=key,
                       fetched_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        raw = None
        blocked, http_code, retry_until = policy, None, None
        def record():
            sc.shared_stamp(work, host)
            if event is not None:
                event.update(stop=state.get('reason') if state.get('locked') else None)
            try:
                with access_guard(work):
                    states = fs.json(journal)
                    states[host] = state
                    fs.save(journal, states, replace=True)
            except (OSError, ValueError, TypeError):
                effect = ('page written' if state['pages'][key]['status'] in ('ok', 'blocked')
                          else 'request attempted')
                raise Refusal(effect + ', journal pending; host state requires review') from None
        try:
            try:
                if not blocked:
                    request = urllib.request.Request(url, headers=dict(user_agent(), **{'Accept-Encoding': 'identity'}))
                    receipt['user_agent'] = sc.public_agent(request.get_header('User-agent'))
                    if event is not None:
                        event.update(sent=True, user_agent=receipt['user_agent'], started=time.time())
                    opener = public_opener(addresses, port)
                    with opener.open(request, timeout=timeout) as response:
                        http_code = getattr(response, 'status', 200)
                        if event is not None: event['status'] = http_code
                        headers = response.headers
                        blocked = sc.access_block(b'', headers)
                        if not blocked:
                            if sc.header(headers, 'Content-Encoding').lower() not in ('', 'identity'):
                                raise Refusal('unsupported transport encoding; no decompression')
                            raw = sc.read_bounded(response, limit, time.monotonic() + timeout)
                            length = headers.get('Content-Length')
                            if len(raw) > limit or (length is not None and int(length) != len(raw)):
                                raise Refusal('oversized or truncated response; not full text')
                            media = headers.get_content_type()
                            charset = headers.get_content_charset() or 'utf-8'
                            blocked = sc.access_block(raw, headers)
            except urllib.error.HTTPError as error:
                http_code = error.code
                if event is not None: event['status'] = http_code
                headers = error.headers or {}
                retry_until = sc.reset_epoch(headers)
                # Inspect bounded error data, never persist external diagnostics.
                try:
                    body = error.read(limit + 1) if error.fp else b''
                    blocked = sc.access_block(body[:limit], headers)
                except (OSError, ValueError, http.client.HTTPException):
                    blocked = sc.access_block(b'', headers)
                finally:
                    error.close()
                blocked = blocked or {429: 'rate_limited', 401: 'login', 402: 'paywall', 403: 'http_403', 451: 'http_451'}.get(http_code)
                if not blocked:
                    raise Refusal('HTTP failure ' + str(http_code) + '; URL unsuccessful') from None
            except sc.RedirectRefused:
                raise Refusal('redirect_refused; URL unsuccessful') from None
            except http.client.HTTPException:
                raise Refusal('incomplete or invalid HTTP response; not full text') from None
            if blocked:
                receipt.update(status='blocked', failure_kind='barrier', reason=blocked, http_code=http_code)
                if retry_until is not None:
                    receipt['retry_until_utc'] = datetime.datetime.fromtimestamp(retry_until, datetime.timezone.utc).isoformat()
                if raw is not None:
                    receipt['raw_sha256'] = digest(raw)
                fs.mkdir(dest)
                if raw is not None:
                    fs.write(dest / 'source.bin', raw)
                fs.save(dest / 'receipt.json', receipt)
                state['pages'][key].update(status='blocked', failure_kind='barrier', reason=blocked)
            else:
                try:
                    text = convert(raw, media, charset)
                except (UnicodeError, LookupError):
                    raise Refusal('unsupported charset or invalid source text') from None
                receipt.update(status='ok', media=media, charset=charset, raw_sha256=digest(raw),
                               text_sha256=digest(text.encode('utf-8')))
                fs.mkdir(dest)
                fs.write(dest / 'source.bin', raw)
                fs.write(dest / 'text.txt', text)
                fs.save(dest / 'receipt.json', receipt)
                state['pages'][key]['status'] = 'ok'
        except Exception as error:
            # Handled failures affect only this URL. A process crash leaves the
            # pre-request interruption marker in place for owner review.
            host_stop = blocked in ('login', 'http_403', 'http_451', 'rate_limited', 'bot_challenge', 'paywall')
            reason = blocked if host_stop else str(error) if isinstance(error, Refusal) else 'input or transport failure'
            timeouts = (TimeoutError, socket.timeout)
            timeout_error = isinstance(error, timeouts) or isinstance(getattr(error, 'reason', None), timeouts)
            if host_stop: kind = 'barrier'
            elif timeout_error or 500 <= (http_code or 0) < 600: kind = 'outage'
            elif http_code in (404, 410): kind = 'absent'
            else: kind = 'failure'
            if timeout_error and not host_stop:
                reason = 'timeout'
                if event is not None: event['status'] = reason
            state.update(last=time.time(), locked=host_stop, reason=reason if host_stop else None,
                         retry_until=retry_until or 0)
            state['pages'][key].update(status='failed', failure_kind=kind, reason=reason)
            receipt.update(status='failed', failure_kind=kind, reason=reason, http_code=http_code, stop=reason if host_stop else None)
            if not dest.exists():
                fs.mkdir(dest)
                fs.save(dest / 'receipt.json', receipt)
            record()
            if kind == 'outage':
                raise Refusal(reason + ' (outage, use --retry-outage with a new destination)') from None
            raise
        host_stop = blocked in ('login', 'http_403', 'http_451', 'rate_limited', 'bot_challenge', 'paywall')
        state.update(last=time.time(), locked=host_stop, reason=blocked if host_stop else None,
                     retry_until=retry_until or 0)
        receipt['stop'] = state.get('reason')
        fs.save(dest / 'receipt.json', receipt, replace=True)
        record()
        if blocked:
            raise Refusal(('host locked: blocked (' if host_stop else 'URL blocked (') + blocked + ')')
        return dest


def fetch(url, dest, work, limit=4194304, timeout=20, plugins=(), gap_id=None, reading='partial', retry_outage=False):
    if reading not in ('full', 'abstract', 'partial'):
        raise Refusal('explicit full, abstract or partial reading required')
    url, host, _ = normalized_url(url)
    fs = Workspace(work)
    fs.relative(dest)
    sc.enable_shared(work)
    event = dict(host=host, route='page', gap_id=gap_id, started=time.time(), sent=False,
                 user_agent=None, status='refused', stop=None)
    try:
        result = _fetch(url, dest, work, limit, timeout, plugins, event, reading, retry_outage)
        if not event['sent']: event['status'] = 'cached'
        return result
    except Exception:
        if event['status'] == 'refused': event['stop'] = 'local refusal'
        raise
    finally:
        event['ended'] = time.time()
        sc.shared_receipt(work, event)


def bundle(dest, work=None):
    fs = Workspace(work or dest.parent)
    safe(dest)
    receipt = verified(fs, dest)
    if receipt.get('status') != 'ok':
        raise Refusal('successful complete source receipt required')
    return receipt, fs.read(dest / 'text.txt').decode('utf-8')


def retain(response, dest, work, reading):
    """Keep the entire saved gateway response; reading level is never inferred."""
    fs = Workspace(work)
    raw = fs.read(response)
    text = convert(raw, 'text/plain', 'utf-8')
    fs.mkdir(dest)
    fs.write(dest / 'source.bin', raw)
    fs.write(dest / 'text.txt', text)
    fs.save(dest / 'receipt.json', dict(kind='gateway', status='ok', media='text/plain',
        charset='utf-8', reading=reading, raw_sha256=digest(raw), text_sha256=digest(text.encode())))


# Flat mission JSONL and wrapped corrected rows use this same contract everywhere.
ROW_FIELDS = ('name', 'family', 'operation', 'conditions', 'limits', 'users', 'numbers',
              'source', 'version', 'locator', 'passage', 'range', 'reading', 'evidence')


def normalize_row(row):
    if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'].strip():
        raise Refusal('row needs a nonempty id')
    result = dict(row)
    correction = row.get('correction', {k: row[k] for k in ROW_FIELDS if k in row})
    if not isinstance(correction, dict):
        raise Refusal('correction must be an object')
    result['correction'] = correction
    return result


def source_row(dest, work, identifier=None):
    receipt, _ = bundle(dest, work)
    return dict(id=identifier or dest.name, source_dir=str(Workspace(work).relative(dest)),
                reading=receipt.get('reading', 'partial'), operation='', passage='')


def check_batch(registry, work):
    fs = Workspace(work)
    results = []
    for number, line in enumerate(fs.read(registry).decode('utf-8').splitlines(), 1):
        if not line.strip(): continue
        row, reading = {}, 'partial'
        try:
            row = normalize_row(json.loads(line))
            dest = work / row['source_dir']
            receipt, text = bundle(dest, work)
            reading = receipt.get('reading', 'partial')
            claim = row['correction']
            if 'range' not in claim: raise Refusal('range absent')
            start, end = claim['range']
            check(dest, claim['passage'], start, end)
            status = 'partial reading' if reading != 'full' else 'present'
        except Refusal as error:
            status = ('range absent' if str(error) == 'range absent' else
                      'absent' if str(error).startswith('passage absent from source range') else 'integrity')
        except (OSError, ValueError, KeyError, TypeError):
            status = 'integrity'
        results.append(dict(row, line=number, reading=reading, status=status))
    return results


def locate(text, quote):
    """Locate a unique substantial verbatim passage; the host counts lines."""
    if not isinstance(quote, str) or len(quote.strip()) < 30:
        raise Refusal('verbatim passage must contain at least 30 characters')
    offset = text.find(quote)
    if offset < 0: raise Refusal('passage absent from source')
    if text.find(quote, offset + 1) >= 0: raise Refusal('passage occurs more than once; supply a unique longer passage')
    cursor, start = 0, None
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        cursor += len(line)
        if start is None and offset < cursor: start = number
        if offset + len(quote) <= cursor: return [start, number]
    raise Refusal('passage has no source line range')


def check(dest, quote, start=1, end=None):
    safe(dest)
    fs = Workspace(dest.parent)
    receipt = verified(fs, dest)
    text = fs.read(dest / 'text.txt').decode('utf-8')
    lines = text.splitlines()
    end = len(lines) if end is None else end
    if not 1 <= start <= end <= len(lines) or not quote.strip():
        raise Refusal('empty quote or invalid inclusive line range')
    haystack = ' '.join('\n'.join(lines[start-1:end]).split())
    needle = ' '.join(quote.split())
    if needle in haystack: return
    # Longest matching prefix anywhere in the permitted range. Map it back
    # to the original quote, including spaces removed during normalization.
    lo, hi = 0, len(needle)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if needle[:mid] in haystack: lo = mid
        else: hi = mid
    remaining = lo
    for word in re.finditer(r'\S+', quote):
        if remaining <= len(word.group()):
            offset = word.start() + remaining
            raise Refusal(f'passage absent from source range (quote offset {offset}, zero-based, longest matching prefix)')
        remaining -= len(word.group()) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    get = commands.add_parser('fetch', description=__doc__)
    get.add_argument('url')
    get.add_argument('dest', type=Path)
    get.add_argument('--work', type=Path, required=True)
    get.add_argument('--reading', choices=('full', 'abstract', 'partial'), required=True, help='full = entire article/document; never infer from HTTP success')
    get.add_argument('--gap-id', help='gap identifier recorded in each access attempt')
    get.add_argument('--limit', type=int, default=4194304)
    get.add_argument('--timeout', type=float, default=20)
    get.add_argument('--plugin', action='append', default=[], help='additional VP plugin policy; shipped bans always apply')
    get.add_argument('--retry-outage', action='store_true', help='retry a cached timeout or HTTP 5xx in a fresh destination, respecting Retry-After')
    get.add_argument('--lift-stop', metavar='REASON', help='dated, logged decision; no request; Retry-After still applies')
    verify = commands.add_parser('check', description=__doc__)
    verify.add_argument('dest', type=Path)
    verify.add_argument('legacy_quote', nargs='?', type=Path, help='legacy UTF-8 passage file inside --work (default cwd); DEST must also be inside --work')
    quotes = verify.add_mutually_exclusive_group()
    quotes.add_argument('--quote', help='exact passage text')
    quotes.add_argument('--quote-file', type=Path, help='UTF-8 passage file; must be inside --work (default cwd), as must DEST')
    verify.add_argument('--work', type=Path, default=Path.cwd())
    verify.add_argument('--start', type=int, default=1)
    verify.add_argument('--end', type=int)
    batch = commands.add_parser('check-batch', help='JSONL: id, source_dir, passage, range [start,end]')
    batch.add_argument('registry', type=Path)
    batch.add_argument('--work', type=Path, default=Path.cwd())
    keep = commands.add_parser('retain', help='retain entire saved gateway response as a source bundle')
    keep.add_argument('response', type=Path)
    keep.add_argument('dest', type=Path)
    keep.add_argument('--reading', choices=('full', 'partial', 'abstract'), required=True)
    keep.add_argument('--work', type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        if args.action == 'fetch':
            if args.lift_stop is not None:
                lift_stop(args.url, args.work, args.lift_stop)
                print('Stop lifted and logged; no request sent')
            else:
                saved = fetch(args.url, args.dest, args.work, args.limit, args.timeout, args.plugin, args.gap_id, args.reading, args.retry_outage)
                print(json.dumps(source_row(saved, args.work)))
        elif args.action == 'check-batch':
            for result in check_batch(args.registry, args.work):
                print(json.dumps(result))
        elif args.action == 'retain':
            retain(args.response, args.dest, args.work, args.reading)
            print(json.dumps(source_row(args.dest, args.work)))
        else:
            quote_file = args.quote_file or args.legacy_quote
            if args.legacy_quote and (args.quote is not None or args.quote_file):
                raise Refusal('choose --quote TEXT or --quote-file FILE')
            if quote_file:
                try:
                    quote = Workspace(args.work).read(quote_file).decode('utf-8')
                except FileNotFoundError:
                    raise Refusal('quote file missing; use --quote TEXT for a literal passage') from None
            elif args.quote is not None:
                quote = args.quote
            else:
                raise Refusal('use --quote TEXT or --quote-file FILE')
            Workspace(args.work).relative(args.dest)
            check(args.dest, quote, args.start, args.end)
            print('Passage present; semantic support requires separate verification')
    except Refusal as error:
        parser.exit(1, 'REFUSED: ' + str(error) + '\n')
    except http.client.HTTPException:
        parser.exit(1, 'REFUSED: incomplete or invalid HTTP response\n')
    except (OSError, ValueError, KeyError, TypeError, LookupError) as error:
        parser.exit(1, 'REFUSED: input or transport failure (' + type(error).__name__ + ')\n')


if __name__ == '__main__':
    main()
