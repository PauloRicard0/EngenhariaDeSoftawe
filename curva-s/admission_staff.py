"""Operational staffing gate. Does not mutate the approved plan."""
from motor import (after_record_time, staffing_coverage, staffing_resources,
                   person_class_rank, team_class_capacity)
from work_periods import office_windows
from executor_exclusivity import busy_roster
from box_release import OFFICE_TZ, is_released, completed, running
import json
from operational_errors import WorkingWindow
from datetime import timedelta
from box_release import office_datetime
from operational_policy import policy, capacity_reason, priority_key, priority_prefix, available_people


def active_reservations(db, positions, reports, clock, config=None):
    latest={p['id']:p for p in positions.values() if p.get('box') and p.get('id') is not None}
    ttl=policy(config or {})['reservation_minutes']
    out={}
    ids=list(latest)
    rows=(row for start in range(0,len(ids),500) for row in db.execute('SELECT * FROM entry_reservation WHERE location_id IN ('+','.join('?' for _ in ids[start:start+500])+')',ids[start:start+500]))
    for row in rows:
        if row['location_id'] not in latest:
            continue
        stamp=latest[row['location_id']].get('stamp')
        if not stamp:
            stored=db.execute('SELECT stamp FROM location WHERE id=?',(row['location_id'],)).fetchone()
            stamp=stored['stamp'] if stored else None
        if not stamp or office_datetime(clock)-office_datetime(stamp)>=timedelta(minutes=ttl):
            continue
        report=reports.get(row['activity'],{})
        if report.get('paused') or report.get('block'):
            continue
        if report.get('actual_start') and not after_record_time(report['actual_start'],clock):
            continue
        out[row['activity']]=dict(row,people=json.loads(row['people']))
    return out


def check_execution_crew(config, task, crew, local):
    resources=staffing_resources(config['resources'])
    pools=staffing_coverage([task],resources).get(task['id'],{})
    eligible=set().union(*pools.values())
    if len(crew)<max(1,int(task.get('crew',1))):
        raise ValueError('Equipe incompleta para iniciar ou retomar a etapa.')
    if crew-eligible:
        raise ValueError('Executante sem habilitação: '+', '.join(sorted(crew-eligible)))
    if not any(crew<=pool for pool in pools.values()):
        raise ValueError('Selecione executantes habilitados de uma mesma equipe.')
    available=available_people(config,local,resources)
    if crew-available:
        raise WorkingWindow('Equipe fora da escala ou jornada atual: '+', '.join(sorted(crew-available or crew)))


