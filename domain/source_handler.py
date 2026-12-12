"""替花融合召回。业务写入与关联状态变更共享一个事务。"""
import collections
from domain.bouquets import BouquetsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'bouquets'
COMMAND = 'source'
TITLE = '替花融合召回'
INPUTS = {
    'request_id': 'str',
    'city': 'str',
    'cultivar': 'str',
    'shade': 'str',
    'style': 'str',
    'need': 'int',
    'minute': 'int',
    'deadline': 'int',
}
OUTPUTS = ['lots', 'plans']


def apply(_u, body):
    shape(body, INPUTS)
    request_id = check('request_id', body['request_id'], str)
    city = check('city', body['city'], str)
    cultivar = check('cultivar', body['cultivar'], str)
    shade = check('shade', body['shade'], str)
    style = check('style', body['style'], str)
    need = check('need', body['need'], int)
    minute = check('minute', body['minute'], int)
    deadline = check('deadline', body['deadline'], int)
    rows = _u.rows
    old = _u.one(TABLE, request_id)
    require(need > 0 and 0 <= minute < deadline, 'invalid_order')
    require(not any((p['request_id'] == request_id for p in rows('dispatches'))), 'already_dispatched')
    require(not old or minute >= old['minute'], 'retroactive_search')
    blocked = {(b['farm'], b['cultivar']) for b in rows('embargoes') if b['city'] == city and b['barred']}
    plans = {}
    channels = [[], [], []]
    departures = rows('shuttles')
    for h in rows('harvests'):
        if h['bundles'] < need or (h['farm'], h['cultivar']) in blocked:
            continue
        trips = [t for t in departures if t['farm'] == h['farm'] and t['city'] == city and (t['space'] >= need) and (minute < t['cutoff']) and (t['arrival'] <= deadline) and (t['arrival'] < h['expiry'])]
        if not trips:
            continue
        t = min(trips, key=lambda x: (x['arrival'], x['van']))
        hits = [h['cultivar'] == cultivar, h['shade'] == shade, style in h['styles']]
        if any(hits):
            plans[h['lot']] = [h['rev'], t['van'], t['rev']]
            for channel, hit in zip(channels, hits):
                if hit:
                    channel.append((t['arrival'], h['expiry'], h['lot']))
    scores = collections.Counter()
    for channel, weight in zip(channels, [3, 2, 1]):
        for rank, (_, _, code) in enumerate(sorted(channel), 1):
            scores[code] += weight / (10 + rank)
    lots = sorted(scores, key=lambda code: (-scores[code], code))
    return _u.save(TABLE, {
        'request_id': request_id,
        'city': city,
        'cultivar': cultivar,
        'shade': shade,
        'style': style,
        'need': need,
        'minute': minute,
        'deadline': deadline,
        'lots': lots,
        'plans': plans,
    })
