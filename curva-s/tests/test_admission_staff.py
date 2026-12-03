import unittest
from datetime import datetime
from admission_staff import Staffing, active_reservations, validate_reservations
from box_release import OFFICE_TZ
from motor import annual_calendar, STATES
from storage import Store, encode
from tempfile import TemporaryDirectory
from pathlib import Path

STAMP=datetime(2026,11,25,9,0,tzinfo=OFFICE_TZ)
CLOCK='2026-11-25T09:00'

def task(key,cls='C',crew=1):
    return dict(id=key,fleet=key.split('|')[0],stage='1',sector='Mecânica',group='G',crew=crew,**{'class':cls})
def row(t,people=('P1',),start='2026-11-24T08:00'):
    return dict(t,people=list(people),team='EQ',start=start,deps=[])
def config(people=None):
    return dict(calendar=annual_calendar(),resources=dict(people=people if people is not None else [dict(id='P1',team='EQ')],teams=[dict(id='EQ',skills=['Mecânica'],origin='Mecânica',capacity=3)],absences=[],boxes=[]))
def active(**kw):
    return dict(status=STATES[1],actual_start='2026-11-25T07:30',people=['P1'])|kw

def queue():
    return {b:dict(free=1,operational=[dict(fleet=f,planned_id=f+'|1',released_at='',planned_start=start)]) for b,f,start in [('B1','A','2026-11-23T08:00'),('B2','B','2026-11-24T08:00')]}

class Staff(unittest.TestCase):
    def setup_staff(self,reports=None,cfg=None,holds=None,stamp=STAMP,tasks=None):
        tasks=tasks or [task('A|1'),task('B|1')]
        return Staffing(tasks,dict(rows=[row(t) for t in tasks]),reports or {},cfg or config(),stamp,holds or {})
    def test_global_fifo_no_double_suggestion(self):
        q=self.setup_staff().decorate(queue());self.assertTrue(q['B1']['operational'][0]['can_enter']);self.assertFalse(q['B2']['operational'][0]['can_enter'])
    def test_substitute(self):
        s=self.setup_staff({'X|1':active()},config([dict(id='P1',team='EQ'),dict(id='P2',team='EQ')]))
        self.assertEqual(s.candidates('A|1')[0],['P2'])
    def test_total_and_partial(self):
        for record,expected in [(active(block='Material'),True),(active(block='Material',block_scope='partial'),False),(active(block='Material',block_scope='partial',people=[]),True)]:
            self.assertEqual(bool(self.setup_staff({'X|1':record}).candidates('A|1')[0]),expected)
    def test_reservation_blocks_other(self):
        holds={'A|1':{'people':['P1']}}
        self.assertFalse(self.setup_staff(holds=holds).candidates('B|1')[0]);self.assertTrue(self.setup_staff(holds=holds).candidates('A|1')[0])
        with self.assertRaises(ValueError):validate_reservations('B|1',active(),[],CLOCK,holds)
        validate_reservations('A|1',active(),[],CLOCK,holds)
    def test_dupla(self):
        self.assertFalse(self.setup_staff(tasks=[task('A|1',crew=2)]).candidates('A|1')[0])
    def test_absence_off_shift(self):
        c=config();c['resources']['absences']=[dict(person='P1',start='2026-11-25',end='2026-11-25')]
        self.assertFalse(self.setup_staff(cfg=c).candidates('A|1')[0]);self.assertFalse(self.setup_staff(stamp=STAMP.replace(hour=19)).candidates('A|1')[0])
    def test_primary_due_no_support(self):
        c=config([dict(id='P1',team='EQ',classes=['C'],secondary_classes=['D'])]);s=self.setup_staff(cfg=c,tasks=[task('A|1'),task('B|1','D')]);self.assertFalse(s.candidates('B|1')[0])
    def test_database_hold_release(self):
        with TemporaryDirectory() as d:
            store=Store(Path(d)/'test.db')
            with store.db(True) as db:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1',encode(task('A|1'))))
                db.execute('INSERT INTO location VALUES(1,?,?,?,?)',('A','Teste','2026-11-25T08:45','B1'))
                db.execute('INSERT INTO entry_reservation VALUES(1,?,?)',('A|1',encode(['P1'])))
                p={'A':{'id':1,'box':'B1'}}
                self.assertEqual(active_reservations(db,p,{},CLOCK)['A|1']['people'],['P1'])
                self.assertFalse(active_reservations(db,p,{},'2026-11-25T09:15'));self.assertFalse(active_reservations(db,p,{'A|1':active()},CLOCK));self.assertFalse(active_reservations(db,{}, {},CLOCK))

class IntegrationStaff(unittest.TestCase):
    def test_approved_entry_and_second_entry_waits_for_reservation(self):
        from app import admission_check, register_entry_staff, latest_positions, task_data
        from unittest.mock import patch
        from storage import now
        class Fixed(datetime):
            @classmethod
            def now(cls,tz=None):
                return STAMP.astimezone(tz) if tz else STAMP.replace(tzinfo=None)
        with TemporaryDirectory() as d:
            store=Store(Path(d)/'test.db')
            with store.db(True) as db:
                cfg,_=store.config(db);cfg.update(config());cfg['resources']['boxes']=[dict(id=b,kind='Principal',classes=[],capacity=1) for b in ('B1','B2')]
                rows=[]
                for f,b in [('A','B1'),('B','B2')]:
                    t=task_data(dict(fleet=f,stage='1',equipment=f,group='G',sector='Mecânica',resource='Principal',backlog=4,duration=4,crew=1,earliest='2026-11-23',**{'class':'C'}))
                    db.execute('INSERT INTO activity VALUES(?,?,?,?)',(t['id'],f,'1',encode(t)))
                    rows.append(dict(t,box=b,start='2026-11-23T08:00',end='2026-11-23T12:00',people=['P1'],team='EQ'))
                plan=dict(rows=rows,calendar=cfg['calendar'],resources=cfg['resources'],stays=[])
                db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)',(now(),'Teste',encode(plan)))
                db.execute('UPDATE settings SET data=?',(encode(cfg),))
                with patch('app.datetime',Fixed):
                    result=admission_check(db,store,cfg,'A','B1',{}, {},['edit'])
                    self.assertEqual(result,('A|1',['P1'],''))
                    location_id=db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?) RETURNING id',('A','Teste',STAMP.isoformat(),'B1')).fetchone()[0]
                    register_entry_staff(db,location_id,'A',*result)
                    with self.assertRaisesRegex(ValueError,'Aguardando executantes'):
                        admission_check(db,store,cfg,'B','B2',latest_positions(db),{},['edit'])
                    with self.assertRaises(PermissionError):
                        admission_check(db,store,cfg,'B','B2',latest_positions(db),{'entry_exception_reason':'Teste'},['edit'])
                    self.assertEqual(admission_check(db,store,cfg,'B','B2',latest_positions(db),{'entry_exception_reason':'Teste'},['approve']),(None,[],'Teste'))
