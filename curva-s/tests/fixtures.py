"""Dados sintéticos usados somente pelos testes."""
from datetime import timedelta
from app import task_data
from motor import STATES, schedule
from storage import encode, now
from app import today

def populate_fixture(store):
    with store.db(True,actor='Teste') as db:
        if store.tasks(db):
            return
        conf,rev=store.config(db)
        res=conf['resources']
        fleet=[('CL-101','Colhedora','Colhedoras','Colheita','Mecânica','Principal',40,50),
               ('TR-204','Trator','Tratores','Apoio agrícola','Elétrica','Principal',32,100),
               ('CM-305','Caminhão','Caminhões','Transporte','Mecânica','Principal',48,30),
               ('MB-412','Motobomba','Motobombas','Irrigação','Lubrificação','',16,100),
               ('CR-516','Carretel','Carretéis','Irrigação','Pintura','Pintura',24,0),
               ('TB-608','Transbordo','Transbordos','Colheita','Estrutural/Caldeiraria','Principal',36,0),
               ('RB-709','Reboque','Reboques','Transporte','Rodante/Borracharia','Rodante',24,65),
               ('CL-113','Colhedora','Colhedoras','Colheita','Elétrica','Principal',32,0)]
        start=today()-timedelta(days=21)
        start-=timedelta(days=start.weekday())
        tasks=[]
        for i,(code,equipment,cls,group,sector,resource,weight,pct) in enumerate(fleet):
            team=f'Equipe {sector.split("/")[0]}'
            if team not in {t['id'] for t in res['teams']}:
                res['teams'].append(dict(id=team,skills=[sector],origin=sector,capacity=3))
                res['people'] += [dict(id=f'Técnico {i+1:02d}{letter}',team=team) for letter in 'AB']
            if resource:
                res['boxes'].append(dict(id=f'Box {i+1:02d}',kind=resource,classes=[cls],capacity=1))
            first=start+timedelta(days=[3,0,7,2,22,21,8,28][i])
            task=task_data(dict(fleet=code,stage='01',equipment=equipment,group=group,**{'class':cls},sector=sector,
                   resource=resource,backlog=weight,duration=weight/2,crew=2 if i%3==0 else 1,earliest=str(first)))
            tasks.append(task)
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',(task['id'],code,task['stage'],encode(task)))
            if pct:
                ast=first+timedelta(days=1)
                end=str(ast+timedelta(days=2)) if pct==100 else ''
                actual=dict(pct=pct,status=STATES[2 if pct==100 else 1],actual_start=str(ast),actual_end=end,
                            notes='',block='Aguardando inspeção' if i==2 else '',owner=team,stamp=now(),author='Teste')
                if pct<100:
                    # Etapa em andamento tem executantes confirmados desde o início (regra de partida). Sem a lista, o
                    # sistema trataria como ocupados os executantes que o plano vigente prevê para ela, e isso muda a
                    # cada novo plano aprovado.
                    members=[person['id'] for person in res['people'] if person['team']==team]
                    actual['people']=members[:task['crew']]
                db.execute('INSERT INTO actual VALUES(?,1,?)',(task['id'],encode(actual)))
        result=schedule(tasks,res,conf['calendar'],start,start+timedelta(days=42))
        if result['errors']:
            raise ValueError(result['errors'])
        db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)',(now(),'Teste',encode(result)))
        db.execute('UPDATE settings SET data=?,revision=1',(encode(conf),))


