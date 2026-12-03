"""Fatos físicos por origem. Nenhuma reserva ou início previsto cria um movimento."""
from collections import defaultdict
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS physical_fact(
 id INTEGER PRIMARY KEY, fleet TEXT NOT NULL, source TEXT NOT NULL,
 source_key TEXT NOT NULL, kind TEXT NOT NULL, stamp TEXT, actor TEXT,
 location_id INTEGER UNIQUE REFERENCES location(id), evidence TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS physical_stream ON physical_fact(source,source_key,id);
CREATE INDEX IF NOT EXISTS physical_by_fleet ON physical_fact(fleet,id);
CREATE TRIGGER IF NOT EXISTS physical_location_insert AFTER INSERT ON location
BEGIN INSERT INTO physical_fact(fleet,source,source_key,kind,stamp,actor,location_id,evidence)
 VALUES(NEW.fleet,'reform',NEW.fleet,'movement',NEW.stamp,NEW.author,NEW.id,json_object('box',NEW.box)); END;
CREATE TRIGGER IF NOT EXISTS physical_fact_no_update BEFORE UPDATE ON physical_fact
BEGIN SELECT RAISE(ABORT,'Movimento físico protegido'); END;
CREATE TRIGGER IF NOT EXISTS physical_fact_no_delete BEFORE DELETE ON physical_fact
BEGIN SELECT RAISE(ABORT,'Movimento físico protegido'); END;
"""


def stage_present(stage):
    """An explicit arrival can precede execution; reservations never imply arrival."""
    return bool(stage.get('exit_pending') or not stage.get('removed_from_box') and (
        stage.get('status') == 'Em andamento' or
        stage.get('status') == 'Programada' and stage.get('entry_confirmed_at')))


def claims_from_order(order):
    claims = []
    for i, stage in enumerate((order or {}).get('stages', [])):
        if stage_present(stage):
            claims.append(dict(stage=stage.get('stage_id', str(i)), box=stage.get('box'),
                               stamp=stage.get('physical_start'), uncertain=not bool(stage.get('physical_start'))))
    return claims


def append_order(db, order, kind, stamp, actor, claims):
    db.execute("""INSERT INTO physical_fact(fleet,source,source_key,kind,stamp,actor,evidence)
                  VALUES(?,'routine',?,?,?,?,?)""",
               (order['fleet'],order['id'],kind,stamp,actor,json.dumps(claims,ensure_ascii=False)))


def migrate(db):
    # Preserve original registration IDs. Effective corrections are resolved on read.
    db.execute("""INSERT INTO physical_fact(fleet,source,source_key,kind,stamp,actor,location_id,evidence)
        SELECT fleet,'reform',fleet,'movement',stamp,author,id,json_object('box',box) FROM location
        WHERE id NOT IN (SELECT location_id FROM physical_fact WHERE location_id IS NOT NULL) ORDER BY id""")
    for row in db.execute("""SELECT * FROM routine_order o WHERE NOT EXISTS
             (SELECT 1 FROM physical_fact f WHERE f.source='routine' AND f.source_key=o.id)"""):
        order = {**json.loads(row['data']), 'fleet':row['fleet'], 'id':row['id']}
        evidence = []
        for i, stage in enumerate(order.get('stages', [])):
            visits = list(stage.get('physical_visits_history', ()))
            if any(stage.get(k) for k in ('physical_start','physical_end','actual_start')):
                visits.append(dict(start=stage.get('physical_start'),end=stage.get('physical_end'),box=stage.get('box')))
            for v in visits:
                evidence.append(dict(stage=stage.get('stage_id', str(i)), **v))
        claims = claims_from_order(order)
        if evidence or claims:
            append_order(db,order,'legacy_visits',None,None,evidence)
            # State reported by the old file, with no fabricated entry/exit timestamp.
            append_order(db,order,'legacy_position',None,None,claims)


def routine_claims(db):
    found = defaultdict(list)
    for row in db.execute("""SELECT f.* FROM physical_fact f JOIN
          (SELECT MAX(id) AS id FROM physical_fact WHERE source='routine' AND kind!='legacy_visits'
           GROUP BY source_key) current ON current.id=f.id ORDER BY f.id"""):
        for claim in json.loads(row['evidence']):
            found[row['fleet']].append(dict(**claim,fleet=row['fleet'],routine=True,order=row['source_key']))
    return found


def current_reform(db):
    return {r['fleet']:dict(r) for r in db.execute("""SELECT l.* FROM location_effective l JOIN
        (SELECT f.fleet, MAX(f.location_id) AS id,MIN(f.location_id) AS first_id FROM physical_fact f
         JOIN location_effective e ON e.id=f.location_id WHERE f.source='reform' GROUP BY f.fleet) latest
         ON l.id=latest.id ORDER BY latest.first_id""")}


def projected(db, reform):
    result=dict(reform)
    for fleet, claims in routine_claims(db).items():
        other = reform.get(fleet, {})
        # Parallel stages of one order can share the same physical visit. They
        # consume separate people, but the vehicle occupies only one vacancy.
        groups=defaultdict(list)
        for claim in claims:groups[(claim.get('order'),claim.get('box'))].append(claim)
        candidates=[]
        for same in groups.values():
            if len(same)>1 and same[0].get('box') and all(not c.get('uncertain') for c in same):
                candidates.append({**same[0],'stages':[c['stage'] for c in same],
                                   'stamp':min(c['stamp'] for c in same),'parallel':True})
            else:candidates.extend(same)
        if other.get('box') and not other.get('inferred'):
            candidates.insert(0, other)
        if len(candidates)==1 and not candidates[0].get('uncertain'):
            result[fleet]=dict(candidates[0])
        else:
            result[fleet]=dict(fleet=fleet,box='',reconciliation=True,claims=candidates,
                               claimed_boxes=sorted({c['box'] for c in candidates if c.get('box')}))
    return result


def boxes(position):
    return position.get('claimed_boxes') or ([position['box']] if position.get('box') else [])


class PhysicalConflict(ValueError):
    code='PHYSICAL_RECONCILIATION'
    public_message='Há registros físicos a conciliar. Solicite a conferência da ocupação do box.'


def require_consistent(positions,fleet,box):
    if any(p.get('reconciliation') and (f==fleet or box in boxes(p)) for f,p in positions.items()):
        raise PhysicalConflict(PhysicalConflict.public_message)


def fleet_history(db, fleet):
    """Keep original evidence and show the effective decision after a correction."""
    rows=db.execute("""SELECT f.id,f.source,f.source_key,f.kind,f.stamp,f.location_id,f.evidence,
                         e.stamp AS effective_stamp,e.id AS effective_id
                  FROM physical_fact f LEFT JOIN location_effective e ON e.id=f.location_id
                  WHERE f.fleet=? ORDER BY f.id DESC""",(fleet,))
    return [dict(id=r['id'],source=r['source'],key=r['source_key'],kind=r['kind'],stamp=r['stamp'],
                 location_id=r['location_id'],effective_stamp=r['effective_stamp'],
                 invalidated=r['location_id'] is not None and r['effective_id'] is None,
                 evidence=json.loads(r['evidence'])) for r in rows]
