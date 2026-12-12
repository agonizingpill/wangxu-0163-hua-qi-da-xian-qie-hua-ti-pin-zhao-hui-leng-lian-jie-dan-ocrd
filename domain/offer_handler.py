"""整扎批次。业务写入与关联状态变更共享一个事务。"""

from domain.harvests import HarvestsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'harvests'
COMMAND = 'offer'
TITLE = '整扎批次'
INPUTS = {
    'lot': 'str',
    'farm': 'str',
    'cultivar': 'str',
    'shade': 'str',
    'styles': 'list',
    'bundles': 'int',
    'expiry': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    lot = check('lot', body['lot'], str)
    farm = check('farm', body['farm'], str)
    cultivar = check('cultivar', body['cultivar'], str)
    shade = check('shade', body['shade'], str)
    styles = check('styles', body['styles'], list)
    bundles = check('bundles', body['bundles'], int)
    expiry = check('expiry', body['expiry'], int)

    old = _u.one(TABLE, lot)
    require(bundles >= 0 and expiry > 0, 'invalid_yield')
    require(styles and len(set(styles)) == len(styles), 'style_labels')
    if old:
        require((farm, cultivar, shade) == (old['farm'], old['cultivar'], old['shade']), 'lot_identity')
        require(bundles <= old['bundles'], 'lot_refill')
        require(expiry <= old['expiry'], 'shelf_extension')
    return _u.save(TABLE, {
        'lot': lot,
        'farm': farm,
        'cultivar': cultivar,
        'shade': shade,
        'styles': styles,
        'bundles': bundles,
        'expiry': expiry,
    })
