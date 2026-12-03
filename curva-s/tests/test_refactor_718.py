import gzip, random, tempfile, unittest
from datetime import datetime, timedelta, time
from pathlib import Path
from freshness import working_hours
from motor import annual_calendar, working
from storage import Store, encode, SCHEMA_VERSION
from app import latest_positions
from static_delivery import representation
from box_release import planned_box_visits, baseline_release_references, project_box_entries, entry_queue, box_pressure, OFFICE_TZ
from box_time import current_box_permanence

def reference(start,end,calendar,lookback_days=None):
    if end<=start: return 0
    if lookback_days is not None: start=max(start,end-timedelta(days=lookback_days))
    total=0
    for i in range((end.date()-start.date()).days+1):
        day=start.date()+timedelta(days=i)
        if working(day,calendar):
            for a,b in calendar['shifts']:
                total+=max(0,(min(end,datetime.combine(day,time.fromisoformat(b)))-max(start,datetime.combine(day,time.fromisoformat(a)))).total_seconds())/3600
    return total

class Refactor(unittest.TestCase):
    def test_box_without_cached_visits(self):
        stamp = datetime(2026, 11, 30, 8, tzinfo=OFFICE_TZ)
        entries, risks = project_box_entries(None, [{'id': 'Livre'}], {}, stamp, visits={})
        self.assertEqual(entries, {})
        self.assertEqual(risks, [])

    def test_calendar_equivalence(self):
        rng=random.Random(718)
        for _ in range(300):
            a=datetime(2025,1,1)+timedelta(minutes=rng.randrange(500000)); b=a+timedelta(minutes=rng.randrange(-1000,600000))
            calendar=annual_calendar(); calendar['weekdays']=rng.sample(range(7),rng.randrange(1,8)); calendar['holidays']=[(a.date()+timedelta(days=rng.randrange(120))).isoformat() for _ in range(15)]
            limit=rng.choice([None,120,0,3]); self.assertAlmostEqual(working_hours(a,b,calendar,lookback_days=limit),reference(a,b,calendar,limit),places=8)
    def test_history_indexes_and_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'test.db')
            with store.db(True) as db:
                db.execute('PRAGMA user_version=9'); db.execute('DROP INDEX audit_entity_key_id'); db.execute('DROP INDEX location_fleet_id')
                for i in range(100):
                    db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',(str(i%5),'qa','2026-11-01',str(i)))
                for i in range(1200):
                    db.execute('INSERT INTO audit_event(operation,actor,stamp,entity,record_key,action,before_data,after_data) VALUES(?,?,?,?,?,?,?,?)',('test','qa','2026-11-01','Apontamento',str(i%600),'Alterou',None,encode({'pct':i})))
            store=Store(store.path)
            with store.db() as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
                self.assertEqual({k:v['box'] for k,v in latest_positions(db).items()},{str(i):str(i+95) for i in range(5)})
                history=store.progress_history(db,{str(i) for i in range(600)})
                self.assertEqual(len(history),600); self.assertEqual([r['pct'] for _,r in history['0']],[0,600]); self.assertEqual(store.progress_history(db,set()),{})
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_public_asset_representation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'app.js'; path.write_bytes(b'hello world\n'*1000)
            raw, enc, tag=representation(path,'gzip;q=0'); self.assertIsNone(enc)
            comp, enc, other=representation(path,'gzip, br'); self.assertEqual(enc,'gzip'); self.assertEqual(gzip.decompress(comp),raw); self.assertNotEqual(tag,other)
            path.write_bytes(b'changed'); self.assertNotEqual(representation(path)[2],tag)
    def test_shared_visits_and_queue_equivalence(self):
        calendar=annual_calendar(); plan={'calendar':calendar,'rows':[{'fleet':'1','id':'1|1','box':'A','start':'2026-11-25T07:30','end':'2026-11-25T11:30'}]}
        clock=datetime(2026,11,25,9,tzinfo=OFFICE_TZ); positions={'1':{'fleet':'1','box':'A','stamp':'2026-11-25T07:30'}}; boxes=[{'id':'A','capacity':1}]; visits=planned_box_visits(plan)
        self.assertEqual(baseline_release_references(plan,positions,clock),baseline_release_references(plan,positions,clock,visits=visits))
        self.assertEqual(project_box_entries(plan,boxes,positions,clock),project_box_entries(plan,boxes,positions,clock,visits=visits))
        self.assertEqual(current_box_permanence(plan,list(positions.values()),calendar,clock.replace(tzinfo=None)),current_box_permanence(plan,list(positions.values()),calendar,clock.replace(tzinfo=None),visits=visits))
        queue=entry_queue(plan,[],{},positions,clock,limit=None)
        self.assertEqual(box_pressure(plan,[],{},positions,boxes,clock),box_pressure(plan,[],{},positions,boxes,clock,entries=queue))
