"""Relational operational agenda; legacy API/config shape is reconstructed on read.
All modifications use the caller's BEGIN IMMEDIATE transaction. Only changed fleets
are rewritten; approved baselines and recorded execution are never modified here.
"""
import json
from audit import record_event

KEY='operational_agenda'
SCHEMA='''
CREATE TABLE IF NOT EXISTS agenda_meta (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), extra TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agenda_reservation (fleet TEXT PRIMARY KEY, baseline_id INTEGER, start TEXT NOT NULL, end TEXT NOT NULL, pinned INTEGER NOT NULL CHECK(pinned IN (0,1)), extra TEXT NOT NULL, CHECK(start<=end));
CREATE TABLE IF NOT EXISTS agenda_activity (fleet TEXT NOT NULL REFERENCES agenda_reservation(fleet) ON DELETE CASCADE, seq INTEGER NOT NULL, activity_id TEXT NOT NULL, box TEXT, start TEXT NOT NULL, end TEXT NOT NULL, extra TEXT NOT NULL, PRIMARY KEY(fleet,seq), UNIQUE(fleet,activity_id), CHECK(start<=end));
CREATE TABLE IF NOT EXISTS agenda_slot (fleet TEXT NOT NULL, activity_seq INTEGER NOT NULL, seq INTEGER NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, extra TEXT NOT NULL, PRIMARY KEY(fleet,activity_seq,seq), FOREIGN KEY(fleet,activity_seq) REFERENCES agenda_activity(fleet,seq) ON DELETE CASCADE, CHECK(start<end));
CREATE TABLE IF NOT EXISTS agenda_executor (fleet TEXT NOT NULL, activity_seq INTEGER NOT NULL, seq INTEGER NOT NULL, person TEXT NOT NULL, PRIMARY KEY(fleet,activity_seq,seq), UNIQUE(fleet,activity_seq,person), FOREIGN KEY(fleet,activity_seq) REFERENCES agenda_activity(fleet,seq) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS agenda_stay (fleet TEXT NOT NULL REFERENCES agenda_reservation(fleet) ON DELETE CASCADE, seq INTEGER NOT NULL, box TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, extra TEXT NOT NULL, PRIMARY KEY(fleet,seq), CHECK(start<end));
CREATE TABLE IF NOT EXISTS agenda_week (week TEXT PRIMARY KEY, extra TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agenda_week_item (week TEXT NOT NULL REFERENCES agenda_week(week) ON DELETE CASCADE, seq INTEGER NOT NULL, fleet TEXT NOT NULL, activity_id TEXT NOT NULL, extra TEXT NOT NULL, PRIMARY KEY(week,seq));
CREATE INDEX IF NOT EXISTS agenda_reservation_time ON agenda_reservation(start,end);
CREATE INDEX IF NOT EXISTS agenda_stay_box_time ON agenda_stay(box,start,end);
CREATE INDEX IF NOT EXISTS agenda_slot_time ON agenda_slot(start,end);
CREATE INDEX IF NOT EXISTS agenda_executor_person ON agenda_executor(person,fleet,activity_seq);
CREATE INDEX IF NOT EXISTS agenda_week_item_fleet ON agenda_week_item(fleet,week);
'''
def dump(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def extra(x,*keys):return dump({k:v for k,v in x.items() if k not in keys})
def records(db,sql,args=()):
    cur=db.execute(sql,args); columns=[c[0] for c in cur.description]
    for row in cur:
        yield dict(zip(columns, row))
def exists(db):return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='agenda_meta'").fetchone())
def load(db):
    if not exists(db):return None
    meta=db.execute('SELECT enabled,extra FROM agenda_meta WHERE id=1').fetchone()
    if meta is None:return None
    state={**json.loads(meta[1]),'enabled':bool(meta[0]),'entries':{},'weeks':{}}
    for r in records(db,'SELECT * FROM agenda_reservation ORDER BY fleet'):
        e={**json.loads(r['extra']),'fleet':r['fleet'],'start':r['start'],'end':r['end'],'rows':[],'stays':[]}
        if r['baseline_id'] is not None:e['baseline_id']=r['baseline_id']
        if e.pop('_pinned_present',False):e['pinned']=bool(r['pinned'])
        state['entries'][r['fleet']]=e
    activities={}
    for r in records(db,'SELECT * FROM agenda_activity ORDER BY fleet,seq'):
        a={**json.loads(r['extra']),'id':r['activity_id'],'box':r['box'],'start':r['start'],'end':r['end'],'slots':[],'people':[]}
        state['entries'][r['fleet']]['rows'].append(a);activities[r['fleet'],r['seq']]=a
    for r in records(db,'SELECT * FROM agenda_slot ORDER BY fleet,activity_seq,seq'):
        activities[r['fleet'],r['activity_seq']]['slots'].append({**json.loads(r['extra']),'start':r['start'],'end':r['end']})
    for r in records(db,'SELECT * FROM agenda_executor ORDER BY fleet,activity_seq,seq'):
        activities[r['fleet'],r['activity_seq']]['people'].append(r['person'])
    for r in records(db,'SELECT * FROM agenda_stay ORDER BY fleet,seq'):
        state['entries'][r['fleet']]['stays'].append({**json.loads(r['extra']),'fleet':r['fleet'],'box':r['box'],'start':r['start'],'end':r['end']})
    for r in records(db,'SELECT * FROM agenda_week ORDER BY week'):
        state['weeks'][r['week']]={**json.loads(r['extra']),'items':[]}
    for r in records(db,'SELECT * FROM agenda_week_item ORDER BY week,seq'):
        state['weeks'][r['week']]['items'].append({**json.loads(r['extra']),'fleet':r['fleet'],'id':r['activity_id']})
    if not state['weeks'] and not state.pop('_weeks_present',False):state.pop('weeks')
    else:state.pop('_weeks_present',None)
    return state

def hydrate(db,config):
    # Direct legacy SQL imports can still supply the old shape; supported application
    # writes remove it and synchronize the relational representation atomically.
    if KEY not in config:
        state=load(db)
        if state is not None:config[KEY]=state
    return config

def put_entry(db,fleet,e):
    if e['fleet']!=fleet:raise ValueError('Identidade da reserva divergente.')
    metadata=json.loads(extra(e,'fleet','baseline_id','start','end','pinned','rows','stays'))
    metadata['_pinned_present']='pinned' in e
    db.execute('INSERT INTO agenda_reservation VALUES(?,?,?,?,?,?)',(fleet,e.get('baseline_id'),e['start'],e['end'],int(bool(e.get('pinned'))),dump(metadata)))
    for i,a in enumerate(e['rows']):
        db.execute('INSERT INTO agenda_activity VALUES(?,?,?,?,?,?,?)',(fleet,i,a['id'],a.get('box'),a['start'],a['end'],extra(a,'id','box','start','end','slots','people')))
        db.executemany('INSERT INTO agenda_slot VALUES(?,?,?,?,?,?)',[(fleet,i,j,s['start'],s['end'],extra(s,'start','end')) for j,s in enumerate(a['slots'])])
        db.executemany('INSERT INTO agenda_executor VALUES(?,?,?,?)',[(fleet,i,j,p) for j,p in enumerate(a['people'])])
    db.executemany('INSERT INTO agenda_stay VALUES(?,?,?,?,?,?)',[(fleet,i,s['box'],s['start'],s['end'],extra(s,'fleet','box','start','end')) for i,s in enumerate(e['stays'])])

def sync(db,state,audit=True):
    old=load(db) or {'enabled':False,'entries':{},'weeks':{}}
    meta=json.loads(extra(state,'enabled','entries','weeks'));meta['_weeks_present']='weeks' in state
    db.execute('INSERT INTO agenda_meta VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled,extra=excluded.extra WHERE enabled<>excluded.enabled OR extra<>excluded.extra',(int(bool(state['enabled'])),dump(meta)))
    if audit and old['enabled']!=state['enabled']:record_event(db,'Agenda operacional','modo','Alterou',dump(old['enabled']),dump(state['enabled']))
    for fleet in sorted(old['entries'].keys()|state['entries'].keys()):
        a=old['entries'].get(fleet);b=state['entries'].get(fleet)
        if a==b:continue
        db.execute('DELETE FROM agenda_reservation WHERE fleet=?',(fleet,))
        if b is not None:put_entry(db,fleet,b)
        if audit:record_event(db,'Reserva operacional',fleet,'Alterou' if a and b else 'Criou' if b else 'Excluiu',dump(a),dump(b))
    before=old.get('weeks',{});after=state.get('weeks',{})
    for week in sorted(before.keys()|after.keys()):
        a=before.get(week);b=after.get(week)
        if a==b:continue
        if a is not None:raise ValueError('Referência semanal congelada não pode ser alterada.')
        db.execute('INSERT INTO agenda_week VALUES(?,?)',(week,extra(b,'items')))
        db.executemany('INSERT INTO agenda_week_item VALUES(?,?,?,?,?)',[(week,i,r['fleet'],r['id'],extra(r,'fleet','id')) for i,r in enumerate(b['items'])])
        if audit:record_event(db,'Compromisso semanal',week,'Criou',None,dump(b))

def write_settings(db,args):
    config=json.loads(args[0]);state=config.pop(KEY,None)
    if state is not None:sync(db,state)
    serialized=json.dumps(config,ensure_ascii=False,allow_nan=False)
    current=db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0]
    previous=json.loads(current)
    from operational_calendar import execution_calendar_changed
    if execution_calendar_changed(previous,config):
        from execution_log import roll_calendar_records
        actor,clock=db.execute('SELECT audit_actor(),audit_stamp()').fetchone()
        roll_calendar_records(db,previous,config,clock,actor)
    if previous==config:
        db.execute('UPDATE settings SET revision=revision+1 WHERE id=1')
    else:
        db.execute('UPDATE settings SET data=?,revision=revision+1 WHERE id=1',(serialized,))

def migrate(db):
    row=db.execute('SELECT data FROM settings WHERE id=1').fetchone()
    if not row:return
    config=json.loads(row[0]);state=config.pop(KEY,None)
    if state is None:return
    sync(db,state,audit=False)
    if load(db)!=state:raise ValueError('Migração da agenda não preservou integralmente os registros.')
    # Migration changes representation only. Preserve business audit history.
    db.execute('DROP TRIGGER IF EXISTS audit_settings_update')
    db.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(config,ensure_ascii=False,allow_nan=False),))
