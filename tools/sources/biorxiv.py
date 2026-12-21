# SPDX-License-Identifier: Apache-2.0
"""search-biorxiv covers all Europe PMC preprints. search-medrxiv limits the search to medRxiv.
For openRxiv, api.biorxiv.org dates each version without a key. Read biorxiv:<DOI>, medrxiv:<DOI>
or an openRxiv DOI (bare or prefixed with doi:) for the latest version posted before T."""
import re
import time
import urllib.error, urllib.parse, urllib.request
from sources._common import abstract_text, PartialSearchTimeout, ProviderError, _before, extra_ok, jget, search_deadline
from sources.crossref import crossref_batch
from sources._authors import byline
from sources.europepmc import epmc_authors, EPMC, _results
from sources.doi import citing_doi, references_doi, related_work
from sources.openalex import oa_work


RXIV = 'https://api.biorxiv.org/details/'
RXIV_SERVER = {'biorxiv': 'bioRxiv', 'medrxiv': 'medRxiv'}
RXIV_DOI = r'10\.(?:1101|64898)/(?:\d{4}\.\d{2}\.\d{2}\.)?\d{6,8}'   # openRxiv preprint DOIs (10.64898 for new posts, measured 2026-10-28); 10.1101/gad.x = CSHL journals


def rxiv_versions(server, doi):
    """Every version (sorted) of a preprint on api.biorxiv.org; [] when the server has no such post; ProviderError on any other answer."""
    r = jget(RXIV + server + '/' + doi + '/na/json')
    st = str(((r.get('messages') or [{}])[0] or {}).get('status') or '')
    if st != 'ok':
        if 'no posts' in st.lower(): return []
        raise ProviderError(f'provider_error: api.biorxiv.org answered "{st[:60]}" (not an empty result)')
    return sorted(r.get('collection') or [], key=lambda v: int(v['version']) if str(v.get('version', '')).isdigit() else 0)


def rxiv_item(server, doi, rows, B, epmc=None, with_abstract=False):
    """Barrier: preprint DOI, published-article DOI (any date) and every title (all versions, Europe PMC) against the forbidden lists; first
    version posted < T (and Europe PMC first publication and indexing < T when the hit comes from a search); no date -> refused.
    Served: the latest version posted < T; later versions are never read (later_versions_masked); published_doi set by rxiv_published."""
    pub = next((v.get('published') for v in reversed(rows) if v.get('published') not in (None, '', 'NA')), None)
    first = rows[0] if rows else {}
    dates = [first.get('date')] + ([epmc.get('firstPublicationDate'), epmc.get('firstIndexDate')] if epmc is not None else [])
    if not rows or not extra_ok(B, [doi, server + ':' + doi, pub], dates, [v.get('title') for v in rows] + [(epmc or {}).get('title')]): return None
    seen = [v for v in rows if _before(v.get('date'), B)]
    if not seen: B.excluded += 1; return None
    cur = seen[-1]; ver = str(cur.get('version') or '')
    it = {'id': 'doi:' + doi, 'doi': doi, 'server': RXIV_SERVER[server], 'title': cur.get('title'), 'year': first['date'][:4], 'date': first['date'][:10],
          'authors': [byline(s) for s in (cur.get('authors') or '').split(';') if s.strip()] or epmc_authors(epmc or {}),
          'date_version': (cur.get('date') or '')[:10], 'version': ver, 'journal': RXIV_SERVER[server], 'first_author': (cur.get('authors') or '').split(';')[0].strip() or None,
          'category': cur.get('category'), 'license': cur.get('license'), 'type': 'preprint', 'peer_review': 'not peer reviewed (preprint)',
          'later_versions_masked': len(seen) < len(rows), 'published_doi': None, '_pub': pub,
          'url': f'https://www.{server}.org/content/{doi}v{ver}'}
    if with_abstract:
        # The API flattens list markup into adjacent tokens, even inside words.
        text = re.sub(r'[OC]_(?:LIST|LI|UL|OL)', ' ', cur.get('abstract') or '')
        it['abstract'] = abstract_text(text)
    return it


