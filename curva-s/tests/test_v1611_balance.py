import unittest, tempfile, io, json
from pathlib import Path
import costs, storage, data_sources, recovery_check
from excel_preview import review_excel, use_bundled_reader


def workbook(rows):
    use_bundled_reader()
    from openpyxl import Workbook
    w=Workbook();w.active.append(['Código(EQP/AGD/C.CUSTO)','O.S.','Total Geral (R$)'])
    for row in rows:w.active.append(row)
    out=io.BytesIO();w.save(out);return out.getvalue()

class Balances(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.sqlite';self.store=storage.Store(self.path)
        self.rows=[dict(fleet='A',id='A|1',os='10'),dict(fleet='A',id='A|2',os='10'),dict(fleet='B',id='B|1',os='20')]
    def load(self, rows, day):
        data=review_excel(workbook(rows),costs.read_workbook)
        self.assertEqual(data['mode'],'balance')
        with self.store.db(True) as db:
            result=costs.review(db,data,{'A','B'},self.rows,self.rows)
            costs.import_lines(db,data,'test',day+'T08:00:00','test',result)
        return result
    def build(self,day='2026-12-05',allowed=None):
        with self.store.db() as db:
            return costs.build(db,fleets={'A','B'},tasks=self.rows,plan_rows=self.rows,today=day,allowed=allowed,everyone=allowed is None)
    def test_opening_increase_reimport_reduction_and_missing(self):
        r=self.load([('A','10',100.01),('B','20',20)],'2026-12-01');self.assertEqual(r['balance_opening'],2)
        r=self.load([('A','10',150.02)],'2026-12-02');self.assertEqual(r['balance_missing'],1);self.assertEqual(r['balance_variation'],50.01)
        self.load([('A','10',150.02)],'2026-12-03')
        self.load([('A','10',-5.01)],'2026-12-04')
        p=self.build();self.assertEqual(p['real_days']['A'],{'2026-12-01':[100.01,0],'2026-12-02':[50.01,0],'2026-12-03':[0,0],'2026-12-04':[-155.03,0]})
        self.assertAlmostEqual(sum(l[6] for l in p['lines']),14.99)
        self.assertEqual(p['stage_unassigned']['A'],-5.01)
        self.assertEqual(len(p['balance_history']),2);self.assertTrue(next(h for h in p['balance_history'] if h['fleet']=='B')['missing'])
        self.assertEqual(self.build('2026-12-02')['lines'][-1][6],150.02)
        self.assertEqual(len(self.build(allowed=lambda f:f=='B')['balance_history']),1)
    def test_duplicates_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicado'):self.load([('A','10',100),('A','010',20)],'2026-12-01')
    def test_unmatched_excluded_and_zero(self):
        self.load([('A','10',0),('A','99',45),('X','20',50)],'2026-12-01')
        p=self.build();self.assertEqual(sum(l[6] for l in p['lines']),0);self.assertEqual(sum(x['total'] for x in p['unmatched']),95)
    def test_clear_keeps_history_but_resets_series(self):
        self.load([('A','10',100)],'2026-12-01')
        with self.store.db(True) as db:costs.clear_lines(db,'test','2026-12-02')
        self.assertEqual(self.build()['real_days'],{})
        self.load([('A','10',200)],'2026-12-03');self.assertEqual(self.build()['real_days']['A'],{'2026-12-03':[200,0]})
        with self.store.db() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM cost_balance_observation').fetchone()[0],2)
    def test_automatic_folder_without_id(self):
        # A integração lê o cadastro e o plano reais na transação de coleta.
        import planning
        with self.store.db(True) as db:
            for row in self.rows:
                stage=row['id'].split('|')[-1]
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(row['id'],row['fleet'],stage,json.dumps(row)))
            planning.add_plan_version(db,{'rows': self.rows},'Teste','2026-11-01')
        path=Path(self.tmp.name)/'costs.xlsx';path.write_bytes(workbook([('A','10',30)]))
        with self.store.db(True) as db:data_sources.save(db,'costs',dict(enabled=True,mode='folder',path=str(path),interval=60))
        from datetime import datetime
        r=data_sources.run(self.store,'costs',force=True,now=datetime(2026,12,1,8));self.assertEqual(r['result'],'importado',r)
        path.write_bytes(workbook([('A','10',35)]))
        r=data_sources.run(self.store,'costs',force=True,now=datetime(2026,12,2,8));self.assertEqual(r['result'],'importado',r)
        self.assertEqual(self.build()['real_days']['A'],{'2026-12-01':[30,0],'2026-12-02':[5,0]})
        r=data_sources.run(self.store,'costs',now=datetime(2026,12,3,8));self.assertEqual(r['result'],'sem alteração',r)
        path.write_bytes(b'bad');r=data_sources.run(self.store,'costs',force=True);self.assertEqual(r['result'],'falha');self.assertEqual(self.build()['lines'][0][6],35)
    def test_migration_and_backup(self):
        with self.store.db(True) as db:
            db.execute('DROP TABLE cost_balance_observation');db.execute('PRAGMA user_version=17')
            db.execute('INSERT INTO cost_plan VALUES(?,?,?,?)',('A',42,'test','2026-11-01'))
        self.store=storage.Store(self.path)
        self.load([('A','10',100)],'2026-12-01')
        with self.store.db() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],storage.SCHEMA_VERSION)
            self.assertEqual(db.execute('SELECT amount FROM cost_plan').fetchone()[0],42)
        path=Path(self.tmp.name)/'backup.sqlite3';self.store.backup(path)
        self.assertEqual(recovery_check.check(path)['target_schema'],storage.SCHEMA_VERSION)
    def test_reject_mixing_sources(self):
        self.load([('A','10',100)],'2026-12-01')
        with self.store.db(True) as db:
            d=dict(lines=[dict(code='A',os='10',external_id='1')],mode='incremental')
            with self.assertRaisesRegex(ValueError,'Não misture'):costs.replacement_rows(db,d)

if __name__=='__main__':unittest.main()
