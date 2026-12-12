"""冷链装载窗。业务写入与关联状态变更共享一个事务。"""

from domain.shuttles import ShuttlesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'shuttles'
COMMAND = 'loadplan'
TITLE = '冷链装载窗'
INPUTS = {
    'van': 'str',
    'farm': 'str',
    'city': 'str',
    'cutoff': 'int',
    'arrival': 'int',
    'space': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    van = check('van', body['van'], str)
    farm = check('farm', body['farm'], str)
    city = check('city', body['city'], str)
    cutoff = check('cutoff', body['cutoff'], int)
    arrival = check('arrival', body['arrival'], int)
    space = check('space', body['space'], int)
    rows = _u.rows
    old = _u.one(TABLE, van)
    require(0 <= cutoff < arrival and space >= 0, 'invalid_trip')
    require(any((x['farm'] == farm for x in rows('harvests'))), 'unknown_farm')
    if old:
        require((farm, city) == (old['farm'], old['city']), 'route_change')
    return _u.save(TABLE, {
        'van': van,
        'farm': farm,
        'city': city,
        'cutoff': cutoff,
        'arrival': arrival,
        'space': space,
    })
