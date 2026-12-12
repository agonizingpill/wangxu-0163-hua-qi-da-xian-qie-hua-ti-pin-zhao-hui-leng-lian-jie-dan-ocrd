from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_dispatch_outcome(self):
        self.before(8)
        result = run(self.path, 'dispatch', {'ticket': 'D', 'request_id': 'Q', 'lot': 'L2', 'minute': 95})
        for column, expected in {'loaded': 5}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'dispatches', 'D'))

    def test_dispatches_filter(self):
        self.before(9)
        items = query(self.path, 'dispatches', criteria={'ticket': 'D'})
        self.assertEqual(1, items['total'])
        self.assertEqual('D', items['items'][0]['ticket'])

    def test_dispatch_idempotent_retry(self):
        self.before(8)
        body = {'ticket': 'D', 'request_id': 'Q', 'lot': 'L2', 'minute': 95}
        result = run(self.path, 'dispatch', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'dispatch', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_dispatch_stale_write(self):
        self.before(9)
        self.denied('dispatch', {'ticket': 'D', 'request_id': 'Q', 'lot': 'L2', 'minute': 95}, 'outdated', expected=0)

    def test_dispatches_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'dispatches', 'D')
        versions = query(self.path, 'dispatches', 'D', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_ticket(self):
        self.before(8)
        body = {'ticket': 'D', 'request_id': 'Q', 'lot': 'L2', 'minute': 95}
        del body['ticket']
        self.denied('dispatch', body, 'missing')

    def test_outside_offer_after_8(self):
        self.before(8)
        self.denied('dispatch', {'ticket': 'X', 'request_id': 'Q', 'lot': 'L1', 'minute': 100}, 'outside_offer')

    def test_sale_hold_after_5(self):
        self.before(5)
        self.denied('dispatch', {'ticket': 'D', 'request_id': 'Q', 'lot': 'L1', 'minute': 90}, 'sale_hold')

    def test_truck_closed_after_6(self):
        self.before(6)
        self.denied('dispatch', {'ticket': 'D', 'request_id': 'Q', 'lot': 'L2', 'minute': 120}, 'truck_closed')

    def test_already_dispatched_after_9(self):
        self.before(9)
        self.denied('dispatch', {'ticket': 'D2', 'request_id': 'Q', 'lot': 'L2', 'minute': 96}, 'already_dispatched')
