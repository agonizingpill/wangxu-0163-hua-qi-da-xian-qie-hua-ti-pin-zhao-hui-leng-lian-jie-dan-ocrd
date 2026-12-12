from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_source_outcome(self):
        self.before(3)
        result = run(self.path, 'source', {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 80, 'deadline': 300})
        for column, expected in {'lots': ['L1', 'L2']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'bouquets', 'Q'))

    def test_bouquets_filter(self):
        self.before(4)
        items = query(self.path, 'bouquets', criteria={'request_id': 'Q'})
        self.assertEqual(1, items['total'])
        self.assertEqual('Q', items['items'][0]['request_id'])

    def test_source_idempotent_retry(self):
        self.before(3)
        body = {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 80, 'deadline': 300}
        result = run(self.path, 'source', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'source', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_source_stale_write(self):
        self.before(4)
        self.denied('source', {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 80, 'deadline': 300}, 'outdated', expected=0)

    def test_bouquets_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'bouquets', 'Q')
        versions = query(self.path, 'bouquets', 'Q', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_request_id(self):
        self.before(3)
        body = {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 80, 'deadline': 300}
        del body['request_id']
        self.denied('source', body, 'missing')

    def test_retroactive_search_after_8(self):
        self.before(8)
        self.denied('source', {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 77, 'deadline': 300}, 'retroactive_search')

    def test_already_dispatched_after_9(self):
        self.before(9)
        self.denied('source', {'request_id': 'Q', 'city': '昆明', 'cultivar': '雪山', 'shade': '白', 'style': '婚礼', 'need': 5, 'minute': 100, 'deadline': 300}, 'already_dispatched')
