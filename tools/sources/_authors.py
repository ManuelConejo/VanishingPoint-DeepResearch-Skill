# SPDX-License-Identifier: Apache-2.0
"""Article bylines. Preserve order and distinguish absent metadata from zero overlap."""
import re
import unicodedata
from collections import Counter

ET_AL = re.compile(r'(?i)\bet\s+al\.?\s*$')
PARTICLES = {'van', 'von', 'der', 'den', 'de', 'del', 'la', 'du', 'da', 'di', 'dos', 'das'}


def author(name, initials='', affiliation=None, orcid=None, given=''):
    name = ' '.join((name or '').split())
    initials = ''.join(c for c in initials or '' if c.isalpha()).upper()
    if not initials and given:
        initials = ''.join(w[0] for w in re.findall(r'[^\W\d_]+', given)).upper()
    if isinstance(affiliation, (str, dict)): affiliation = [affiliation]
    labels = [a if isinstance(a, str) else a.get('name') or a.get('affiliation') for a in affiliation or [] if isinstance(a, (dict, str))]
    return dict(name=name, initials=initials, affiliation='; '.join(dict.fromkeys(filter(None, labels))) or None,
                orcid=re.sub(r'^https?://orcid.org/', '', (orcid or '').strip(), flags=re.I).upper() or None)


def byline(label, **fields):
    label = (label or '').strip().rstrip('.')
    if ',' in label:
        family, given = label.split(',', 1)
        return author(family, given=given, **fields)
    parts = label.split()
    if len(parts) < 2: return author(label, **fields)
    if re.fullmatch(r'[A-Z.\-]{1,6}', parts[-1]):
        return author(' '.join(parts[:-1]), parts[-1], **fields)
    start = len(parts) - 1
    while start > 1 and parts[start - 1].casefold() in PARTICLES: start -= 1
    return author(' '.join(parts[start:]), given=' '.join(parts[:start]), **fields)


def bylines(values):
    if isinstance(values, str): values = [values]
    return [byline(v) for v in values or [] if isinstance(v, str) and v.strip()]


def crossref_authors(rows):
    return [author(a.get('family') or a.get('name'), affiliation=a.get('affiliation'), orcid=a.get('ORCID'), given=a.get('given'))
            for a in rows or [] if isinstance(a, dict) and (a.get('family') or a.get('name'))]


def _fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold()) if not unicodedata.combining(c))


def overlap(left, right, truncated=False):
    """Report observable pairs even when the complete count cannot be established."""
    matches, collisions = [], []
    result = dict(common_authors=None, matches=matches, collisions=collisions,
                  note='Reported bylines only. No conclusion about team or dataset independence.')
    if not left or not right:
        return dict(result, reason='truncated' if truncated else 'author list unavailable')

    def index(rows):
        ids, names = {}, {}
        for a in rows:
            oid = a['orcid']
            if oid:
                if oid in ids: continue
                ids[oid] = a
            if a['name']: names.setdefault(_fold(a['name']), []).append(a)
        return ids, names

    a, x = index(left)
    b, y = index(right)
    shared = a.keys() & b.keys()
    for oid in sorted(shared):
        matches.append(dict(left=a[oid], right=b[oid], by='orcid'))
    for name in sorted(x.keys() & y.keys()):
        left_counts = Counter(_fold(r['initials']) for r in x[name])
        right_counts = Counter(_fold(r['initials']) for r in y[name])
        for first in x[name]:
            for second in y[name]:
                if first['orcid'] and first['orcid'] == second['orcid']: continue
                i, j = _fold(first['initials']), _fold(second['initials'])
                if not (i.startswith(j) or j.startswith(i)): continue
                pair = dict(left=first, right=second)
                if (not i or i != j or (first['orcid'] and second['orcid'])
                        or first['orcid'] in shared or second['orcid'] in shared
                        or left_counts[i] > 1 or right_counts[j] > 1):
                    collisions.append(pair)
                else:
                    matches.append(dict(pair, by='name_and_initials'))
    if truncated: return dict(result, reason='truncated')
    if collisions: return dict(result, reason='ambiguous')
    if any(not (r['name'] and r['initials']) and not (r['orcid'] and all(t['orcid'] for t in other))
           for rows, other in ((left, right), (right, left)) for r in rows):
        return dict(result, reason='no comparable author identifiers')
    return dict(result, common_authors=len(matches), by_orcid=len(shared),
                by_name_and_initials=len(matches) - len(shared))
