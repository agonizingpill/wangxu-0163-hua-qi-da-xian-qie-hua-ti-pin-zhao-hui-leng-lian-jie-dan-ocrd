from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_loadplan_outcome(self):
        self.before(2)
        result = run(self.path, 'loadplan', {'van': 'V', 'farm': '西坡', 'city': '昆明', 'cutoff': 120, 'arrival': 260, 'space': 10})
        for column, expected in {'arrival': 260}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'shuttles', 'V'))

    def test_shuttles_filter(self):
        self.before(3)
        items = query(self.path, 'shuttles', criteria={'van': 'V'})
        self.assertEqual(1, items['total'])
        self.assertEqual('V', items['items'][0]['van'])

    def test_loadplan_idempotent_retry(self):
        self.before(2)
        body = {'van': 'V', 'farm': '西坡', 'city': '昆明', 'cutoff': 120, 'arrival': 260, 'space': 10}
        result = run(self.path, 'loadplan', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'loadplan', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_loadplan_stale_write(self):
        self.before(3)
        self.denied('loadplan', {'van': 'V', 'farm': '西坡', 'city': '昆明', 'cutoff': 120, 'arrival': 260, 'space': 10}, 'outdated', expected=0)

    def test_shuttles_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'shuttles', 'V')
        versions = query(self.path, 'shuttles', 'V', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_van(self):
        self.before(2)
        body = {'van': 'V', 'farm': '西坡', 'city': '昆明', 'cutoff': 120, 'arrival': 260, 'space': 10}
        del body['van']
        self.denied('loadplan', body, 'missing')

    def test_route_change_after_3(self):
        self.before(3)
        self.denied('loadplan', {'van': 'V', 'farm': '西坡', 'city': '丽江', 'cutoff': 120, 'arrival': 260, 'space': 10}, 'route_change')
