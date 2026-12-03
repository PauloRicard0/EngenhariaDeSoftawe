"""Servidor fictício para tests/check_replan.mjs.

Dez frotas em sequência por semanas, a 1971 no box de Lubrificação antes da vez e, com o argumento "with",
dois pedidos de replanejamento: um aguardando análise (1955 com a 1961) e um recusado (1954 com a 1957).
Contas: admin, editor (encarregado), plano (planejador), gestor (só consulta) e colheita (encarregado restrito ao grupo COLHEITA).
O argumento "tv" programa as frotas no passado, com nove setores, para validar várias páginas de atrasos.
O argumento "dashboard" inclui uma frota concluída e etapas encadeadas em execução para os comparativos.
Uso: python3 tests/qa_replan_server.py PORTA [with|tv|dashboard|empty]
"""
import sys, tempfile, threading, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
from support import start_server_clock  # noqa: E402 — antes de importar o PCM: o relógio fixo vale desde o início
SERVER_CLOCK = start_server_clock()
from datetime import timedelta
from app import API, Store, BoundedServer, save_actual, today, task_data
import planning, replan
from motor import schedule
from storage import encode, now
class Quiet(API):
    def log_message(self,*a): pass
    def log_request(self,*a,**k): pass
tmp=tempfile.TemporaryDirectory()
store=Store(Path(tmp.name)/'replan.sqlite3')
mode=sys.argv[2] if len(sys.argv)>2 else ''
if mode!='empty':
    with store.db(True,actor='Teste') as db:
        conf,_=store.config(db); res=conf['resources']
        res['teams']=[dict(id='EQUIPE MECÂNICA',skills=['Mecânica','Lubrificação'],origin='Mecânica',capacity=14),
                      dict(id='EQUIPE ELÉTRICA',skills=['Elétrica'],origin='Elétrica',capacity=10)]
        res['people']=[dict(id=f'37{i:04d}',name=f'Mecânico {i}',team='EQUIPE MECÂNICA') for i in range(1,5)]+\
                      [dict(id=f'38{i:04d}',name=f'Eletricista {i}',team='EQUIPE ELÉTRICA') for i in range(1,3)]
        res['boxes']=[dict(id='LUBRIFICAÇÃO',kind='Lubrificação',classes=[],capacity=1,positions=['lubrificacao-fundo']),
                      dict(id='PRINCIPAL 1',kind='Principal',classes=[],capacity=1)]
        start=today()-timedelta(days=65 if mode=='tv' else 10)
        start-=timedelta(days=start.weekday())
        fleets=[('1953','REBOQUES'),('1954','REBOQUES'),('1955','REBOQUES'),('1956','REBOQUES'),('1957','REBOQUES'),('1961','REBOQUES'),
                ('1971','REBOQUES'),('1972','REBOQUES'),('1973','COLHEITA'),('1974','COLHEITA')]
        tv_sectors=['Caldeiraria','Pintura','Borracharia','Diagnóstico','Hidráulica','Ar-condicionado'] if mode=='tv' else []
        res['teams'][0]['skills'].extend(tv_sectors)
        tasks=[]
        for fleet_index,(fleet,group) in enumerate(fleets):
            for stage in range(1,7):
                resource='Lubrificação' if stage==2 else 'Principal'
                sector=['Mecânica','Lubrificação','Mecânica','Mecânica','Lubrificação','Elétrica'][stage-1]
                if stage==1 and fleet_index<len(tv_sectors):
                    sector=tv_sectors[fleet_index]
                crew=1 if mode=='dashboard' and fleet=='1956' and stage==2 else 2
                t=task_data(dict(fleet=fleet,stage=str(stage),equipment=f'REBOQUE {fleet}' if group=='REBOQUES' else f'COLHEDORA {fleet}',group=group,sector=sector,
                    resource=resource,backlog=30,duration=5,crew=crew,earliest=str(start))|{'class':group})
                if mode=='dashboard' and fleet=='1956' and stage in (2,3):
                    t['deps']=[f'{fleet}|{stage-1}']
                tasks.append(t); db.execute('INSERT INTO activity VALUES(?,?,?,?)',(t['id'],fleet,str(stage),encode(t)))
        plan=schedule(tasks,res,conf['calendar'],start,start+timedelta(days=120))
        cur=db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?) RETURNING id',(now(),'Teste',encode(plan))).fetchone()
        db.execute('UPDATE settings SET data=?,revision=1',(encode(conf),))
        db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('1971','editor',now(),'LUBRIFICAÇÃO'))
        finished_day=str(today()-timedelta(days=1))
        save_actual(db,'1956|1',0,dict(status='Encerrada',pct=100,actual_start=finished_day+'T07:30',
                                    actual_end=finished_day+'T10:30'),'editor')
        if mode=='dashboard':
            save_actual(db,'1956|2',0,dict(status='Em andamento',pct=40,actual_start=finished_day+'T13:00',
                                         actual_end=''),'editor')
            for stage in range(1,7):
                save_actual(db,f'1974|{stage}',0,dict(status='Encerrada',pct=100,actual_start=finished_day+'T07:30',
                                                    actual_end=finished_day+'T10:30'),'editor')
        if mode=='with':
            mk=lambda fleet,partner,reason,cause='swap':replan.create(db,'editor',plan,cur['id'],dict(request_id=str(uuid.uuid4()),fleet=fleet,partner=partner,cause=cause,reason=reason),now())
            a=mk('1955','1961','A 1961 foi atendida antes e a 1955 ficou aguardando.')
            b=mk('1954','1957','A 1957 foi atendida antes por urgência.')
            replan.decide(db,'admin',plan,dict(id=b,decision='reject',reason='A 1957 tem prazo de entrega fixo. Mantemos a ordem.'),now(),actual={})
store.user('admin','admin-pass-2026','administrador')
store.user('editor','editor-pass-2026','encarregado')
store.user('plano','plano-pass-2026','planejador')
store.user('gestor','gestor-pass-2026','gestor')
if mode!='empty':
    import scope as fleet_scope
    with store.db() as db:
        conf,_=store.config(db)
        known=fleet_scope.known_values(conf,store.tasks(db))
    store.user('colheita','colheita-pass-2026','encarregado',
               scope=fleet_scope.normalize(dict(restricted=True,groups=['COLHEITA']),'encarregado',known))
server=BoundedServer(('127.0.0.1',int(sys.argv[1])),Quiet)
server.login_lock,server.attempts=threading.Lock(),{}
server.public_origin=None
server.store,server.secure=store,False
server.planning=planning.SimulationWorker(store)
print('READY',flush=True)
server.serve_forever()
