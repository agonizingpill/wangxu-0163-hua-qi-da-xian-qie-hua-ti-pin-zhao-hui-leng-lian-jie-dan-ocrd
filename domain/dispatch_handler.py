"""出库截单。业务写入与关联状态变更共享一个事务。"""

from domain.dispatches import DispatchesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'dispatches'
COMMAND = 'dispatch'
TITLE = '出库截单'
INPUTS = {
    'ticket': 'str',
    'request_id': 'str',
    'lot': 'str',
    'minute': 'int',
}
OUTPUTS = ['loaded']


def apply(_u, body):
    shape(body, INPUTS)
    ticket = check('ticket', body['ticket'], str)
    request_id = check('request_id', body['request_id'], str)
    lot = check('lot', body['lot'], str)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, ticket)
    q = one('bouquets', request_id)
    require(q and lot in q['lots'], 'outside_offer')
    require(not old and (not any((d['request_id'] == request_id for d in rows('dispatches')))), 'already_dispatched')
    lv, van, tv = q['plans'][lot]
    h = one('harvests', lot)
    t = one('shuttles', van)
    require(not any((b['barred'] and b['city'] == q['city'] and (b['farm'] == h['farm']) and (b['cultivar'] == h['cultivar']) for b in rows('embargoes'))), 'sale_hold')
    require((h['rev'], t['rev']) == (lv, tv), 'supply_changed')
    require(q['minute'] <= minute < t['cutoff'], 'truck_closed')
    loaded = q['need']
    h['bundles'] -= loaded
    t['space'] -= loaded
    save('harvests', h)
    save('shuttles', t)
    return _u.save(TABLE, {
        'ticket': ticket,
        'request_id': request_id,
        'lot': lot,
        'minute': minute,
        'loaded': loaded,
    })
