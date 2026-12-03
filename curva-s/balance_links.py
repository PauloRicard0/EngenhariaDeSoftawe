"""Vínculo observado por lote. Correções posteriores só afetam novas coletas."""
from collections import defaultdict
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS cost_observation_link(
    batch INTEGER NOT NULL, code TEXT NOT NULL, os TEXT NOT NULL,
    fleet TEXT, stages TEXT NOT NULL, shared_routine INTEGER NOT NULL,
    origin TEXT NOT NULL, PRIMARY KEY(batch,code,os),
    FOREIGN KEY(batch,code,os) REFERENCES cost_balance_observation(batch,code,os));
CREATE TRIGGER IF NOT EXISTS cost_observation_link_no_update BEFORE UPDATE ON cost_observation_link
BEGIN SELECT RAISE(ABORT,'Vínculo observado protegido'); END;
CREATE TRIGGER IF NOT EXISTS cost_observation_link_no_delete BEFORE DELETE ON cost_observation_link
BEGIN SELECT RAISE(ABORT,'Vínculo observado protegido'); END;
"""


def classify(matches, orders, routine_keys, code, service):
    from costs import order_key
    fleet = matches[code][0] or None
    pair = (fleet, order_key(service))
    return fleet, sorted(orders.get(pair, ())), pair in routine_keys


def write(db, batch, code, service, link, origin):
    fleet, stages, shared = link
    db.execute("INSERT INTO cost_observation_link VALUES(?,?,?,?,?,?,?)",
               (batch, code, service, fleet, json.dumps(stages, ensure_ascii=False), int(shared), origin))


def import_legacy(db, store):
    """Reconstitui cada lote pela ordem dos eventos, sem usar a O.S. de hoje."""
    from costs import linked_orders, match_all, order_key
    batches=db.execute("""SELECT DISTINCT o.batch,b.stamp FROM cost_balance_observation o
        JOIN cost_batch b ON b.id=o.batch LEFT JOIN cost_observation_link l USING(batch,code,os)
        WHERE l.batch IS NULL ORDER BY o.batch""").fetchall()
    for batch in batches:
        batch_id,stamp=batch
        audit=db.execute("SELECT MIN(id) FROM audit_event WHERE entity='Importação de custos' AND record_key=?",
                         (str(batch_id),)).fetchone()[0]
        # When available, the entry in the same SQLite transaction breaks ties between simultaneous changes.
        predicate='id<?' if audit is not None else 'julianday(stamp)<julianday(?)'
        bound=audit if audit is not None else stamp
        snapshots={}
        for entity,key,after in db.execute("SELECT entity,record_key,after_data FROM audit_event WHERE "
                +predicate+" AND entity IN ('Baseline','Atividade por frota','Ordem de manutenção de rotina') ORDER BY id",(bound,)):
            data=json.loads(after) if after else None
            snapshots.setdefault(entity,{})[key]=data
        baselines=[int(k) for k,v in snapshots.get('Baseline',{}).items() if v and str(k).isdigit()]
        base=(db.execute('SELECT data FROM baseline WHERE id=?',(max(baselines),)).fetchone() if baselines else
              db.execute('SELECT data FROM baseline WHERE julianday(approved)<julianday(?) ORDER BY id DESC LIMIT 1',(stamp,)).fetchone())
        rows=json.loads(base[0]).get('rows',[]) if base else []
        tasks=[v for v in snapshots.get('Atividade por frota',{}).values() if v and v.get('id') and v.get('fleet')]
        routines=[v for v in snapshots.get('Ordem de manutenção de rotina',{}).values() if v and v.get('fleet')]
        fleets={v['fleet'] for v in [*rows,*tasks,*routines] if v.get('fleet')}
        orders=linked_orders(tasks,rows)
        routine_keys={(v['fleet'],order_key(v.get('os'))) for v in routines}
        observations=db.execute("""SELECT o.code,o.os FROM cost_balance_observation o
              LEFT JOIN cost_observation_link l USING(batch,code,os) WHERE o.batch=? AND l.batch IS NULL""",(batch_id,)).fetchall()
        matches=match_all((r['code'] for r in observations),fleets)
        for code,service in observations:
            link=classify(matches,orders,routine_keys,code,service)
            origin='reconstruido_na_migracao' if link[1] else 'legado_sem_vinculo_comprovado'
            write(db,batch_id,code,service,link,origin)


def at_cut(db, cut):
    from costs import cost_key
    clear = db.execute("SELECT COALESCE(MAX(id),0) FROM cost_batch WHERE kind='clear' AND substr(stamp,1,10)<=?", (cut,)).fetchone()[0]
    rows = db.execute("""SELECT o.*,b.stamp,l.fleet,l.stages,l.shared_routine,l.origin
              FROM cost_balance_observation o JOIN cost_batch b ON b.id=o.batch
              JOIN cost_observation_link l USING(batch,code,os)
              WHERE o.batch>? AND substr(b.stamp,1,10)<=? ORDER BY o.batch,o.code,o.os""", (clear,cut))
    history = defaultdict(list)
    last = 0
    for row in rows:
        history[cost_key(row['code'], row['os'])].append(row)
        last = row['batch']
    return history, last
