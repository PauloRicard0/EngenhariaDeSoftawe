"""Read-only review of future approved reservations against current resource registration.
Never changes the approved baseline or the historical execution records.
"""
from datetime import datetime, timedelta
from collections import defaultdict
import motor
from routine_maintenance import local


def shift_contains(cal, start, end, *, check_presence=False):
    if motor.uses_civil_windows(cal):
        for value in motor.civil_days(start,end):
            midnight=datetime.combine(value,datetime.min.time())
            block=(max(start,midnight),min(end,midnight+timedelta(days=1)))
            if not motor.covers_window(motor.calendar_day_windows(cal,value,check_presence=check_presence),*block):
                return False
        return start<end
    day=start.date().isoformat()
    return (start.date()==end.date() and start.weekday() in cal['weekdays'] and day not in cal['holidays']
            and any(a<=start.strftime('%H:%M:%S')[:5] and end.time()<=datetime.strptime(b,'%H:%M').time()
                    for a,b in cal['shifts']))


def future_conflicts(config, plan, actual, now, allows=lambda fleet: True):
    """One diagnostic per future reform activity. Existing baseline remains unchanged."""
    res=motor.staffing_resources(config['resources'])
    people={p['id']:p for p in res['people']}; teams={t['id']:t for t in res['teams']}
    boxes={b['id']:b for b in res['boxes']}; cycles=motor.work_cycles(res['people']); away=motor.absence_periods(res.get('absences',[]))
    rows=[r for r in plan.get('rows',[]) if r.get('end') and local(r['end'])>now and actual.get(r['id'],{}).get('status')!='Encerrada']
    coverage=motor.staffing_coverage(rows,res)
    result=[]
    aggregate=simultaneous_conflicts(rows,plan,actual,res,now)
    for r in rows:
        if not allows(r['fleet']): continue
        problems=set(aggregate.get(r['id'],())); crew=set(r.get('people',[])); team=r.get('team'); classification=r['class']
        if not crew or not crew<=coverage[r['id']].get(team,set()): problems.add('Equipe, especialidade ou classe incompatível com o cadastro atual')
        if team not in teams or len(crew)>motor.team_class_capacity(teams[team],classification): problems.add('Capacidade da equipe ou da classe reduzida')
        calendar=motor.crew_calendar(config,sorted(crew))
        civil_windows=motor.uses_civil_windows(calendar)
        for slot in r.get('slots') or [r]:
            a,b=local(slot['start']),local(slot['end'])
            if b<=now: continue
            day=a.date().isoformat()
            if not shift_contains(calendar,a,b): problems.add('Horário fora do calendário atual')
            if civil_windows:
                absent=not shift_contains(calendar,a,b,check_presence=True)
            else:
                absent=any(not motor.person_works(p,day,cycles,away) for p in crew)
            if absent or not crew<=people.keys():
                problems.add('Executante ausente, de folga ou retirado do cadastro')
            effective_boxes=(motor.resource_on(boxes.get(r.get('box'),{}),str(value)) for value in motor.civil_days(a,b))
            if r.get('resource') and any(not box or not box.get('capacity') or not motor.box_handles(box,r)
                                         for box in effective_boxes):
                problems.add('Box indisponível ou incompatível')
        if problems: result.append({'id':r['id'],'fleet':r['fleet'],'activity':r.get('activity',r.get('stage','')),'start':r['start'],'end':r['end'],'reasons':sorted(problems)})
    return result


def simultaneous_conflicts(rows,plan,actual,res,now):
    """Sweep approved reservations against new simultaneous limits. No cross-scope details.
    Deduplicate the same fleet's physical stays and named technicians at a boundary.
    """
    days=defaultdict(list); warnings=defaultdict(set)
    by_fleet=defaultdict(set)
    teams={t['id']:t for t in res['teams']}; roster={p['id']:p['team'] for p in res['people']}; boxes={b['id']:b for b in res['boxes']}
    def add(a,b,record):
        a=max(a,now)
        while a<b:
            end=min(b,datetime.combine(a.date()+timedelta(days=1),datetime.min.time()))
            days[str(a.date())].append((a,end,record));a=end
    for row in rows:
        by_fleet[row['fleet']].add(row['id'])
        for slot in row.get('slots') or [row]:
            add(local(slot['start']),local(slot['end']),row)
    for stay in plan.get('stays',[]):
        if stay['fleet'] in by_fleet:
            add(local(stay['start']),local(stay['end']),{'fleet':stay['fleet'],'box':stay['box'],'people':[],'stay':True})
    for day,segments in days.items():
        starts=defaultdict(list);ends=defaultdict(list)
        for i,(a,b,r) in enumerate(segments):starts[a].append(i);ends[b].append(i)
        active={}
        for at in sorted(starts.keys()|ends.keys()):
            for i in ends.get(at,()):active.pop(i,None)
            for i in starts.get(at,()):active[i]=segments[i][2]
            team_people=defaultdict(set);class_people=defaultdict(set);box_fleets=defaultdict(set);person_rows=defaultdict(set)
            for r in active.values():
                for p in r.get('people',[]):
                    if p in roster:
                        team_people[roster[p]].add(p);class_people[roster[p],r.get('class')].add(p);person_rows[p].add(r['id'])
                if r.get('box'):box_fleets[r['box']].add(r['fleet'])
            overloaded={t for t,crew in team_people.items() if t in teams and len(crew)>teams[t]['capacity']}
            classes={(t,c) for (t,c),crew in class_people.items() if t in teams and len(crew)>motor.team_class_capacity(teams[t],c)}
            overboxes={k for k,fs in box_fleets.items() if len(fs)>(motor.resource_on(boxes.get(k,{}),day) or {}).get('capacity',0)}
            for r in active.values():
                if r.get('box') in overboxes:
                    for ident in (by_fleet[r['fleet']] if r.get('stay') else [r['id']]):warnings[ident].add('Capacidade simultânea do box excedida')
                if r.get('stay'):continue
                if any(roster.get(p) in overloaded for p in r.get('people',[])):warnings[r['id']].add('Capacidade simultânea da equipe excedida')
                if any((roster.get(p),r.get('class')) in classes for p in r.get('people',[])):warnings[r['id']].add('Capacidade simultânea da classe excedida')
                if any(len(person_rows[p])>1 for p in r.get('people',[])):warnings[r['id']].add('Executante com reservas simultâneas')
    return warnings
