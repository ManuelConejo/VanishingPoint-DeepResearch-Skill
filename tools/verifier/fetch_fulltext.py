#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Polite retrieval of the open-access full text of a source.

Usage:
  python3 -I fetch_fulltext.py --arxiv 2503.01234 --T 2025-06-01 --out DIR
  python3 -I fetch_fulltext.py --doi 10.1038/xxx --T 2025-06-01 --out DIR
  python3 -I fetch_fulltext.py --pmcid PMC123 --T 2025-06-01 --out DIR

Date rule (T = date of the question, as in tools/gateway.py): nothing dated on or after T is read. No --T -> no full text (REFUSED).
arXiv: the last version submitted before T (dates from OAI-PMH arXivRaw), then LaTeX source -> HTML -> PDF of that version only.
bioRxiv / medRxiv: the last version posted before T (api.biorxiv.org); its full text is only on www.biorxiv.org / www.medrxiv.org,
never called (robots.txt disallows AI crawlers): SOURCE-UNAVAILABLE with the version, the abstract comes from the gateway.
Europe PMC full-text XML, then PMC Open Data (CC BY or CC0): only when the article was first published before T; Unpaywall (needs VP_CONTACT): arXiv and PMC copies
under the rules above, publisher copies only when published before T. Europe PMC and publisher texts are flagged (`warning`): the
open-access text may be a later corrected version. No version before T -> REFUSED with a reason, nothing downloaded.
Outputs in DIR: source.txt (readable text), possibly source.pdf
(to be read by the agent when no text can be extracted), meta.json (status, reason, version pinned, T).