def rxiv_published(items, B):
    """The published-article link is shown only when Crossref attests its deposit AND publication < T (crossref_batch, strict); otherwise
    nothing is said about it (a publication on/after T is post-T knowledge). Not counted as an exclusion: the preprint itself stays."""
    pubs = [x['_pub'] for x in items if x.get('_pub')]; k = B.excluded
    try: ok = {c['id'][4:].lower(): c for c in crossref_batch(pubs, B)} if pubs else {}
    except Exception as exc:
        if search_deadline.get() is not None and _timed_out(exc): raise
        ok = {}  # Crossref unreachable: link not attested -> not shown
    finally:
        B.excluded = k
    for x in items:
        c = ok.get((x.pop('_pub', None) or '').lower())
        if c: x.update(published_doi=c['id'][4:], published_journal=c.get('journal'), published_year=c.get('year'))
    return items


SEARCH_SECONDS = 30


def _timed_out(exc):
    return isinstance(exc, TimeoutError) or isinstance(getattr(exc, 'reason', None), TimeoutError)


def search_rxiv(server, q, n, B):
    token = search_deadline.set(time.monotonic() + SEARCH_SECONDS)
    try:
        return _search_rxiv(server, q, n, B)
    except PartialSearchTimeout:
        raise
    except Exception as exc:
        failure = exc.__cause__ or exc
        code = getattr(failure, 'code', None)
        if _timed_out(failure):
            status = 'timeout outage'
        elif code in (401, 402, 403, 429, 451):
            status = 'access barrier'
        elif code and 400 <= code < 500:
            status = 'request refused'
        else:
            status = 'outage or unusable response'
        raise ProviderError(f'provider_error: preprint search {status} ({exc}), not an empty result') from exc
    finally:
        search_deadline.reset(token)


def _search_rxiv(server, q, n, B):
    scope = f' AND PUBLISHER:"{RXIV_SERVER[server]}"' if server else ''
    qq = f'({q}) AND SRC:PPR{scope} AND FIRST_PDATE:[{B.start} TO {B.eve}] AND FIRST_IDATE:[{B.start} TO {B.eve}]'
    r = jget(EPMC + 'search?format=json&resultType=lite&pageSize=' + str(n) + '&query=' + urllib.parse.quote(qq))
    out, seen, undated, down = [], set(), 0, None
    hits = _results(r, strict=True)
    # Allow for paced version lookups (1 request/s) and transport latency.
    search_deadline.set(search_deadline.get() + 2 * min(n, len(hits)))
    for h in hits:
        publisher = (h.get('bookOrReportDetails') or {}).get('publisher') or h.get('publisher')
        doi = (h.get('doi') or '').strip().lower()
        base = re.sub(r'v\d+$', '', doi)
        withdrawn = 'preprint-withdrawal' in str(h.get('pubType') or '').lower()
        if h.get('versionDate') and not _before(h['versionDate'], B): B.excluded += 1; continue
        if re.fullmatch(RXIV_DOI, base):
            if base in seen: continue
            seen.add(base)
            if down: undated += 1; continue
            name = server or str(publisher or '').lower()
            try: name, rows = rxiv_lookup(name if name in RXIV_SERVER else None, base)
            except Exception as e: down = e; undated += 1; continue
            if not rows: B.excluded += 1; continue
            x = rxiv_item(name, base, rows, B, epmc=h)
            if not x: continue
        else:
            ident = 'doi:' + doi if doi else h.get('id')
            if not ident or server: B.excluded += 1; continue
            if ident in seen: continue
            seen.add(ident)
            date = h.get('firstPublicationDate')
            dates = [date, h.get('firstIndexDate')]
            if not extra_ok(B, [ident, doi, h.get('id')], dates, [h.get('title')]): continue
            x = dict(id=ident, doi=doi or None, title=h.get('title'), date=date, year=date[:4],
                     authors=epmc_authors(h), server=publisher, journal=publisher, first_author=(h.get('authorString') or '').split(',')[0],
                     type='preprint', peer_review='not peer reviewed (preprint)')
        if withdrawn: x.update(type='Preprint-withdrawal', withdrawn=True)
        out.append(x)
    if down and not _timed_out(down):
        raise ProviderError(f'api.biorxiv.org unavailable ({down}), {undated} hits not datable') from down
    if not down:
        try:
            return rxiv_published(out, B), r.get('hitCount')
        except Exception as exc:
            if not _timed_out(exc): raise
            down = exc
    if not out: raise down
    for item in out: item.pop('_pub', None)
    detail = f'{undated} hits not datable' if undated else 'publication links unavailable'
    raise PartialSearchTimeout(out, r.get('hitCount'), f'Preprint search timeout: {detail}') from down


