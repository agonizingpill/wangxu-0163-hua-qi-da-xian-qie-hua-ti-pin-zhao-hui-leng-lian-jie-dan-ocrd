from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_offer_outcome(self):
        self.before(0)
        result = run(self.path, 'offer', {'lot': 'L1', 'farm': '西坡', 'cultivar': '雪山', 'shade': '白', 'styles': ['婚礼'], 'bundles': 8, 'expiry': 500})
        for column, expected in {'bundles': 8}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'harvests', 'L1'))

    def test_harvests_filter(self):
        self.before(1)
        items = query(self.path, 'harvests', criteria={'lot': 'L1'})
        self.assertEqual(1, items['total'])
        self.assertEqual('L1', items['items'][0]['lot'])

    def test_offer_idempotent_retry(self):
        self.before(0)
        body = {'lot': 'L1', 'farm': '西坡', 'cultivar': '雪山', 'shade': '白', 'styles': ['婚礼'], 'bundles': 8, 'expiry': 500}
        result = run(self.path, 'offer', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'offer', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_offer_stale_write(self):
        self.before(1)
        self.denied('offer', {'lot': 'L1', 'farm': '西坡', 'cultivar': '雪山', 'shade': '白', 'styles': ['婚礼'], 'bundles': 8, 'expiry': 500}, 'outdated', expected=0)

    def test_harvests_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'harvests', 'L1')
        versions = query(self.path, 'harvests', 'L1', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_lot(self):
        self.before(0)
        body = {'lot': 'L1', 'farm': '西坡', 'cultivar': '雪山', 'shade': '白', 'styles': ['婚礼'], 'bundles': 8, 'expiry': 500}
        del body['lot']
        self.denied('offer', body, 'missing')

    def test_shelf_extension_after_1(self):
        self.before(1)
        self.denied('offer', {'lot': 'L1', 'farm': '西坡', 'cultivar': '雪山', 'shade': '白', 'styles': ['婚礼'], 'bundles': 8, 'expiry': 510}, 'shelf_extension')

    def test_lot_refill_after_9(self):
        self.before(9)
        self.denied('offer', {'lot': 'L2', 'farm': '西坡', 'cultivar': '白荔枝', 'shade': '白', 'styles': ['婚礼'], 'bundles': 7, 'expiry': 480}, 'lot_refill')
