# SPDX-License-Identifier: Apache-2.0
"""Publication window independent of the gateway's indexing and deposit checks."""
import datetime as dt
from sources._common import date_upper


def publication_end(B, before, sort):
    if sort == 'cited' and B.T < dt.date.today():
        raise ValueError('citation ranking is current only')
    return min(B.eve, dt.date(int(before) - 1, 12, 31)) if before else B.eve


def published(items, before, sort):
    if before:
        items = [x for x in items if date_upper(x.get('year')) and date_upper(x['year']).year < int(before)]
    if sort == 'cited':
        for x in items: x['as_of'] = 'now'
    return items