def populate_legacy(store):
    """Cadastros antigos, com a mesma coisa escrita de formas diferentes, e um planejamento aprovado nesse estado."""
    from datetime import date
    from motor import annual_calendar
    with store.db(True, actor='Teste') as db:
        conf, rev = store.config(db)
        res = conf['resources']
        res['teams'] = [
            dict(id='EQUIPE MECÂNICA', skills=['MECÂNICA', 'LUBRIFICAÇÃO'], origin='MECÂNICA', capacity=2, group='COLHEITA'),
            dict(id='Equipe Caldeiraria', skills=['CALDEIRARIA', 'Caldeiraria'], origin='CALDEIRARIA', capacity=1),
            dict(id='EQUIPE BORRACHARIA', skills=['Borracharia'], origin='BORRACHARIA', capacity=1,
                 periods=[dict(start='2026-12-01', end='2027-03-01', capacity=2, origin='BORRACHARIA', group='Transporte')])]
        res['people'] = [dict(id='M1', name='ANA SOUZA', team='EQUIPE MECÂNICA'), dict(id='M2', name='Bia Lima', team='EQUIPE MECÂNICA'),
                         dict(id='C1', name='CAIO', team='Equipe Caldeiraria'), dict(id='B1', name='DUDA', team='EQUIPE BORRACHARIA')]
        res['boxes'] = [dict(id='BOX 01', name='BOX PRINCIPAL 1', kind='Principal', classes=['COLHEDORAS', 'Colhedoras'], capacity=1),
                        dict(id='BOX 02', name='box rodante', kind='RODANTE', classes=['REBOQUES'], capacity=1)]
        res['absences'] = [dict(person='M1', kind='FÉRIAS', start='2026-12-20', end='2027-01-05')]
        conf['equipment'] = [
            dict(fleet='CL-1', equipment='COLHEDORA JOHN DEERE', group='COLHEITA', **{'class': 'COLHEDORAS'}),
            dict(fleet='CL-2', equipment='Colhedora Case IH', group='Colheita', **{'class': 'Colhedoras'}),
            dict(fleet='RB-1', equipment='REBOQUE 2 EIXOS', group='TRANSPORTE', **{'class': 'REBOQUES'})]
        conf['class_rules'] = {'COLHEDORAS': dict(earliest='2026-12-01', latest='', group='COLHEITA'),
                               'Colhedoras': dict(earliest='', latest='', group='')}
        start = date(2026, 12, 1)
        structure = [dict(cls='COLHEDORAS', stage='1', position=1, activity='REVISÃO GERAL', system='EIXOS E CUBOS', sector='MECÂNICA',
                          deps=[], backlog=8, days=1, crew=1, effort=8, mandatory=True, box='', box_mode='none'),
                     dict(cls='COLHEDORAS', stage='2', position=2, activity='Solda do chassi', system='CHASSI', sector='CALDEIRARIA',
                          deps=['1'], backlog=8, days=1, crew=1, effort=8, mandatory=False, box='', box_mode='none'),
                     dict(cls='REBOQUES', stage='1', position=1, activity='TROCA DE PNEUS', system='RODAGEM', sector='BORRACHARIA',
                          deps=[], backlog=4, days=1, crew=1, effort=4, mandatory=False, box='', box_mode='none')]
        for stage in structure:
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?)', (stage['cls'], stage['stage'], encode(stage)))
        tasks = []
        for fleet, cls, group, stage, sector, resource in [
                ('CL-1', 'COLHEDORAS', 'COLHEITA', '1', 'MECÂNICA', 'Principal'), ('CL-1', 'COLHEDORAS', 'COLHEITA', '2', 'CALDEIRARIA', ''),
                ('CL-2', 'Colhedoras', 'Colheita', '1', 'MECÂNICA', ''), ('RB-1', 'REBOQUES', 'TRANSPORTE', '1', 'BORRACHARIA', 'RODANTE')]:
            equipment = next(row['equipment'] for row in conf['equipment'] if row['fleet'] == fleet)
            task = dict(fleet=fleet, stage=stage, equipment=equipment, group=group, sector=sector, resource=resource, deps=['CL-1|1'] if stage == '2' and fleet == 'CL-1' else [],
                        dependency_rules={}, os='A DEFINIR', backlog=8.0, duration=4.0, crew=1, priority=0, earliest=str(start), latest='',
                        id=f'{fleet}|{stage}', **{'class': cls})
            tasks.append(task)
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', (task['id'], fleet, stage, encode(task)))
        plan = schedule(tasks, res, annual_calendar(), start, start + timedelta(days=30))
        db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
        db.execute('UPDATE settings SET data=?,revision=1', (encode(conf),))
    return plan