def search_biorxiv(q, n, B):
    """All Europe PMC preprints, retaining openRxiv version checks."""
    return search_rxiv(None, q, n, B)


def search_medrxiv(q, n, B):
    """medRxiv preprints: same route as search_biorxiv (PUBLISHER medRxiv)."""
    return search_rxiv('medrxiv', q, n, B)


def rxiv_ident(ident):
    """'biorxiv:<doi>' | 'medrxiv:<doi>' -> (server, doi); 'doi:<openRxiv preprint DOI>' or the bare DOI -> (None, doi); else None."""
    p, _, v = ident.strip().partition(':'); p = p.lower()
    if p in RXIV_SERVER: return p, v.strip()
    d = re.sub(r'v\d+$', '', (v if p == 'doi' else ident).strip().replace('https://doi.org/', '').lower())
    return (None, d) if re.fullmatch(RXIV_DOI, d) else None


def rxiv_lookup(server, doi):
    """-> (server, rows); an unnamed server: medRxiv first for an 8-digit suffix, else bioRxiv, then the other one."""
    for s in [server] if server else (['medrxiv', 'biorxiv'] if len(doi.rsplit('.', 1)[-1]) == 8 else ['biorxiv', 'medrxiv']):
        rows = rxiv_versions(s, doi)
        if rows: return s, rows
    return server, []


def read_rxiv(server, doi, B, published=True):
    """Notice and abstract of the latest version posted before T (v1 < T required)."""
    doi = re.sub(r'v\d+$', '', doi.strip().replace('https://doi.org/', '').lower())
    if not re.fullmatch(RXIV_DOI, doi): return {'refusal': 'expected form biorxiv:<DOI> | medrxiv:<DOI>, e.g. biorxiv:10.1101/2020.03.22.002386'}
    s, rows = rxiv_lookup(server, doi)
    if not rows: return {'refusal': 'not found on api.biorxiv.org'}
    it = rxiv_item(s, doi, rows, B, with_abstract=True)
    if not it: return {'refusal': 'after T or forbidden'}
    return rxiv_published([it], B)[0] if published else it


def rxiv_match(ident): return rxiv_ident(ident) is not None


def read_rxiv_ident(ident, B):
    r = rxiv_ident(ident)
    return read_rxiv(r[0], r[1], B)


def _posted(ident, B):
    """(server, doi) of a preprint whose v1 is before T, else None."""
    r = rxiv_ident(ident)
    return None if 'refusal' in read_rxiv(r[0], r[1], B, published=False) else r


def citing_rxiv(ident, n, B):
    r = _posted(ident, B)
    return ([], 'document after T, forbidden or not found') if r is None else citing_doi('doi:' + r[1], n, B)


def references_rxiv(ident, n, B):
    r = _posted(ident, B)
    return ([], 'document after T, forbidden or not found') if r is None else references_doi('doi:' + r[1], n, B)


def related_rxiv(ident, n, B):
    r = _posted(ident, B)
    return ([], 'document after T, forbidden or not found') if r is None else related_work(oa_work('doi:' + r[1]), n, B)


SOURCE = {
    'name': 'biorxiv', 'order': 150,
    'engines': {'biorxiv': search_biorxiv, 'medrxiv': search_medrxiv},
    'ids': [{'prefix': 'biorxiv', 'form': r'10\.\S+'}, {'prefix': 'medrxiv', 'form': r'10\.\S+'}],
    'match': rxiv_match, 'read': read_rxiv_ident, 'citing': citing_rxiv, 'references': references_rxiv, 'related': related_rxiv,
    'plugins': ('biology',), 'access': 'api',
    'hosts': {'api.biorxiv.org': {'interval': 1.0, 'stop': (403, 429)}},       # no published limit: 1 req/s, stop on 403/429
    'terms': 'api.biorxiv.org (openRxiv), keyless; bioRxiv FAQ: free and unrestricted access, including machine analysis; www.biorxiv.org never called',
    'barrier': 'provider side (Europe PMC): FIRST_PDATE and FIRST_IDATE <= eve of T; local: publication and indexing < T, openRxiv v1 posted < T, metadata and abstract of the latest '
               'version posted < T; published link only when Crossref dates deposit and publication < T',
}
