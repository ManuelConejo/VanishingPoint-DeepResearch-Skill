# SPDX-License-Identifier: Apache-2.0
"""Europe PMC (EMBL-EBI REST): search-europepmc; helpers used by the DOI chaining and the preprint servers (epmc_resolve, epmc_date).
pmcid: is a card identifier only (not read by the gateway)."""
import urllib.error, urllib.parse, urllib.request
from sources._common import ProviderError, jget
from sources._articles import publication_end, published
from sources._authors import ET_AL, author, byline


def epmc_authors(r):
    out = []
    for a in (r.get('authorList') or {}).get('author') or []:
        ids = a.get('authorId') or []
        if isinstance(ids, dict): ids = [ids]
        oid = a.get('orcid') or next((i.get('value') for i in ids if isinstance(i, dict) and str(i.get('type')).upper() == 'ORCID'), None)
        aff = (a.get('authorAffiliationDetailsList') or {}).get('authorAffiliation') or a.get('affiliation')
        if a.get('lastName'):
            out.append(author(a['lastName'], a.get('initials'), aff, oid, a.get('firstName')))
        elif a.get('fullName') or a.get('collectiveName'):
            out.append(byline(a.get('fullName') or a['collectiveName'], affiliation=aff, orcid=oid))
    label = ET_AL.sub('', r.get('authorString') or '')
    return out or [byline(s) for s in label.split(',') if s.strip()]


def epmc_item(r, B):
    if not B.ok(r.get('doi'), r.get('firstIndexDate'), r.get('firstPublicationDate') or r.get('pubYear'), title=r.get('title')):
        return None
    ident = f"pmid:{r['pmid']}" if r.get('pmid') else (f"doi:{r['doi']}" if r.get('doi') else r.get('id'))
    return {'id': ident, 'doi': r.get('doi'), 'title': r.get('title'), 'year': r.get('pubYear'), 'authors': epmc_authors(r),
            'authors_truncated': bool(ET_AL.search(r.get('authorString') or '')),
            'journal': r.get('journalTitle') or ((r.get('journalInfo') or {}).get('journal') or {}).get('title'),
            'first_author': (r.get('authorString') or '').split(',')[0], 'type': r.get('pubType') or (r.get('pubTypeList') or {}).get('pubType')}


def search_europepmc(q, n, B, sort=None, before=None):
    end = publication_end(B, before, sort)
    qq = f'({q}) AND FIRST_IDATE:[{B.start} TO {B.eve}]'
    if before: qq += f' AND FIRST_PDATE:[1800-01-01 TO {end}]'
    order = {'date': '&sort=FIRST_PDATE_D%20desc', 'cited': '&sort=CITED%20desc'}.get(sort, '')
    r = jget('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core&pageSize=' + str(n) + '&query=' + urllib.parse.quote(qq) + order)
    rows = _results(r, strict=True)
    total = r.get('hitCount')
    if r.get('error') or any(not isinstance(i, dict) or not (i.get('pmid') or i.get('doi') or i.get('id')) for i in rows):
        raise ProviderError('Europe PMC: unusable response')
    if 'hitCount' in r:
        if not str(total).isdecimal() or int(total) < len(rows) or (not rows and int(total)):
            raise ProviderError('Europe PMC: inconsistent hit count')
        total = int(total)
    elif not rows:
        raise ProviderError('Europe PMC: empty page without hit count')
    out = [x for x in (epmc_item(i, B) for i in rows) if x]
    return published(out, before, sort), total


EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/'


def _results(response, strict):
    if not strict: return response.get('resultList', {}).get('result', [])
    listing = response.get('resultList') if isinstance(response, dict) else None
    rows = listing.get('result') if isinstance(listing, dict) else None
    if not isinstance(rows, list): raise ProviderError('Europe PMC: missing result list')
    return rows


def epmc_resolve(ident, B, strict=False):
    """-> (source, id, dated item) via Europe PMC; None when absent; refused when after T."""
    ident = ident.strip()
    q = f'EXT_ID:{ident.split(":")[-1]} AND SRC:MED' if ident.lower().startswith('pmid:') or ident.isdigit() else f'DOI:"{ident[4:] if ident.lower().startswith("doi:") else ident}"'
    res = _results(jget(EPMC + 'search?format=json&resultType=core&pageSize=1&query=' + urllib.parse.quote(q)), strict)
    if not res: return None
    return res[0]['source'], res[0]['id'], epmc_item(res[0], B)


def epmc_date(ids, B, strict=False):
    """Batch recheck (indexing AND publication date < T) of MED identifiers."""
    out = []
    for i in range(0, min(len(ids), 200), 50):
        q = '(' + ' OR '.join(f'EXT_ID:{x}' for x in ids[i:i + 50]) + f') AND SRC:MED AND FIRST_IDATE:[1800-01-01 TO {B.eve}]'
        r = jget(EPMC + 'search?format=json&resultType=core&pageSize=100&query=' + urllib.parse.quote(q))
        out += [x for x in (epmc_item(v, B) for v in _results(r, strict)) if x]
    return out


def epmc_page(resolved, offset, n, B):
    """Page the provider's raw list, including windows crossing a thousand-row boundary."""
    base = EPMC + f'{resolved[0]}/{resolved[1]}/citations?format=json&pageSize=1000'
    page, start = divmod(offset, 1000)
    rows, total = [], None
    while True:
        response = jget(base + (f'&page={page + 1}' if page else ''))
        listing = response.get('citationList') if isinstance(response, dict) else None
        citations = listing.get('citation') if isinstance(listing, dict) else None
        if not isinstance(citations, list):
            raise ProviderError('Europe PMC: missing citation list')
        count = response.get('hitCount')
        if count is not None:
            if not str(count).isdigit() or (citations and int(count) < page * 1000 + len(citations)):
                raise ProviderError('Europe PMC: invalid citation count')
            total = int(count)
        rows.extend(citations[start:start + n - len(rows)])
        if len(rows) >= n or len(citations) < 1000 or (total is not None and (page + 1) * 1000 >= total): break
        page += 1
        start = 0
    ids = [str(c['id']) for c in rows if c.get('source') == 'MED' and c.get('id')]
    B.excluded += len(rows) - len(ids)
    checked = {x['id']: x for x in epmc_date(ids, B, strict=True)}
    return [checked['pmid:' + i] for i in ids if 'pmid:' + i in checked], total, len(rows)


PMC_BUCKET = 'pmc-oa-opendata.s3.amazonaws.com'
PMC_POLICY = {'interval': 0.25, 'stop': (401, 402, 403, 429, 451)}


SOURCE = {
    'name': 'europepmc', 'order': 41,
    'engines': {'europepmc': {'search': search_europepmc, 'options': ('sort', 'before')}},
    'ids': [{'prefix': 'pmcid', 'form': r'PMC\d+', 'read': False, 'export': 'article', 'export_rank': 110}],
    'plugins': ('biology', 'cs-ai', 'finance'), 'access': 'api',
    'hosts': {'www.ebi.ac.uk': {'interval': 0.25}, PMC_BUCKET: PMC_POLICY},
    'terms': 'Europe PMC RESTful web service (EMBL-EBI terms of use), keyless. PMC Open Data full text is subject to each article license',
    'barrier': 'provider side: FIRST_IDATE in [start, eve of T]; local: first index date AND first publication date (or year) < T',
}