Politeness: User-Agent with a contact (VP_CONTACT: env, then ~/.config/vp/vp_contact.key; no default), 1 request / 3 s to arXiv,
1 request / s elsewhere, local cache (nothing is downloaded again for the same T; a copy fetched for another T is deleted).
PDF text extraction uses pypdf when it is installed (optional); otherwise source.pdf is kept for the agent.
"""
import hashlib, http.client, ipaddress, socket
import argparse, datetime as dt, email.utils, gzip, html, io, json, os, re, sys, time
import xml.etree.ElementTree as ET
import urllib.parse, urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sources.europepmc import PMC_BUCKET, PMC_POLICY
from code_sources import access_block


def _contact():
    """VP_CONTACT, same rule as the keys (KEYS.md): environment variable, then ~/.config/vp/vp_contact.key; '' when absent."""
    v = os.environ.get("VP_CONTACT", "").strip()
    if v: return v
    try:
        with open(os.path.join(os.path.expanduser("~"), ".config", "vp", "vp_contact.key"), encoding="utf-8") as f: return f.read().strip()
    except OSError: return ""


CONTACT = _contact()
UA = "VanishingPoint-verifier/0.1 (academic research" + (f"; contact:{CONTACT}" if CONTACT else "") + ")"
DELAYS = {"arxiv.org": 3.0, "export.arxiv.org": 3.0, PMC_BUCKET: PMC_POLICY["interval"]}
DEFAULT_DELAY = 1.0
_last = {}
MAX_BYTES = 60 * 1024 * 1024

MAX_REDIRECTS = 5
REDIRECTS = (301, 302, 303, 307, 308)


class FetchRefused(ValueError):
    """Terminal refusal, propagated through all fallback routes to meta.json."""


class UnreadableEprint(ValueError):
    """Invalid or unsupported source content. Other formats remain eligible."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # Return the response without following Location or consuming the body.
    def http_error_302(self, req, fp, code, msg, headers):
        return fp

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _destination(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise FetchRefused("invalid URL: " + str(exc)) from exc
    if parsed.scheme not in ("http", "https"):
        raise FetchRefused("refused URL scheme: HTTP or HTTPS required")
    # urllib unquotes the authority. Reject ambiguous forms before DNS and pacing.
    if (not host or not parsed.netloc.isascii() or any(c in parsed.netloc for c in "%@\\")
            or any(ord(c) <= 32 or ord(c) == 127 for c in parsed.netloc)
            or urllib.request.Request(url).host != parsed.netloc):
        raise FetchRefused("invalid or ambiguous URL host")
    if host != "api.biorxiv.org" and re.search(r"(?:^|\.)(?:bio|med)rxiv\.org$", host):
        raise FetchRefused(f"host policy: {host} disallows AI crawlers")
    return parsed.hostname, port


def _requires_date_check(host):
    return host in (PMC_BUCKET, "pmc.ncbi.nlm.nih.gov", "arxiv.org") or host.endswith(".arxiv.org")


def _check_addresses(host, port):
    # Pin this hop to these numeric addresses only after checking every answer.
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not answers:
        raise FetchRefused(f"no addresses for {host}")
    for answer in answers:
        addr = ipaddress.ip_address(answer[4][0])
        if (not addr.is_global or addr.is_reserved or addr.is_multicast or addr.is_unspecified
                or addr.is_link_local or addr.is_loopback or getattr(addr, "is_site_local", False)):
            raise FetchRefused(f"non-public address for {host}: {addr}")
    return [answer[4][0] for answer in answers]


class _PinnedHandler(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
    def __init__(self, addresses):
        super().__init__()
        self.addresses = addresses

    def _connect(self, destination, timeout, source_address):
        _, port = destination
        for index, ip in enumerate(self.addresses, 1):
            try:
                return socket.create_connection((ip, port), timeout, source_address)
            except OSError:
                if index == len(self.addresses):
                    raise

    def _open(self, req, connection):
        def factory(host, **kwargs):
            # Replace only TCP dialing. http.client keeps the URL host for Host,
            # SNI and certificate verification with its default TLS context.
            conn = connection(host, **kwargs)
            conn._create_connection = self._connect
            return conn
        return self.do_open(factory, req)

    def http_open(self, req):
        return self._open(req, http.client.HTTPConnection)

    def https_open(self, req):
        return self._open(req, http.client.HTTPSConnection)


def _pace(host):
    key = "arxiv.org" if host.endswith("arxiv.org") else host
    # rate also respected across processes: a timestamp file shared per remote host
    stamp = os.path.join(os.path.expanduser("~/.cache/vp-verifier"), key)
    os.makedirs(os.path.dirname(stamp), exist_ok=True)
    try:
        last = max(_last.get(key, 0), os.path.getmtime(stamp))
    except OSError:
        last = _last.get(key, 0)
    wait = DELAYS.get(key, DEFAULT_DELAY) - (time.time() - last)
    if wait > 0:
        time.sleep(wait)
    open(stamp, "a").close(); os.utime(stamp)
    return key


def get(url, accept=None):
    headers = {"User-Agent": UA, **({"Accept": accept} if accept else {})}
    for hop in range(MAX_REDIRECTS + 1):
        dns_host, port = _destination(url)
        host = dns_host.rstrip(".")
        if hop == 0:
            origin = host
        elif host != origin and _requires_date_check(host):
            raise FetchRefused(f"redirect to {host} requires a version or publication date check")
        try:
            addresses = _check_addresses(dns_host, port)
        except OSError as exc:
            return 0, f"DNS lookup failed for {host}: {exc}", b"", url
        key = _pace(host)
        try:
            # Ignore environment proxies: a proxy could resolve the host independently.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect(), _PinnedHandler(addresses))
            with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as r:
                if r.status not in REDIRECTS:
                    return r.status, r.headers.get("Content-Type", ""), r.read(MAX_BYTES + 1), url
                if hop == MAX_REDIRECTS:
                    raise FetchRefused(f"redirect limit exceeded ({MAX_REDIRECTS})")
                location = r.headers.get("Location")
                if not location:
                    raise FetchRefused("redirect without Location")
                try:
                    url = urllib.parse.urljoin(url, location)
                except ValueError as exc:
                    raise FetchRefused("invalid redirect URL") from exc
        except urllib.error.HTTPError as exc:
            exc.close()
            return exc.code, "", b"", url
        except FetchRefused:
            raise
        except Exception as exc:  # network
            return 0, str(exc), b"", url
        finally:
            _last[key] = time.time()


_BLOCK = re.compile(r"<(script|style|nav|header|footer)", re.I)
_MATH = re.compile(r"<math", re.I)
_ALT = re.compile(r'alttext="', re.I)
_MATH_END = re.compile(r"</math>", re.I)


def _without_blocks(text):
    parts = []
    pos = start = 0
    missing = set()
    tag_end = -1
    while True:
        opening = _BLOCK.search(text, pos)
        if not opening:
            break
        pos = opening.end()
        name = opening[1].lower()
        if name in missing:
            continue
        # Several malformed openings may share one '>'. Search each suffix
        # for a closing tag only once per kind if it is missing.
        if tag_end < pos:
            tag_end = text.find(">", pos)
            if tag_end < 0:
                break
        closing = re.compile("</" + opening[1] + ">", re.I).search(text, tag_end + 1)
        if not closing:
            missing.add(name)
            continue
        parts.append(text[start:opening.start()])
        start = pos = closing.end()
    parts.append(text[start:])
    return " ".join(parts)


def _math_alttext(text):
    parts = []
    start = pos = 0
    while True:
        opening = _MATH.search(text, pos)
        if not opening:
            break
        end = text.find(">", opening.end())
        if end < 0:
            break
        pos = end + 1
        # The old greedy match preferred the last usable attribute. Only
        # the last can lack a closing quote before '>' (or contain '>').
        previous = last = None
        for attr in _ALT.finditer(text, opening.end(), end):
            previous, last = last, attr
        if not last:
            continue
        quote = text.find('"', last.end())
        tag_end = text.find(">", quote + 1) if quote >= 0 else -1
        closing = _MATH_END.search(text, tag_end + 1) if tag_end >= 0 else None
        if closing:
            parts.extend((text[start:opening.start()], text[last.end():quote]))
            start = pos = closing.end()
            continue
        # The previous value is guaranteed a quote before '>'. No later
        # opening can match: its delimiters would also complete the last one.
        if previous:
            closing = _MATH_END.search(text, end + 1)
            if closing:
                quote = text.find('"', previous.end(), end)
                parts.extend((text[start:opening.start()], text[previous.end():quote]))
                start = closing.end()
        break
    parts.append(text[start:])
    return " ".join(parts)


def html_to_text(b):
    t = _math_alttext(_without_blocks(b.decode("utf-8", "replace")))
    t = re.sub(r"(?i)</(p|div|h\d|li|tr|caption|figcaption|section|table)>", "\n", t)
    # Include comments in ordinary markup as before. Every '<' in the
    # prefix has a terminator, so neither substitution can retry at EOF.
    end = t.rfind(">") + 1
    tags = re.sub(r"(?i)<(br|/td|/th)[^>]*>", " | ", t[:end])
    end_tags = tags.rfind(">") + 1
    t = re.sub(r"<[^>]+>", " ", tags[:end_tags]) + tags[end_tags:] + t[end:]
    # Keep decimal conversion linear even on Python without an int digit limit.
    def decimal_entity(match):
        digits = match[1].lstrip("0") or "0"
        return "&#" + digits + ";" if len(digits) <= 7 else "\ufffd"

    t = re.sub(r"&#([0-9]{8,});?", decimal_entity, t)
    t = html.unescape(t)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def xml_to_text(b):
    t = b.decode("utf-8", "replace")
    t = re.sub(r"(?i)</(p|title|caption|tr|sec|table-wrap|fig|label)>", "\n", t)
    t = re.sub(r"(?i)</(td|th)>", " | ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


MAX_EPRINT_BYTES = 100 * 1024 * 1024
MAX_TAR_MEMBERS = 4096
MAX_TEX_BYTES = 20 * 1024 * 1024
TEX_MEMBER_LIMIT = 5_000_000
ZERO_BLOCK = bytes(512)
POSIX_TAR_MAGIC = b"ustar\0" + b"00"


def _tar_octal(field):
    digits = field.strip(b" \0")
    if not re.fullmatch(b"[0-7]+", digits):
        raise UnreadableEprint("invalid arXiv tar octal field")
    return int(digits, 8)


def latex_from_eprint(data):
    """Concatenate arXiv .tex and .bbl files, main file first, or read a single source."""
    try:
        if data.startswith(b"\x1f\x8b"):
            with io.BytesIO() as expanded, gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                while True:
                    remaining = MAX_EPRINT_BYTES - expanded.tell()
                    chunk = gz.read(min(65536, remaining + 1))
                    if not chunk:
                        break
                    if len(chunk) > remaining:
                        raise UnreadableEprint(f"arXiv decompressed size exceeds {MAX_EPRINT_BYTES} bytes")
                    expanded.write(chunk)
                data = expanded.getvalue()
        if b"\0" in data[:512] or data[257:262] == b"ustar":
            return _latex_from_tar(data)
        if len(data) > MAX_TEX_BYTES:
            raise UnreadableEprint(f"arXiv source size exceeds {MAX_TEX_BYTES} bytes")
        t = data.decode("utf-8", "replace")
        return t if r"\begin{document}" in t or r"\section" in t else None
    except UnreadableEprint:
        raise
    except Exception as exc:
        raise UnreadableEprint(f"invalid arXiv e-print: {exc}") from exc


def _latex_from_tar(data):
    # Inspect raw headers before any PAX, GNU sparse or long-name processing.
    texs = {}
    total = offset = count = 0
    while offset < len(data):
        header = data[offset:offset + 512]
        offset += 512
        if header == ZERO_BLOCK and (offset == len(data) or data[offset:offset + 512] == ZERO_BLOCK):
            break
        count += 1
        if count > MAX_TAR_MEMBERS:
            raise UnreadableEprint(f"arXiv tar exceeds {MAX_TAR_MEMBERS} members")
        if len(header) != 512:
            raise UnreadableEprint("truncated arXiv tar header")
        checksum = sum(header[:148]) + 8 * 32 + sum(header[156:])
        if _tar_octal(header[148:156]) != checksum:
            raise UnreadableEprint("invalid arXiv tar checksum")
        kind = header[156:157]
        if kind not in (b"0", b"\0", b"5"):
            raise UnreadableEprint(f"unsupported arXiv tar type {kind!r}")
        size = _tar_octal(header[124:136])
        magic = header[257:265]
        if magic not in (POSIX_TAR_MAGIC, b"ustar  \0"):
            raise UnreadableEprint("expected arXiv ustar header")
        name = header[:100].partition(b"\0")[0]
        if not name:
            raise UnreadableEprint("empty arXiv tar name")
        if kind == b"5":
            if size:
                raise UnreadableEprint("nonzero arXiv tar directory size")
            continue
        if magic == POSIX_TAR_MAGIC:  # Old GNU stores metadata here instead of a prefix.
            prefix = header[345:500].partition(b"\0")[0]
            if prefix:
                name = prefix + b"/" + name
        keep = name.endswith((b".tex", b".bbl"))
        if keep and size >= TEX_MEMBER_LIMIT:
            raise UnreadableEprint(f"arXiv tar member outside size limit (< {TEX_MEMBER_LIMIT} bytes)")
        start = offset
        offset += (size + 511) // 512 * 512
        if offset > len(data):
            raise UnreadableEprint("truncated arXiv tar member")
        if keep:
            total += size + len(name)
            if total > MAX_TEX_BYTES:
                raise UnreadableEprint(f"arXiv cumulative source size exceeds {MAX_TEX_BYTES} bytes")
            texs[name.decode("utf-8", "replace")] = data[start:start + size].decode("utf-8", "replace")
    if not texs:
        return None
    main = [n for n, c in texs.items() if r"\documentclass" in c]
    main_names = set(main)
    order = main + sorted(n for n in texs if n not in main_names)
    return "\n\n".join(f"%%%%% FILE {n} %%%%%\n{texs[n]}" for n in order)


PDF_ONLY = False  # --pdf-only: simulates a source available only as PDF
T = None          # date of the question (--T): nothing dated on or after T is read; no T -> no full text at all
LATER = ("open-access full text = the version deposited now: it may carry corrections or updates made on/after T "
         "(not datable); a passage found only in the full text is to be weighed against the record and abstract")


def before_T(d):
    """A date (date, or ISO string, partial allowed: upper bound of the period) strictly before T; unknown -> False."""
    if isinstance(d, dt.date): return d < T
    m = re.match(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", str(d or ""))
    if not m: return False
    y, mo, da = int(m.group(1)), int(m.group(2) or 12), m.group(3)
    if y < 2:
        raise ValueError("invalid publication year")
    up = dt.date(y, mo, int(da)) if da else (dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1))
    return up < T


def refuse(status, reason, **kw):
    return dict(status=status, reason=reason, **kw)


def ok(r):
    return bool(r) and str(r.get("status", "")).startswith("OK")


def arxiv_versions(base):
    """[(n, submission date UTC)] from arXiv OAI-PMH (arXivRaw, documented API); [] unknown id; None host unreachable or unreadable."""
    s, ct, d, _ = get("https://oaipmh.arxiv.org/oai?" + urllib.parse.urlencode(
        {"verb": "GetRecord", "identifier": "oai:arXiv.org:" + base, "metadataPrefix": "arXivRaw"}))
    if s != 200 or not d:
        return None
    try:
        root = ET.fromstring(d)
    except ET.ParseError:
        return None
    if any(e.get("code") == "idDoesNotExist" for e in root.iter("{http://www.openarchives.org/OAI/2.0/}error")):
        return []
    out = []
    for v in root.iter("{http://arxiv.org/OAI/arXivRaw/}version"):
        try:
            out.append((int(v.get("version", "v0")[1:]), email.utils.parsedate_to_datetime(v.findtext("{http://arxiv.org/OAI/arXivRaw/}date")).astimezone(dt.timezone.utc).date()))
        except (TypeError, ValueError, OverflowError):    # OverflowError: year 9999 shifted by a timezone, or an absurd offset
            return None                                   # an undatable version: nothing can be pinned
    return sorted(out)


ARXIV_ID = re.compile(r"(?i:arxiv:)?([0-9]{4}\.[0-9]{4,5}|[A-Za-z][A-Za-z.-]{0,31}/[0-9]{7})(?:v([1-9][0-9]{0,8}))?", re.ASCII)


def via_arxiv(aid, out, eprint_errors=None):
    """The last version submitted before T (arXivRaw dates); an explicit vN is a ceiling. LaTeX -> HTML -> PDF of THAT version only."""
    m = ARXIV_ID.fullmatch(aid)
    if not m:
        return refuse("REFUSED", "invalid arXiv identifier")
    base, want = m.group(1), m.group(2)
    vs = arxiv_versions(base)
    if vs is None:
        return refuse("SOURCE-UNAVAILABLE", "arXiv version history unreachable (oaipmh.arxiv.org): no version datable, nothing read")
    if not vs:
        return refuse("SOURCE-UNAVAILABLE", f"arXiv {base}: unknown identifier")
    seen = [(n, d) for n, d in vs if before_T(d) and (not want or n <= int(want))]
    if not seen:
        return refuse("REFUSED", f"no arXiv version of {base} submitted before T {T} (v1: {vs[0][1]})")
    n, d = seen[-1]
    vid = f"{base}v{n}"
    pin = {"version": f"v{n}", "version_date": d.isoformat(), "versions_total": len(vs), "later_versions_masked": n < vs[-1][0]}
    r = None
    if PDF_ONLY:
        s, ct, b, _ = get(f"https://arxiv.org/pdf/{vid}")
        r = write_pdf(out, b, "arxiv-pdf", f"https://arxiv.org/pdf/{vid}") if s == 200 and b.startswith(b"%PDF") else None
    else:
        s, ct, b, _ = get(f"https://arxiv.org/e-print/{vid}")
        if s == 200 and b and not b.startswith(b"%PDF"):
            try:
                tex = latex_from_eprint(b)
            except UnreadableEprint as exc:
                tex = None
                if eprint_errors is not None:
                    eprint_errors[vid] = str(exc)
            if tex and len(tex) > 2000:
                r = write(out, tex, "arxiv-latex", f"https://arxiv.org/e-print/{vid}")
        if not r:
            s, ct, b, _ = get(f"https://arxiv.org/html/{vid}")
            t = html_to_text(b) if s == 200 and b else ""
            if len(t) > 5000:
                r = write(out, t, "arxiv-html", f"https://arxiv.org/html/{vid}")
        if not r:
            s, ct, b, _ = get(f"https://arxiv.org/pdf/{vid}")
            if s == 200 and b.startswith(b"%PDF"):
                r = write_pdf(out, b, "arxiv-pdf", f"https://arxiv.org/pdf/{vid}")
    return dict(r, **pin) if r else refuse("SOURCE-UNAVAILABLE", f"arXiv {vid} (last version before T): no LaTeX, HTML nor PDF obtained", **pin)


def _object(value):
    if not isinstance(value, dict):
        raise ValueError("expected JSON object")
    return value


def _records(value):
    if not isinstance(value, list):
        raise ValueError("expected JSON array")
    for item in value:
        _object(item)
    return value


def _strings(record, *keys):
    for key in keys:
        value = record.get(key)
        if value is not None:
            if not isinstance(value, str):
                raise ValueError(f"invalid {key}")
            value.encode("utf-8")  # Reject lone surrogates before writing meta.json.


def _date_field(record, key):
    _strings(record, key)
    value = record.get(key)
    if value and not re.match(r"\d{4}", value):
        raise ValueError(f"invalid {key}")
    return before_T(value) if T is not None else False  # Also validates calendar dates.


def epmc_record(query):
    attempts = []
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
        {"query": query, "format": "json", "resultType": "lite"})
    data, failure = pmc_get(url, "Europe PMC metadata", attempts)
    if failure:
        return refuse("SOURCE-UNAVAILABLE", attempts[0] + ", publication date unverified", attempts=attempts)
    try:
        results = _object(_object(json.loads(data))["resultList"])
        res = _records(results["result"])
        for row in res:
            _strings(row, "pmcid", "isOpenAccess")
            _date_field(row, "firstPublicationDate")
            if "reason" in row or (row.get("pmcid") and not re.fullmatch(r"PMC[0-9]+", row["pmcid"])):
                raise ValueError("invalid Europe PMC record")
    except (ValueError, KeyError, RecursionError):
        return refuse("SOURCE-UNAVAILABLE", "Europe PMC metadata unreadable, publication date unverified")
    return next((r for r in res if r.get("pmcid") and r.get("isOpenAccess") == "Y"), None) or next((r for r in res if r.get("pmcid")), None)


def via_epmc(pmcid, out, rec=None):
    """Europe PMC full-text XML, only when the article's first publication date is before T; flagged: the OA text may be a later corrected version."""
    if not re.fullmatch(r"PMC[0-9]+", pmcid): return refuse("REFUSED", "invalid PMCID")
    rec = rec or epmc_record(f"PMCID:{pmcid}") or {}
    if "status" in rec and "reason" in rec: return rec
    fp = rec.get("firstPublicationDate")
    if not fp:
        return refuse("REFUSED", f"{pmcid}: first publication date unknown (Europe PMC): full text not read")
    if not before_T(fp):
        return refuse("REFUSED", f"{pmcid}: first published {fp}, on/after T {T}")
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    attempts = []
    data, failure = pmc_get(url, "Europe PMC", attempts)
    text = article_text(data)
    if text:
        return dict(write(out, text, "europepmc-xml", url), first_publication_date=fp, warning=LATER)
    if not failure: attempts[-1] += " unusable article XML"
    return via_pmc_bucket(pmcid, out, fp, attempts)


def http_failure(status):
    if status == 0: return "transport outage (retry later)"
    if 500 <= status < 600: kind = "outage (retry later)"
    elif status in PMC_POLICY["stop"]: kind = "barrier"
    elif status in (404, 410): kind = "absent"
    else: kind = "request failed"
    return f"HTTP {status} {kind}"


def pmc_get(url, label, attempts):
    status, content, data, _ = get(url)
    if status == 403 and urllib.parse.urlsplit(url).hostname == PMC_BUCKET:
        # A missing object can return 403. Try the next version, never the same object.
        reason = "HTTP 403 absent or access denied (indistinguishable)"
        attempts.append(f"{label} {reason}")
        return b"", reason
    if status != 200:
        reason = "timeout outage (retry later)" if not status and "tim" in content.lower() else http_failure(status)
        attempts.append(f"{label} {reason}")
        return b"", "barrier" if status in PMC_POLICY["stop"] else reason
    if "html" in content.lower() or data.lstrip().lower().startswith((b"<html", b"<!doctype html")):
        block = access_block(data, {})
        kind = "barrier: " + block if block else "unexpected HTML"
    else:
        kind = ""
    attempts.append(f"{label} HTTP 200 {kind}".strip())
    return (b"" if kind else data), ("barrier" if kind.startswith("barrier") else kind)


def article_text(data):
    if not data or len(data) > MAX_BYTES: return None
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        return None
    if root.tag.split("}")[-1] != "article": return None
    text = xml_to_text(data)
    return text if len(text) > 3000 else None


def via_pmc_bucket(pmcid, out, fp, attempts):
    """Metadata first. A negative flag never clears a Crossref notice or an unknown check."""
    meta = {}
    for version in (1, 2, 3):
        name = f"{pmcid}.{version}"
        base = f"https://{PMC_BUCKET}/{name}/{name}"
        label = "PMC Open Data " + name
        raw, failure = pmc_get(base + ".json", label + ".json", attempts)
        if failure == "barrier": break
        if failure: continue
        try:
            card = _object(json.loads(raw))
            _strings(card, "license_code", "doi", "title", "xml_md5", "md5_xml")
            if not isinstance(card.get("pmid"), int):
                _strings(card, "pmid")
            if isinstance(card.get("is_retracted"), (list, dict)):
                raise ValueError("invalid retraction flag")
            if card.get("md5") is not None:
                _strings(_object(card["md5"]), name + ".xml", "xml")
        except (ValueError, RecursionError):
            attempts[-1] += " invalid metadata"
            continue
        meta = {k: card.get(k) for k in ("license_code", "doi", "pmid", "title")}
        meta["version"] = name
        if str(card.get("is_retracted")).lower() in ("true", "1", "yes", "y"):
            meta["is_retracted"] = True
            attempts[-1] += " retracted (PMC flag)"
            break
        license_code = str(meta["license_code"] or "").strip().upper()
        if not re.fullmatch(r"(?:CC[ _-]?BY|CC[ _-]?0)(?:[ _-]?[1-4]\.0)?", license_code):
            attempts[-1] += " license restricted or unknown"
            break
        data, failure = pmc_get(base + ".xml", label + ".xml", attempts)
        if failure == "barrier": break
        if failure: continue
        md5 = card.get("xml_md5") or card.get("md5_xml")
        checksums = card.get("md5")
        if not md5 and isinstance(checksums, dict):
            md5 = checksums.get(name + ".xml") or checksums.get("xml")
        if md5 and hashlib.md5(data, usedforsecurity=False).hexdigest() != str(md5).lower():
            attempts[-1] += " XML checksum mismatch"
            continue
        text = article_text(data)
        if text:
            return dict(write(out, text, "pmc-open-data-xml", base + ".xml"), first_publication_date=fp,
                        warning=LATER, attempts=attempts, **meta)
        attempts[-1] += " unusable article XML"
    return refuse("SOURCE-UNAVAILABLE", pmcid + ": " + "; ".join(attempts), attempts=attempts, **meta)



RXIV_HOSTS = {"biorxiv": "www.biorxiv.org", "medrxiv": "www.medrxiv.org"}


def via_rxiv(doi, out, metadata_errors=None):
    """bioRxiv / medRxiv: the version is pinned on api.biorxiv.org (last posted before T). Its full text (PDF, JATS XML) is served only by
    www.biorxiv.org / www.medrxiv.org, never called (robots.txt disallows AI crawlers; plugins/biology.md); the Europe PMC copy of a preprint
    is of unknown version. So: no full text, the reason names the version; the verifier reads that version's abstract through the gateway."""
    doi = re.sub(r"v\d+$", "", doi.strip().lower())
    errors = []
    for server in (["medrxiv", "biorxiv"] if len(doi.rsplit(".", 1)[-1]) == 8 else ["biorxiv", "medrxiv"]):
        s, ct, d, _ = get(f"https://api.biorxiv.org/details/{server}/{doi}/na/json")
        if s != 200:
            return refuse("SOURCE-UNAVAILABLE", f"api.biorxiv.org answered {s or ct[:60]}: versions not datable, nothing read")
        try:
            coll = _records(_object(json.loads(d))["collection"])
            for row in coll:
                version = row.get("version")
                if (not isinstance(version, (str, int)) or not re.fullmatch("[0-9]{1,9}", str(version))
                        or not row.get("date")):
                    raise ValueError("invalid version or date")
            coll.sort(key=lambda row: int(row["version"]))
            seen = [row for row in coll if _date_field(row, "date")]
        except (ValueError, KeyError, RecursionError):
            errors.append(f"api.biorxiv.org {server} metadata unreadable")
            if metadata_errors is not None:
                metadata_errors.append(errors[-1])
            continue
        if not coll:
            continue
        if not seen:
            return refuse("REFUSED", f"no {server} version of {doi} posted before T {T} (v1: {coll[0].get('date')})", server=server)
        v = seen[-1]
        return refuse("SOURCE-UNAVAILABLE", f"{server} v{v.get('version')} ({v.get('date')}) is the last version before T; its full text is only "
                      f"on {RXIV_HOSTS[server]} (robots.txt disallows AI crawlers, never called): no legitimate version-pinned copy, abstract of "
                      "that version through the gateway", server=server, version="v" + str(v.get("version")), version_date=v.get("date"),
                      versions_total=len(coll), later_versions_masked=len(seen) < len(coll))
    return refuse("SOURCE-UNAVAILABLE", "; ".join(errors) or f"{doi}: not found on api.biorxiv.org")


def via_doi(doi, out, eprint_errors=None, metadata_errors=None):
    if metadata_errors is None:
        metadata_errors = []
    m = re.match(r"10\.48550/arxiv\.(.+)", doi, re.I)
    if m:
        return via_arxiv(m.group(1), out, eprint_errors)
    if re.match(r"10\.(1101|64898)/(\d{4}\.\d{2}\.\d{2}\.)?\d{6,8}(v\d+)?$", doi):
        return via_rxiv(doi, out, metadata_errors)        # terminal: Europe PMC / Unpaywall would serve the latest or the published version
    last = None
    rec = None if PDF_ONLY else epmc_record(f'DOI:"{doi}"')
    if rec and "reason" in rec:
        metadata_errors.append(rec["reason"])
        last, rec = rec, None
    if rec:
        r = via_epmc(rec["pmcid"], out, rec)
        if ok(r) or r.get("is_retracted"):
            return r
        last = r
    if not CONTACT:  # Unpaywall requires a contact address: set VP_CONTACT to enable this step
        return last
    s, ct, d, _ = get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={urllib.parse.quote(CONTACT)}")
    if s != 200:
        return last or refuse("SOURCE-UNAVAILABLE", "Unpaywall " + http_failure(s))
    try:
        u = _object(json.loads(d))
        if not any(key in u for key in ("best_oa_location", "oa_locations", "published_date")):
            raise ValueError("missing Unpaywall fields")
    except (ValueError, RecursionError):
        metadata_errors.append("Unpaywall metadata unreadable")
        return refuse("SOURCE-UNAVAILABLE", metadata_errors[-1])
    # A bad publisher date does not prevent independent arXiv or PMC checks.
    try:
        published = _date_field(u, "published_date")
    except ValueError:
        published = None
        metadata_errors.append("Unpaywall publication date unreadable")
        last = refuse("SOURCE-UNAVAILABLE", metadata_errors[-1])
    locations = u.get("oa_locations", [])
    if not isinstance(locations, list):
        metadata_errors.append("Unpaywall locations unreadable")
        last = refuse("SOURCE-UNAVAILABLE", metadata_errors[-1])
        locations = []
    locs = []
    if u.get("best_oa_location") is not None:
        locations.insert(0, u["best_oa_location"])
    for loc in locations:
        try:
            _strings(_object(loc), "url_for_landing_page", "url_for_pdf", "url", "version")
        except ValueError:
            if "Unpaywall location unreadable" not in metadata_errors:
                metadata_errors.append("Unpaywall location unreadable")
            last = refuse("SOURCE-UNAVAILABLE", "Unpaywall location unreadable")
            continue
        locs.append(loc)
    tried = {rec["pmcid"]} if rec else set()
    for loc in locs:
        for url in (loc.get("url_for_landing_page"), loc.get("url_for_pdf"), loc.get("url")):
            a = re.search(r"arxiv\.org/(?:abs|pdf)/([^/?#v]+(?:v\d+)?)", url or "")
            p = None if a else re.search(r"(PMC\d+)", url or "")
            k = (a or p) and (a or p).group(1)
            if not k or k in tried:
                continue
            if a:
                try:
                    base, _, version = k.partition("v")
                    if not base.strip() or "\n" in base:
                        raise ValueError("missing arXiv identifier")
                    if version and not re.fullmatch(r"[0-9]{1,9}", version):
                        raise ValueError("arXiv version out of range")
                except ValueError:
                    last = refuse("SOURCE-UNAVAILABLE", "Unpaywall arXiv identifier unreadable")
                    continue
            tried.add(k)
            r = via_arxiv(k, out, eprint_errors) if a else via_epmc(k, out)     # arXiv: version pinned before T, whatever the journal date; PMC: its date rule
            if ok(r) or (r and r.get("is_retracted")):
                return r
            if not last or not last.get("attempts"): last = r or last
    pd = u.get("published_date")
    if published is None:
        return refuse("SOURCE-UNAVAILABLE", "Unpaywall publication date unreadable")
    if not published:    # a publisher or repository copy is dated by the article: published on/after T or undated -> not read
        if last and last.get("attempts"): return last
        return refuse("REFUSED", f"{doi}: published {pd or 'date unknown'} (Unpaywall), not before T {T}: publisher copy not read") if locs else last
    for loc in locs:
        for url in (loc.get("url_for_pdf"), loc.get("url_for_landing_page")):
            if not url or re.search(r"arxiv\.org/|(bio|med)rxiv\.org/|PMC\d+", url):
                continue    # arXiv and PMC copies: only through their version / date rule above; bioRxiv / medRxiv hosts: never called
            host, _ = _destination(url)
            if _requires_date_check(host.rstrip(".")):
                raise FetchRefused(f"publisher URL for {host} requires a version or publication date check")
            s, ct, d, final = get(url)
            block = access_block(d, {}) if "html" in ct else None
            if block or s != 200:
                reason = "publisher barrier: " + block if block else "publisher " + http_failure(s)
                if last: last["reason"] += "; " + reason
                else: last = refuse("SOURCE-UNAVAILABLE", reason)
                continue
            if d.startswith(b"%PDF"):
                return dict(write_pdf(out, d, "unpaywall-pdf", final), published_date=pd, oa_version=loc.get("version"), warning=LATER)
            if s == 200 and "html" in ct:
                t = html_to_text(d)
                if len(t) > 15000:  # publisher page with the full text, not a mere abstract
                    return dict(write(out, t, "unpaywall-html", final), published_date=pd, oa_version=loc.get("version"), warning=LATER)
    return last


def write(out, text, method, url):
    with open(os.path.join(out, "source.txt"), "w") as f: f.write(text)
    return {"status": "OK", "method": method, "url": url, "chars": len(text)}


def pdf_to_text(path):
    """Text of a PDF via pypdf (optional dependency: installed package, or a _vendor directory next to this file)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_vendor"))
    try:
        import pypdf
        reader = pypdf.PdfReader(path)
        pages = [f"=== PAGE {i + 1} ===\n" + (p.extract_text() or "") for i, p in enumerate(reader.pages)]
        return "\n\n".join(pages)
    except Exception:  # pypdf missing, encrypted, corrupted or scanned PDF...
        return ""


def write_pdf(out, data, method, url):
    path = os.path.join(out, "source.pdf")
    with open(path, "wb") as f: f.write(data)
    text = pdf_to_text(path)
    if len(text) > 3000:
        with open(os.path.join(out, "source.txt"), "w") as f: f.write(text)
        return {"status": "OK", "method": method + "-text", "url": url, "chars": len(text),
                "note": "text extracted from the PDF (pypdf): tables and formulas possibly out of order"}
    return {"status": "OK-PDF", "method": method, "url": url, "bytes": len(data),
            "note": "no extractable text (scan, or pypdf not installed): the agent reads source.pdf directly"}


def dumps_meta(record, indent=None):
    """JSON text that can always be encoded: an identifier read from argv may carry lone surrogates (non-UTF-8 bytes),
    which ensure_ascii=False cannot encode; the ASCII escape form is still read back as the same string."""
    text = json.dumps(record, ensure_ascii=False, indent=indent)
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        text = json.dumps(record, ensure_ascii=True, indent=indent)
    return text


def write_meta(path, record):
    """Atomic: a failure while writing must never destroy a valid meta.json (temporary file in the same directory, then os.replace)."""
    text = dumps_meta(record, indent=1)
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--arxiv"); g.add_argument("--doi"); g.add_argument("--pmcid")
    ap.add_argument("--out", required=True)
    ap.add_argument("--T", default=None, help="date of the question YYYY-MM-DD: only versions dated before T are read; absent -> no full text")
    ap.add_argument("--pdf-only", action="store_true", help="use only the PDF (sources available as PDF only)")
    a = ap.parse_args()
    if a.arxiv is not None:
        identifier, valid = a.arxiv, ARXIV_ID.fullmatch(a.arxiv)
    elif a.pmcid is not None:
        identifier, valid = a.pmcid, re.fullmatch(r"PMC[0-9]{1,32}", a.pmcid)
    else:
        identifier = a.doi
        valid = len(identifier) <= 2048 and identifier.isprintable() and re.fullmatch(r"10\.[0-9]+(?:\.[0-9]+)*/\S+", identifier)
    os.makedirs(a.out, exist_ok=True)
    mp = os.path.join(a.out, "meta.json")
    metadata_errors = []
    try:
        with open(mp) as f: m = _object(json.load(f))
        _strings(m, "status", "id", "T", "T_rule")
        json.dumps(m, ensure_ascii=False).encode("utf-8")
    except OSError:
        m = {}
    except (ValueError, RecursionError):
        metadata_errors.append("cached meta.json unreadable")
        m = {}
    if valid and str(m.get("status", "")).startswith("OK") and m.get("T") and m.get("T") == a.T and m.get("T_rule") and m.get("id") == identifier:
        print(dumps_meta(m)); return
    for f in ("source.txt", "source.pdf"):          # a copy fetched for another T (or before the T rule) is never reused
        if os.path.exists(os.path.join(a.out, f)):
            os.remove(os.path.join(a.out, f))
    t0 = time.time()
    global PDF_ONLY, T
    PDF_ONLY = a.pdf_only
    try:
        T = dt.date.fromisoformat(a.T[:10]) if a.T else None
    except ValueError:
        T = None
    eprint_errors = {}  # Preserve diagnostics even if Unpaywall selects a different copy.
    if not valid:
        r = refuse("REFUSED", "invalid identifier")
    elif T is None:
        r = refuse("REFUSED", "no valid date T: full text refused (the latest versions may postdate the question); abstract only, through the gateway")
    else:
        try:
            if a.arxiv:
                r = via_arxiv(a.arxiv, a.out, eprint_errors)
            elif a.pmcid:
                r = via_epmc(a.pmcid, a.out)
            else:
                r = via_doi(a.doi, a.out, eprint_errors, metadata_errors)
        except FetchRefused as exc:
            r = refuse("REFUSED", str(exc))
        r = r or refuse("SOURCE-UNAVAILABLE", "no usable free copy found")
    if metadata_errors:
        r["metadata_errors"] = metadata_errors
    if eprint_errors:
        r["eprint_errors"] = eprint_errors
    r.update({"id": identifier, "T": a.T, "T_rule": "versions dated before T only", "seconds": round(time.time() - t0, 1)})
    write_meta(mp, r)
    print(dumps_meta(r))


if __name__ == "__main__":
    main()
