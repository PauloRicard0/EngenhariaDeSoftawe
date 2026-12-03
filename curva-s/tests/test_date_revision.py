"""A real correction reschedules the technical successor while retaining the baseline."""
from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

import app
import operational_agenda as agenda
from box_release import OFFICE_TZ
from motor import STATES
from storage import encode
import test_agenda_optimizer


class DateRevision(TestCase):
    def test_preview_rolls_back_and_confirmation_moves_successor(self):
        fixture = test_agenda_optimizer.Optimizer()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        store = fixture.store
        original = fixture.call('agenda_optimize', fleet='A', date='2026-11-30')
        fixture.call('agenda_save_optimized', fleet='A', date='2026-11-30', preview_token=original['preview_token'])
        with store.db(True) as db:
            baseline, _ = store.baselines(db)
            for row in baseline['plan']['rows']:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                           (row['id'], row['fleet'], row['stage'], encode({**row,'os':'1001'})))
            before = dict(status=STATES[2], pct=100, actual_start='2026-11-30T07:30',
                          actual_end='2026-11-30T11:30', people=['P'], notes='', os='1001')
            app.save_actual(db, 'A|0', 0, before, 'admin')

        api = object.__new__(app.API)
        api.send_data = lambda value, code=200: (code, value)
        at = datetime(2026, 11, 30, 16, 40, tzinfo=OFFICE_TZ)

        def request(**kwargs):
            payload = dict(before, id='A|0', version=1, actual_end='2026-11-30T15:30',
                           history_action='correct',history_reason='Retificação conferida do horário real', **kwargs)
            with store.db(True, actor='admin') as db:
                config, revision = store.config(db)
                return api._write_actual((store, '/api/actual','admin','',payload,None,db,config,
                                          revision,None,['edit'],None,lambda fleet:None))[1]

        with patch.object(app, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = at
            status, response = request()
            self.assertEqual(status, 409)
            review = response['date_review']
            successor = next(r for r in review['reservations'] if r['id']=='A|1')
            self.assertEqual(successor['before'][1][:10], '2026-11-30')
            self.assertEqual(successor['after'][1][:10], '2026-12-02')  # feriado dia 1
            with store.db() as db:
                self.assertEqual(store.actual(db)['A|0']['actual_end'], before['actual_end'])
                self.assertEqual(agenda.get(store.config(db)[0])['entries']['A']['end'], original['entry']['end'])
            self.assertTrue(request(confirmed=True, date_token=review['token'])['ok'])

        with store.db() as db:
            self.assertEqual(store.baselines(db)[0], baseline)
            self.assertEqual(store.actual(db)['A|0']['actual_end'], '2026-11-30T15:30')
            self.assertEqual(agenda.get(store.config(db)[0])['entries']['A']['rows'][0]['start'][:10], '2026-12-02')
            self.assertEqual(db.execute('SELECT count(*) FROM pcm_date_change').fetchone()[0], 1)
