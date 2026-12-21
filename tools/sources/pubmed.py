# SPDX-License-Identifier: Apache-2.0
"""PubMed (NCBI E-utilities): search-pubmed, read pmid:<n> (also a bare number). Optional NCBI_API_KEY (10 req/s instead of 3)."""
import urllib.error, urllib.parse, urllib.request
from sources._common import jget, live_key
import xml.etree.ElementTree as ET
from sources._articles import publication_end, published
from sources._authors import author, byline
import code_sources as sc
from sources._common import STATE, fetch


def ncbi_key():
    """NCBI_API_KEY as an E-utilities `api_key=` parameter (10 req/s instead of 3); '' without a key."""
    k = live_key('NCBI_API_KEY')
    return '&api_key=' + urllib.parse.quote(k) if k else ''


# ---------------------------------------------------------------- engines

def _bylines(records):
    # ESummary omits affiliations and ORCIDs. Enrich only approved PMIDs, in one batch.
    ids = {x['id'][5:]: x for x in records}
    if not ids: return
    try:
        raw = fetch('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=' + ','.join(ids) + ncbi_key())
        root = ET.fromstring(raw)
    except Exception: return  # keep the dated summary even when XML is unavailable
    for med in root.findall('./PubmedArticle/MedlineCitation'):
        record = ids.get(med.findtext('PMID'))
        if not record: continue
        authors = [author(a.findtext('LastName') or a.findtext('CollectiveName'), a.findtext('Initials'),
                          [e.text for e in a.findall('AffiliationInfo/Affiliation')],
                          a.findtext('Identifier[@Source="ORCID"]'), a.findtext('ForeName'))
                   for a in med.findall('Article/AuthorList/Author') if a.findtext('LastName') or a.findtext('CollectiveName')]
        if authors: record['authors'] = authors


def pubmed_summ(ids, B):
    if not ids: return []
    s = jget('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id=' + ','.join(ids) + ncbi_key())['result']
    out = []
    for i in ids:
        r = s.get(i, {})
        doi = next((a['value'] for a in r.get('articleids', []) if a.get('idtype') == 'doi'), None)
        hist = {h['pubstatus']: h['date'] for h in r.get('history', [])}
        dates = [hist.get('entrez'), r.get('epubdate') or r.get('sortpubdate')]
        if not B.ok(doi, *dates, title=r.get('title')): continue
        out.append({'id': f'pmid:{i}', 'doi': doi, 'title': r.get('title'), 'year': (r.get('pubdate') or '')[:4],
                    'authors': [byline(a['name'], affiliation=a.get('affiliation'), orcid=a.get('orcid'))
                                for a in r.get('authors') or [] if a.get('name')],
                    'journal': r.get('source'), 'first_author': (r.get('authors') or [{}])[0].get('name')})
    _bylines(out)
    return out


def search_pubmed(q, n, B, sort=None, before=None):
    end = publication_end(B, before, sort)
    if sort == 'cited': raise ValueError('PubMed does not rank by citations')
    order = 'pub_date' if sort == 'date' else 'relevance'
    if before: q = f'({q}) AND ("1800/01/01"[dp] : "{end:%Y/%m/%d}"[dp])'
    url = (f'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&sort={order}&datetype=edat&mindate={B.start:%Y/%m/%d}'
           f'&maxdate={B.eve:%Y/%m/%d}&retmax={n}&term=' + urllib.parse.quote(q) + ncbi_key())
    r = jget(url)['esearchresult']
    return published(pubmed_summ(r.get('idlist', []), B), before, sort), int(r.get('count', 0))


def read_pubmed(ident, B):
    """pmid:<n> or a bare number: the PubMed summary (dated < T) and its abstract (efetch, text)."""
    pmid = ident.split(':')[-1]
    meta = pubmed_summ([pmid], B)
    if not meta: return {'refusal': 'after T, forbidden or not found'}
    x = fetch(f'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={pmid}&rettype=abstract&retmode=text' + ncbi_key()).decode('utf-8', 'replace')
    return dict(meta[0], abstract=x[:6000])


def bare_pmid(ident): return ident.isdigit()


def check_key(state):
    """Live check of NCBI_API_KEY (setup_keys.py): one minimal esearch through fetch (a rejected key is retried without it and named)."""
    jget('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax=1&term=test' + ncbi_key())
    return 'refused' if 'NCBI_API_KEY' in sc.invalid_keys(STATE) else 'ok'


SOURCE = {
    'name': 'pubmed', 'order': 40,
    'engines': {'pubmed': {'search': search_pubmed, 'options': ('sort', 'before')}},
    'ids': [{'prefix': 'pmid', 'form': r'\d+', 'export': 'article', 'export_rank': 110}],
    'match': bare_pmid, 'read': read_pubmed,
    'plugins': ('biology',), 'access': 'api',
    'hosts': {'eutils.ncbi.nlm.nih.gov': {'interval': 0.45, 'retry_429': True}},
    'terms': 'NCBI E-utilities usage guidelines: 3 requests/s without a key, 10 with NCBI_API_KEY',
    'barrier': 'provider side: datetype=edat, mindate/maxdate = [start, eve of T]; local: Entrez date AND electronic (or sort) publication date < T, '
               'forbidden DOIs and titles (B.ok)',
    'key': {'vars': ('NCBI_API_KEY',), 'send': 'query:api_key', 'hosts': ('eutils.ncbi.nlm.nih.gov',), 'without': 'degraded',
            'reason': '3 req/s instead of 10', 'free': 'free, NCBI account', 'url': 'https://ncbiinsights.ncbi.nlm.nih.gov/2017/11/02/new-api-keys-for-the-e-utilities/',
            'suggest': ('PubMed with an NCBI key', '~5 min', True), 'labels': ['PubMed (NCBI)'], 'check': check_key,
            'rejected': {'codes': (400,), 'markers': (b'api key invalid', b'api key not wellformed')},   # NCBI: 400, or "not wellformed" for a mistyped key (2026-10-28)
            'interval_with_key': {'eutils.ncbi.nlm.nih.gov': 0.11}},
}
