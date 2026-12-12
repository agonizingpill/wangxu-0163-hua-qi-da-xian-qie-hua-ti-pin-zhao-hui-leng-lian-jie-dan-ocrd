from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_restrict_outcome(self):
        self.before(4)
        result = run(self.path, 'restrict', {'notice': 'N', 'farm': '西坡', 'city': '昆明', 'cultivar': '雪山', 'barred': True, 'reason': '产地复核'})
        for column, expected in {'barred': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'embargoes', 'N'))

    def test_embargoes_filter(self):
        self.before(5)
        items = query(self.path, 'embargoes', criteria={'notice': 'N'})
        self.assertEqual(1, items['total'])
        self.assertEqual('N', items['items'][0]['notice'])

    def test_restrict_idempotent_retry(self):
        self.before(4)
        body = {'notice': 'N', 'farm': '西坡', 'city': '昆明', 'cultivar': '雪山', 'barred': True, 'reason': '产地复核'}
        result = run(self.path, 'restrict', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'restrict', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_restrict_stale_write(self):
        self.before(5)
        self.denied('restrict', {'notice': 'N', 'farm': '西坡', 'city': '昆明', 'cultivar': '雪山', 'barred': True, 'reason': '产地复核'}, 'outdated', expected=0)

    def test_embargoes_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'embargoes', 'N')
        versions = query(self.path, 'embargoes', 'N', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_notice(self):
        self.before(4)
        body = {'notice': 'N', 'farm': '西坡', 'city': '昆明', 'cultivar': '雪山', 'barred': True, 'reason': '产地复核'}
        del body['notice']
        self.denied('restrict', body, 'missing')

    def test_notice_scope_after_5(self):
        self.before(5)
        self.denied('restrict', {'notice': 'N', 'farm': '西坡', 'city': '丽江', 'cultivar': '雪山', 'barred': False, 'reason': '恢复'}, 'notice_scope')

    def test_missing_embargo_after_4(self):
        self.before(4)
        self.denied('restrict', {'notice': 'K', 'farm': '西坡', 'city': '昆明', 'cultivar': '雪山', 'barred': False, 'reason': '解禁'}, 'missing_embargo')
