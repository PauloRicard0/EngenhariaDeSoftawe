from datetime import timedelta
from io import BytesIO
import unittest
from urllib.error import HTTPError

from app import save_actual, today
from excel_preview import use_bundled_reader
from motor import STATES
from test_scope import ScopeFixture

use_bundled_reader()
from openpyxl import load_workbook


class ActualTimes(ScopeFixture, unittest.TestCase):
    def export(self, client):
        host, port = self.server.server_address
        return client.open(f'http://{host}:{port}/api/actual-times.xlsx', timeout=10)

    def test_latest_saved_times_are_exported_with_quality_and_summary(self):
        first = today() - timedelta(days=8)
        last = first + timedelta(days=1)
        complete = dict(status=STATES[2], pct=100, actual_start=f'{first}T15:00', actual_end=f'{last}T09:30')
        with self.store.db(True, actor='Preparação') as db:
            save_actual(db, '10|1', 0, complete, 'admin')
            save_actual(db, '20|1', 0, {**complete, 'actual_end': str(last)}, 'admin')
            save_actual(db, '30|1', 0, dict(status=STATES[1], pct=30, actual_start=f'{first}T13:00'), 'admin')
            save_actual(db, '40|1', 0, {**complete, 'actual_end': f'{today() + timedelta(days=1)}T09:00'}, 'admin')

        corrected = dict(complete, id='10|1', version=1, confirmed=True, actual_end=f'{last}T10:00',
                         history_action='correct',history_reason='Horário real conferido para exportação')
        status, review = self.request(self.admin, 'actual', corrected)
        self.assertEqual(status, 409)
        corrected['date_token'] = review['date_review']['token']
        self.assertEqual(self.request(self.admin, 'actual', corrected)[0], 200)
        self.assertEqual(self.request(self.admin, 'actual', corrected)[0], 409)

        with self.export(self.admin) as reply:
            self.assertIn('tempos-reais-', reply.headers['Content-Disposition'])
            self.assertEqual(reply.headers['Cache-Control'], 'no-store')
            workbook = load_workbook(BytesIO(reply.read()))
        self.addCleanup(workbook.close)
        rows = {row[0]: row for row in list(workbook['Apontamentos'].values)[1:]}
        self.assertEqual(set(rows), {'10', '20', '30', '40'})
        self.assertEqual(rows['10'][11:14], (19, 'Intervalo calculado', 2))
        self.assertEqual(rows['10'][18], 2)
        self.assertEqual(rows['20'][11:13], (None, 'Horário incompleto'))
        self.assertEqual(rows['30'][11:13], (None, 'Atividade em aberto'))
        self.assertEqual(rows['40'][11:13], (None, 'Data futura'))
        self.assertEqual(list(workbook['Resumo por etapa'].values)[1][5:11], (2, 1, 19, 19, 19, 19))
        self.assertEqual(workbook['Apontamentos'].auto_filter.ref, 'A1:S5')

    def test_requires_cadastros_permission(self):
        with self.assertRaises(HTTPError) as error:
            self.export(self.login('livre'))
        self.assertEqual(error.exception.code, 403)
        error.exception.close()