class Staffing:
    def __init__(self,tasks,plan,reports,config,observed,reservations,execution_plan=None,requested_people=None):
        self.tasks={t['id']:t for t in tasks}
        self.rows={r['id']:r for r in (plan or {}).get('rows',[])}
        self.independent=bool((plan or {}).get('independent_agenda'))
        execution_rows={r['id']:r for r in (execution_plan or plan or {}).get('rows',[])}
        self.reports=reports
        self.requested_people=requested_people or {}
        self.clock=observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
        self.day=self.clock[:10]
        self.resources=staffing_resources(config['resources'])
        self.people={p['id']:p for p in self.resources['people']}
        self.teams={t['id']:t for t in self.resources['teams']}
        self.cover=staffing_coverage(tasks,self.resources)
        self.busy=set().union(*(busy_roster(r,execution_rows.get(k,{}).get('people',[]),self.clock) for k,r in reports.items()))
        self.reservations=reservations
        self.busy_classes={p:self.tasks.get(k,{}).get('class') for k,r in reports.items() for p in busy_roster(r,execution_rows.get(k,{}).get('people',[]),self.clock)}
        self.extra_classes={}
        self.scheduled_other=set()
        cal=config['calendar']; local=observed.astimezone(OFFICE_TZ)
        at=local.hour*60+local.minute
        self.on_shift=any(a<=at<b for a,b in office_windows(local.date(),cal))
        self.available = available_people(config,local,self.resources)
        self.on_shift = self.on_shift or bool(self.available)
        # Conservative: do not lend a principal with released work due today in own class.
        self.primary_due=set()
        for k,r in self.rows.items():
            t=self.tasks.get(k); report=reports.get(k,{})
            if not t or completed(report,self.clock) or running(report,self.clock) or not r.get('start') or r['start'][:10]>self.day:
                continue
            if not is_released(t if 'deps' in t else r,reports,self.clock):
                continue
            for pool in self.cover.get(k,{}).values():
                self.primary_due.update(p for p in pool if person_class_rank(self.people[p],t['class'])==0)

    def capacity(self, people, classification, key=None, extra=()):
        held={p:self.tasks.get(k,{}).get('class') for k,r in self.reservations.items() if k!=key for p in r['people']}
        return capacity_reason(self.resources,people,classification,self.busy|set(held)|set(extra),{**self.busy_classes,**held,**self.extra_classes})

    def candidates(self,key,extra=(), *, ranked=False):
        t=self.tasks.get(key); row=self.rows.get(key,{})
        if not t:return [],'Atividade sem cadastro'
        if self.reports.get(key,{}).get('block') and not row.get('resume_pending'):
            return [],'Impedimento ativo: regularize antes da entrada'
        if not self.on_shift:return [],'Fora do expediente da oficina'
        held={p for k,r in self.reservations.items() if k!=key for p in r['people']}
        live_reform=bool(row.get('live_reform'))
        available=self.available-self.busy-held-(set() if live_reform else set(extra)|self.scheduled_other)
        need=int(t.get('crew',1)); planned=list(row.get('people',[])); options=[]
        requested=self.requested_people.get(key)
        if self.independent and not live_reform and not row.get('direct_first_entry'):
            # Automatic suggestions retain the reserved crew. A user may explicitly
            # select the actual crew, still subject to all other reservations.
            if requested is None and (not planned or len(set(planned))!=need):
                return [],'Reserva sem equipe completa: revise a agenda'
            others={p for k,r in self.rows.items() if k!=key and not completed(self.reports.get(k,{}),self.clock)
                    for slot in r.get('slots') or [r] if slot.get('start','')[:16]<=self.clock<slot.get('end','')[:16]
                    for p in r.get('people',[])}
            if requested is None:available &= set(planned)-others
            else:available -= others
        elif self.independent and not live_reform:
            others={p for k,r in self.rows.items() if k!=key and not completed(self.reports.get(k,{}),self.clock) for slot in r.get('slots') or [r] if slot.get('start','')[:16]<=self.clock<slot.get('end','')[:16] for p in r.get('people',[])}
            available -= others
        if requested is not None:
            if len(requested)<need:return [],'Equipe selecionada incompleta: confira os executantes da etapa'
            chosen=set(requested)
            if not any(chosen<=pool for pool in self.cover.get(key,{}).values()):
                return [],'A equipe selecionada não está habilitada para a etapa. Selecione executantes habilitados de uma mesma equipe'
            if not chosen<=available:
                return [],'Há executantes selecionados ocupados, reservados ou fora da jornada. Revise a equipe da etapa'
            reason=self.capacity(requested,t['class'],key,() if live_reform else extra)
            return ([],reason) if reason else (list(requested),'')
        for team,pool in self.cover.get(key,{}).items():
            if team_class_capacity(self.teams[team],t['class'])<need:continue
            free=[p for p in pool & available if ranked or person_class_rank(self.people[p],t['class'])!=2 or p not in self.primary_due]
            free.sort(key=lambda p:(person_class_rank(self.people[p],t['class']),p not in planned,p))
            if len(free)>=need:
                chosen=free[:need]
                if self.capacity(chosen,t['class'],key,() if live_reform else extra):continue
                options.append((sum(person_class_rank(self.people[p],t['class']) for p in chosen),sum(p not in planned for p in chosen),team!=row.get('team'),team,chosen))
        if not options:return [],'Aguardando executantes habilitados e disponíveis'
        return min(options)[-1],''

    def decorate(self,admission):
        # Ranking is advisory for reform. Only actual/held resources and physical
        # presence authorize it; an earlier forecast cannot occupy a free box.
        from itertools import groupby
        entries=[(box,e) for box,s in admission.items() for e in s.get('operational',[])]
        for _,e in entries:
            if e.get('routine_order') and 'emergency' not in e:
                e['emergency']=e.get('priority')==100  # legacy callers
        entries.sort(key=lambda x:priority_prefix(x[1]))
        slots={box:s['free'] for box,s in admission.items()}; extra=set()
        ranks={box:0 for box in admission}
        allocated_fleets=set()
        def evaluate(e):
            key=e.get('planned_id') or e.get('activity')
            classification=e.get('classification') or self.tasks.get(key,{}).get('class')
            if e.get('routine_order'):
                people=list(e.get('routine_people',[]));held={p for r in self.reservations.values() for p in r['people']}
                reason=e.get('routine_block') or ('Aguardando executantes habilitados e disponíveis' if not people or not set(people)<=self.available-self.busy-held-extra else '')
                if reason:people=[]
            else:
                people,reason=([],e['queue_block']) if e.get('queue_block') else self.candidates(key,extra,ranked=True)
            if people:
                reason=self.capacity(people,classification,key,() if e.get('live_reform') else extra)
                if reason:people=[]
            if e['fleet'] in allocated_fleets and not e.get('live_reform'):people=[];reason='Frota já autorizada em outra etapa'
            crew_ranks=[person_class_rank(self.people[p],classification) for p in people]
            return people,reason,classification,crew_ranks
        global_rank=0
        for _,group in groupby(entries,key=lambda x:priority_prefix(x[1])):
            pending=list(group)
            # Re-evaluate preferences after each allocation: a principal may have become busy.
            evaluated=[(box,e,evaluate(e)) for box,e in pending]
            def ranked(items):
                return sorted(items,key=lambda x:(priority_key(x[1],x[2][3]),x[0]),reverse=True)
            evaluated=ranked(evaluated)
            while evaluated:
                box,e,(people,reason,classification,crew_ranks)=evaluated.pop()
                global_rank+=1;ranks[box]+=1
                e.update(rank=ranks[box],global_rank=global_rank,staff_people=people,staff_reason=reason,can_enter=False)
                if not people:e['entry_reason']=reason
                elif (admission[box]['free'] if e.get('live_reform') else slots[box])<=0:e['entry_reason']='Aguardando vaga'
                else:
                    e['can_enter']=True;e['entry_reason']=''
                    if not e.get('live_reform'):
                        slots[box]-=1;extra.update(people)
                        self.extra_classes.update({p:classification for p in people});allocated_fleets.add(e['fleet'])
                        evaluated=ranked((b,item,evaluate(item)) for b,item,_ in evaluated)
                from reform_execution import entry_code
                e['entry_code']=entry_code(e['entry_reason'])
                e['team_repairable']=e['entry_code'] in ('CREW_QUALIFICATION','CREW_BUSY','WORKING_WINDOW','TEAM_CAPACITY')
        # Eligibility is evaluated for one confirmation at a time. A second
        # advisory allocation explains how many can share today's real capacity
        # without presenting several individually apt fleets as simultaneous.
        proposal_slots={box:max(0,state['free']) for box,state in admission.items()}
        proposed_people=set(); proposed_fleets=set()
        for box,entry in sorted(entries,key=lambda item:item[1].get('global_rank',999999)):
            entry['individually_eligible']=bool(entry.get('can_enter'))
            entry['eligibility_scope']='individual' if entry.get('live_reform') else 'ordered'
            entry['recommended_now']=False
            people=entry.get('staff_people',[])
            key=entry.get('planned_id') or entry.get('activity')
            if (not entry.get('can_enter') or proposal_slots[box]<=0 or entry['fleet'] in proposed_fleets
                    or proposed_people.intersection(people)):
                continue
            if self.capacity(people,entry.get('classification'),key,proposed_people):
                continue
            entry['recommended_now']=True
            proposal_slots[box]-=1;proposed_people.update(people);proposed_fleets.add(entry['fleet'])
            self.extra_classes.update({person:entry.get('classification') for person in people})
        for state in admission.values():
            state['operational'].sort(key=lambda entry:entry['rank'])
            state.update(free_slots=max(0,state['free']),
                eligible_count=sum(bool(entry.get('can_enter')) for entry in state['operational']),
                recommendation_count=sum(bool(entry.get('recommended_now')) for entry in state['operational']),
                admission_basis='revalidate_each_confirmation')
        return admission


def validate_reservations(key,record,planned,clock,reservations):
    active=busy_roster(record,planned,clock)
    if not active:return
    for other,r in reservations.items():
        if key!=other and active.intersection(r['people']):
            raise ValueError('Executante reservado para entrada de outra atividade: '+other+'. Registre a saída da frota ou revise a reserva antes de iniciar.')
