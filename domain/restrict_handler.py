"""目的地禁售。业务写入与关联状态变更共享一个事务。"""

from domain.embargoes import EmbargoesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'embargoes'
COMMAND = 'restrict'
TITLE = '目的地禁售'
INPUTS = {
    'notice': 'str',
    'farm': 'str',
    'city': 'str',
    'cultivar': 'str',
    'barred': 'bool',
    'reason': 'str',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    notice = check('notice', body['notice'], str)
    farm = check('farm', body['farm'], str)
    city = check('city', body['city'], str)
    cultivar = check('cultivar', body['cultivar'], str)
    barred = check('barred', body['barred'], bool)
    reason = check('reason', body['reason'], str)
    rows = _u.rows
    old = _u.one(TABLE, notice)
    require(any((x['farm'] == farm and x['cultivar'] == cultivar for x in rows('harvests'))), 'unknown_product')
    if old:
        require(all((old[k] == v for k, v in [('farm', farm), ('city', city), ('cultivar', cultivar)])), 'notice_scope')
    else:
        require(barred, 'missing_embargo')
    return _u.save(TABLE, {
        'notice': notice,
        'farm': farm,
        'city': city,
        'cultivar': cultivar,
        'barred': barred,
        'reason': reason,
    })
