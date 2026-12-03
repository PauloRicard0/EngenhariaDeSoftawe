"""Permanência a partir dos intervalos físicos. Conflitos entre boxes não geram horas."""
from collections import defaultdict
import json
from box_time import recorded_visits
from freshness import office_naive


def read(db, observed, fleets=None):
    if fleets is not None and not fleets:
        return defaultdict(list),{}
    args=tuple(sorted(fleets)) if fleets is not None else ()
    clause=(' WHERE fleet IN ('+','.join('?' for _ in args)+')') if args else ''
    movements=db.execute('SELECT fleet,box,stamp FROM location_effective'+clause+' ORDER BY id',args)
    actual,reform_active=recorded_visits(movements,observed)
    sql="SELECT fleet,source_key,kind,stamp,evidence FROM physical_fact WHERE source='routine'"
    if args:sql+=' AND fleet IN ('+','.join('?' for _ in args)+')'
    streams=defaultdict(dict)
    for row in db.execute(sql+' ORDER BY id',args):
        fleet=row['fleet']
        stream=streams[fleet,row['source_key']]
        evidence=json.loads(row['evidence'])
        if row['kind']=='legacy_visits':
            for visit in evidence:
                if visit.get('start') and visit.get('end') and visit.get('box'):
                    actual[fleet,visit['box']].append((office_naive(visit['start']),office_naive(visit['end'])))
            continue
        stamp=office_naive(row['stamp']) if row['stamp'] else None
        if stamp and stamp>observed:continue
        current={(v['stage'],v['box']):office_naive(v['stamp']) for v in evidence
                 if v.get('box') and v.get('stamp') and not v.get('uncertain')}
        if stamp:
            for key in stream.keys()-current.keys():
                actual[fleet,key[1]].append((stream[key],max(stream[key],stamp)))
        stream.clear()
        stream.update(current)
    if not streams:return actual,reform_active
    routine_fleets={fleet for fleet,_ in streams}
    for (fleet,_),entries in streams.items():
        for (_,box),start in entries.items():
            actual[fleet,box].append((start,None))
    by_fleet=defaultdict(list)
    for (fleet,box),periods in actual.items():
        for start,end in periods:
            if start<=observed:by_fleet[fleet].append((box,start,end if end and end<=observed else None))
    result=defaultdict(list,{k:v for k,v in actual.items() if k[0] not in routine_fleets})
    active={fleet:v for fleet,v in reform_active.items() if fleet not in routine_fleets}
    for fleet,periods in by_fleet.items():
        if fleet not in routine_fleets:continue
        changes=defaultdict(list)
        for box,start,end in periods:
            if end==start:continue
            changes[start].append((box,1))
            if end:changes[end].append((box,-1))
        held=defaultdict(int)
        last_box=entered=None
        for stamp,events in sorted(changes.items()):
            for box,delta in events:
                held[box]+=delta
                if not held[box]:del held[box]
            # A sobreposição do mesmo box conta uma vez. Dois boxes são evidência conflitante.
            current=next(iter(held)) if len(held)==1 else None
            if current!=last_box:
                if last_box:result[fleet,last_box].append((entered,stamp))
                last_box,entered=current,stamp
        if last_box:
            result[fleet,last_box].append((entered,None))
            active[fleet]=(last_box,entered)
    return result,active
