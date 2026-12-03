"""Indexed relational read model for the operational domains.

Legacy documents remain the authoritative compatibility and audit envelope until
all write paths are migrated. Triggers maintain projections inside the same
transaction, including imports, renames and restores. Historical baseline is
never rewritten. All identifiers below are static, never user input.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Projection:
    name: str
    source: str
    keys: tuple
    fields: tuple
    joins: str = ''
    indexes: tuple = ()
    where: str = ''


def j(path, alias='s'):
    return f"json_extract({alias}.data,'$.{path}')"


def col(name, kind='TEXT', expr=None):
    return (name,kind,expr or j(name))


def config_list(name,path,fields,indexes=(), kind='array'):
    return Projection(name,'settings',(('source_id','INTEGER','s.id'),('seq','INTEGER','e.key' if kind=='array' else '0')),
                      tuple(fields),f"JOIN json_each(s.data,'$.{path}') e",indexes)


def e(name,kind='TEXT',path=None):
    return col(name,kind,f"json_extract(e.value,'$.{path or name}')")


def child(name,source,path,fields,indexes=(), key='id'):
    return Projection(name,source,(('source_id','TEXT',f's.{key}'),('seq','INTEGER','e.key')),
                      tuple(fields),f"JOIN json_each(s.data,'$.{path}') e",indexes)


MODELS=(
    config_list('rel_equipment','equipment',(e('fleet'),e('equipment'),e('group_name',path='group'),e('class_name',path='class'),e('archived','INTEGER')),(('fleet',),('group_name','class_name'))),
    config_list('rel_team','resources.teams',(e('team_id',path='id'),e('name'),e('capacity','INTEGER')),(('team_id',),)),
    config_list('rel_person','resources.people',(e('person_id',path='id'),e('name'),e('team'),e('scale'),e('cycle_start')),(('person_id',),('team',))),
    config_list('rel_box','resources.boxes',(e('box_id',path='id'),e('name'),e('kind'),e('capacity','INTEGER')),(('box_id',),('kind',))),
    config_list('rel_absence','resources.absences',(e('person'),e('start'),e('end'),e('kind')),(('person','start','end'),)),
    config_list('rel_shift','calendar.shifts',(col('start',expr="json_extract(e.value,'$[0]')"),col('end',expr="json_extract(e.value,'$[1]')"))),
    config_list('rel_holiday','calendar.holidays',(col('day',expr='e.value'),),(('day',),)),
    config_list('rel_weekday','calendar.weekdays',(col('weekday','INTEGER','e.value'),)),
    Projection('rel_class_rule','settings',(('source_id','INTEGER','s.id'),('class_name','TEXT','e.key')),(e('group_name',path='group'),e('priority','INTEGER')),"JOIN json_each(s.data,'$.class_rules') e",(('class_name',),)),
    Projection('rel_activity','activity',(('source_id','TEXT','s.id'),),
               (col('fleet',expr='s.fleet'),col('stage',expr='s.stage'),col('group_name',expr=j('group')),col('class_name',expr=j('class')),
                col('sector'),col('equipment'),col('os'),col('required_box'),col('duration','REAL'),col('backlog','REAL'),col('crew','INTEGER'),col('priority','INTEGER'),col('archived','INTEGER',f"COALESCE({j('archived')},0)")),indexes=(('fleet','archived'),('archived','source_id'),('sector','archived'),('os',))),
    child('rel_activity_dependency','activity','deps',(col('predecessor',expr='e.value'),col('rule_type',expr="COALESCE(json_extract(s.data,'$.dependency_rules.' || json_quote(e.value) || '.type'),'TI')"),col('lag_minutes','INTEGER',"COALESCE(json_extract(s.data,'$.dependency_rules.' || json_quote(e.value) || '.lag'),0)")),(('predecessor',),)),
    Projection('rel_actual','actual',(('source_id','TEXT','s.id'),),(col('version','INTEGER','s.version'),col('status'),col('pct','REAL'),col('actual_start'),col('actual_end'),col('box_exit_deferred','INTEGER'),col('stamp'),col('author')),indexes=(('status','actual_start'),('box_exit_deferred',))),
    child('rel_actual_executor','actual','people',(col('person',expr='e.value'),),(('person',),)),
    child('rel_actual_session','actual','executor_sessions',(e('person'),e('start'),e('end')),(('person','start','end'),)),
    child('rel_actual_impediment','actual','impediment_events',(e('start'),e('end'),e('reason'),e('scope'),e('hours','REAL')),(('start','end'),)),
    Projection('rel_structure','maintenance_structure',(('class_name','TEXT','s.class_name'),('stage','TEXT','s.stage')),(col('system'),col('activity'),col('sector'),col('position','INTEGER'),col('crew','INTEGER'),col('days','REAL'),col('backlog','REAL'),col('box'),col('box_mode')),indexes=(('class_name','position'),('sector',))),
    Projection('rel_structure_dependency','maintenance_structure',(('class_name','TEXT','s.class_name'),('stage','TEXT','s.stage'),('seq','INTEGER','e.key')),(col('predecessor',expr='e.value'),),"JOIN json_each(s.data,'$.deps') e"),
    Projection('rel_routine_order','routine_order',(('source_id','TEXT','s.id'),),(col('fleet',expr='s.fleet'),col('version','INTEGER','s.version'),col('type'),col('os'),col('status')),indexes=(('fleet','type'),)),
    child('rel_routine_stage','routine_order','stages',(e('stage_id'),e('name'),e('sector'),e('box'),e('status'),e('pct','REAL'),e('start'),e('end'),e('actual_start'),e('actual_end')), (('box','status'),('start','end'))),
    Projection('rel_finance','finance',(('source_id','INTEGER','s.id'),),(col('activity',expr='s.activity'),col('category'),col('os'),col('amount','REAL'),col('stamp')),indexes=(('activity','category'),('os',))),
    Projection('rel_readiness','fleet_readiness',(('source_id','TEXT','s.fleet'),),(col('version','INTEGER','s.version'),col('stamp'),col('author'),col('release_author',expr=j('release.author')),col('release_stamp',expr=j('release.stamp'))),indexes=(('release_stamp',),)),
)

# Nested multivalued resource attributes are independent rows, not delimited text.
def nested_resource(name, collection, path, fields, indexes=()):
    return Projection(name,'settings',(('source_id','INTEGER','s.id'),('resource_seq','INTEGER','e.key'),('seq','INTEGER','n.key')),
                      (col('resource_id',expr="json_extract(e.value,'$.id')"),*fields),
                      f"JOIN json_each(s.data,'$.resources.{collection}') e JOIN json_each(e.value,'$.{path}') n",indexes)

MODELS += (
    nested_resource('rel_team_skill','teams','skills',(col('skill',expr='n.value'),),(('skill','resource_id'),)),
    nested_resource('rel_box_class','boxes','classes',(col('class_name',expr='n.value'),),(('class_name','resource_id'),)),
    nested_resource('rel_box_position','boxes','positions',(col('position',expr='n.value'),),(('position',),)),
    nested_resource('rel_box_period','boxes','periods',tuple(col(f,t,f"json_extract(n.value,'$.{f}')") for f,t in [('start','TEXT'),('end','TEXT'),('capacity','INTEGER')]),(('resource_id','start','end'),)),
    nested_resource('rel_team_period','teams','periods',tuple(col(f,t,f"json_extract(n.value,'$.{f}')") for f,t in [('start','TEXT'),('end','TEXT'),('capacity','INTEGER'),('origin','TEXT'),('group_name','TEXT')]),(('resource_id','start','end'),)),
    Projection('rel_routine_executor','routine_order',(('source_id','TEXT','s.id'),('stage_seq','INTEGER','e.key'),('seq','INTEGER','n.key')),
               (col('person',expr='n.value'),),"JOIN json_each(s.data,'$.stages') e JOIN json_each(e.value,'$.people') n",(('person',),)),
    Projection('rel_routine_impediment','routine_order',(('source_id','TEXT','s.id'),('stage_seq','INTEGER','e.key'),('seq','INTEGER','n.key')),
               tuple(col(f,'TEXT',f"json_extract(n.value,'$.{f}')") for f in ('start','end','reason','scope')),
               "JOIN json_each(s.data,'$.stages') e JOIN json_each(e.value,'$.impediment_history') n",(('start','end'),)),
)

# Source key columns, including composite structure key. Source IDs are deliberately
# not linked across mutable catalogues: old archived activity may reference a deleted
# team/box. The authoritative source row is always preserved; no cascade can delete it.
SOURCE_KEYS={'maintenance_structure':(('class_name','class_name'),('stage','stage')),
             'fleet_readiness':(('source_id','fleet'),)}


def _source_keys(p):
    return SOURCE_KEYS.get(p.source,(('source_id','id'),))


def _query(p, source=''):
    fields=', '.join(expr for _,_,expr in (*p.keys,*p.fields))
    return f'SELECT {fields} FROM {source or p.source} s {p.joins}' + (f' WHERE {p.where}' if p.where else '')


def _insert(p,alias=None):
    names=', '.join(n for n,_,_ in (*p.keys,*p.fields))
    query=_query(p)
    if alias:
        query+=(' AND ' if p.where else ' WHERE ')+' AND '.join(f's.{source}={alias}.{source}' for _,source in _source_keys(p))
    return f'INSERT INTO {p.name} ({names}) {query}'


def install(db):
    """Idempotent DDL/backfill. Caller owns the transaction, no implicit commits."""
    for p in MODELS:
        cols=', '.join(f'{name} {kind}' for name,kind,_ in (*p.keys,*p.fields))
        primary=', '.join(n for n,_,_ in p.keys)
        source_keys=_source_keys(p)
        local=', '.join(t for t,_ in source_keys); remote=', '.join(v for _,v in source_keys)
        db.execute(f'CREATE TABLE IF NOT EXISTS {p.name} ({cols}, PRIMARY KEY ({primary}), '
                   f'FOREIGN KEY ({local}) REFERENCES {p.source}({remote}) DEFERRABLE INITIALLY DEFERRED) WITHOUT ROWID')
        for idx,keys in enumerate(p.indexes):
            db.execute(f'CREATE INDEX IF NOT EXISTS {p.name}_idx{idx} ON {p.name} ({", ".join(keys)})')
        db.execute(f'DELETE FROM {p.name}')
        db.execute(_insert(p))
        delete=f'DELETE FROM {p.name} WHERE '+' AND '.join(f'{target}=OLD.{source}' for target,source in _source_keys(p))
        for event,body in (('INSERT',_insert(p,'NEW')),('UPDATE',delete+'; '+_insert(p,'NEW')),('DELETE',delete)):
            name=f'{p.name}_{event.lower()}'
            db.execute(f'DROP TRIGGER IF EXISTS {name}')
            # Changing only a revision does not rebuild the settings catalogue.
            condition=' WHEN OLD.data IS NOT NEW.data OR OLD.id IS NOT NEW.id' if p.source=='settings' and event=='UPDATE' else ''
            db.execute(f'CREATE TRIGGER {name} AFTER {event} ON {p.source}{condition} BEGIN {body}; END')
    # Immutable plan normalized only as a view; approved bytes and audit untouched.
    db.execute('''CREATE VIEW IF NOT EXISTS rel_baseline_activity AS
        SELECT b.id AS baseline_id, r.key AS seq, json_extract(r.value,'$.id') activity_id,
        json_extract(r.value,'$.fleet') fleet, json_extract(r.value,'$.box') box,
        json_extract(r.value,'$.start') start, json_extract(r.value,'$.end') end,
        json_extract(r.value,'$.duration') duration FROM baseline b JOIN json_each(b.data,'$.rows') r''')
    verify(db)


def verify(db):
    """Exact set equality of typed projections vs their source (both directions)."""
    for p in MODELS:
        # Cast source values to declared affinity to mirror the stored projection.
        expected=', '.join(f'CAST({expr} AS {kind})' for _,kind,expr in (*p.keys,*p.fields))
        query=f'SELECT {expected} FROM {p.source} s {p.joins}'+(f' WHERE {p.where}' if p.where else '')
        for left,right in ((f'SELECT * FROM {p.name}',query),(query,f'SELECT * FROM {p.name}')):
            if db.execute(f'SELECT 1 FROM ({left} EXCEPT {right}) LIMIT 1').fetchone():
                raise ValueError('Projeção relacional divergente: '+p.name)
    return len(MODELS)


def tasks(db,include_archived=False,fleet=None):
    import json
    where=[]; args=[]
    if not include_archived: where.append('r.archived=0')
    if fleet is not None: where.append('r.fleet=?');args.append(fleet)
    sql='SELECT a.data FROM rel_activity r JOIN activity a ON a.id=r.source_id'
    if where:sql+=' WHERE '+' AND '.join(where)
    return [json.loads(row[0]) for row in db.execute(sql+' ORDER BY a.id',args)]
