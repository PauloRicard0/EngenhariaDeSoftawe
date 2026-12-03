"""Servidor de demonstração da fila por box, com o cenário do relato da oficina.

Grupo REBOQUES, classe Reboques. Etapa 1 é a lavagem (box Lavagem) e a etapa 2 exige um box Principal (BOX 1 e BOX 2, uma vaga cada).
* BOX 1 está ocupado por R100, que está em andamento mas sem apontamento há dias (segura a vaga);
* BOX 2 está ocupado por R101, parada: a etapa em curso terminou e a seguinte espera predecessora;
* R1953, R1954 e R1955 já lavaram, estavam previstas para o começo e esperam box há muito tempo (atrasadas);
* R2004 e R2010 estavam previstas para o fim do plano e a lavagem as antecipou: liberadas, mas "Programadas" no plano;
* R3001 ainda espera a lavagem (predecessora) e não entra na fila.
Contas: admin / admin-pass-2026 · plano / plano-pass-2026 · editor (encarregado) / editor-pass-2026. Uso: python3 tests/qa_queue_server.py PORTA
"""
import sys, tempfile, threading
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
from support import start_clock, start_server_clock  # noqa: E402 — antes de importar o PCM: o relógio fixo vale desde o início
night_shift = 'night-shift' in sys.argv[2:]
SERVER_CLOCK = start_clock('2026-11-28 05:00:00', tick=True) if night_shift else start_server_clock()
from datetime import timedelta
from app import API, Store, BoundedServer, save_actual, today, task_data
from access import normalize_access
import planning
from motor import schedule
from storage import encode, now


class Quiet(API):
    def log_message(self, *a): pass
    def log_request(self, *a, **k): pass


tmp = tempfile.TemporaryDirectory()
store = Store(Path(tmp.name) / 'queue.sqlite3')
BOXES = [('LAVAGEM', 'Lavagem'), ('BOX 1', 'Principal'), ('BOX 2', 'Principal')]
EARLY = ['R1953', 'R1954', 'R1955']                 # previstas para o começo do plano
LATE_PLAN = ['R2004', 'R2010']                      # previstas para o fim do plano
FLEETS = ['R100', 'R101'] + EARLY + LATE_PLAN + ['R3001']

tv_fixture = 'tv-extra' in sys.argv[2:]
queue_review = 'queue-review' in sys.argv[2:]
queue_followup = 'queue-followup' in sys.argv[2:]
if tv_fixture:
    FLEETS.append('R4000')

with store.db(True, actor='Teste') as db:
    conf, _ = store.config(db)
    res = conf['resources']
    res['teams'] = [dict(id='EQUIPE CALDEIRARIA', skills=['Caldeiraria', 'Lavagem'], origin='Caldeiraria', capacity=6)]
    res['people'] = [dict(id='390001', name='CARLOS SOUZA', team='EQUIPE CALDEIRARIA'),
                     dict(id='390002', name='ANA LIMA', team='EQUIPE CALDEIRARIA')]
    res['boxes'] = [dict(id=name, kind=kind, classes=[], capacity=1) for name, kind in BOXES]
    start = today() - timedelta(days=21)
    start -= timedelta(days=start.weekday())
    tasks = []
    for fleet in FLEETS:
        later = str(start + timedelta(days=45 if fleet in LATE_PLAN else 0))
        if fleet == 'R4000':
            later = str(start + timedelta(days=21))
        for stage, (sector, resource, backlog) in enumerate((('Lavagem', 'Lavagem', 4), ('Caldeiraria', 'Principal', 34.5),
                                                              ('Caldeiraria', 'Principal', 20)), 1):
            task = task_data(dict(fleet=fleet, stage=str(stage), os=f'QA-{fleet}-{stage}', equipment=f'Reboque {fleet}', group='REBOQUES', sector=sector,
                                  resource=resource, backlog=backlog, duration=2 if stage == 1 else 5, crew=1,
                                  earliest=later) | {'class': 'Reboques'})
            if stage > 1:
                task['deps'] = [f'{fleet}|{stage - 1}']
            tasks.append(task)
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', (task['id'], fleet, str(stage), encode(task)))
    plan = schedule(tasks, res, conf['calendar'], start, start + timedelta(days=120))
    if night_shift:
        # Sábado civil às 02h. A pessoa recém-cadastrada ainda não aparece no plano aprovado.
        conf['calendar']['holidays'] = ['2026-11-28']
        res['people'].append(dict(id='390009', name='EXECUTANTE NOTURNO', team='EQUIPE CALDEIRARIA'))
    db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
    db.execute('UPDATE settings SET data=?,revision=1', (encode(conf),))
    old, recent = str(today() - timedelta(days=15)), str(today() - timedelta(days=3))
    clean = dict(actual_start='', actual_end='')
    # Ocupantes dos boxes.
    for fleet, box in (('R100', 'BOX 1'), ('R101', 'BOX 2')):
        db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)', (fleet, 'admin', now(), box))
        save_actual(db, f'{fleet}|1', 0, dict(status='Encerrada', pct=100, actual_start=old + 'T07:30', actual_end=old + 'T10:30'), 'admin')
    save_actual(db, 'R100|2', 0, dict(status='Em andamento', pct=30, actual_start=old + 'T13:00', actual_end=''), 'admin')
    save_actual(db, 'R101|2', 0, dict(status='Encerrada', pct=100, actual_start=old + 'T13:00', actual_end=recent + 'T10:00'), 'admin')
    # Lavagem concluída: as atrasadas há duas semanas, as antecipadas há poucos dias.
    for fleet in EARLY:
        save_actual(db, f'{fleet}|1', 0, dict(status='Encerrada', pct=100, actual_start=old + 'T07:30', actual_end=old + 'T10:30'), 'admin')
    for fleet in LATE_PLAN:
        save_actual(db, f'{fleet}|1', 0, dict(status='Encerrada', pct=100, actual_start=recent + 'T07:30', actual_end=recent + 'T10:30'), 'admin')
    if queue_followup:
        # Reforma legada com quatro conclusões e uma etapa ainda fora do plano e da fila.
        fleet = 'R5550'
        for stage in range(1, 6):
            task = task_data(dict(fleet=fleet, stage=str(stage), os=f'QA-{fleet}-{stage}', equipment='Reboque em reforma',
                                  group='REBOQUES', sector='Lavagem', resource='Lavagem', backlog=2,
                                  duration=2, crew=1, earliest=old) | {'class': 'Reboques', 'required_box': 'LAVAGEM'})
            if stage > 1:
                task['deps'] = [f'{fleet}|{stage - 1}']
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', (task['id'], fleet, str(stage), encode(task)))
            if stage < 5:
                day = str(today() - timedelta(days=10-stage))
                save_actual(db, task['id'], 0, dict(status='Encerrada', pct=100, actual_start=day + 'T07:30',
                                                   actual_end=day + 'T09:30'), 'admin')

store.user('admin', 'admin-pass-2026', 'administrador')
store.user('plano', 'plano-pass-2026', 'planejador')
store.user('editor', 'editor-pass-2026', 'encarregado')
if queue_review:
    store.user('fila-limitada', 'fila-limitada-2026', 'encarregado', ['edit'],
               scope=encode({'fleets': ['R1953', 'R3001']}))
if tv_fixture:
    store.user('tv', 'tv-pass-2026', 'tv')
    store.user('tv-custos', 'tv-custos-pass-2026', 'tv')
    with store.db(True, actor='Teste') as db:
        access = normalize_access(dict(pages=['actions', 'week', 'costs'], utilities=['tv']), 'tv')
        db.execute("UPDATE users SET access=? WHERE name='tv-custos'", (access,))
        stamp = now()
        batch = db.execute('INSERT INTO cost_batch(stamp,author,kind,data) VALUES(?,?,?,?)',
                           (stamp, 'Teste', 'import', '{}')).lastrowid
        db.execute('INSERT INTO cost_line(batch,code,os,item_code,item,system,qty,total) VALUES(?,?,?,?,?,?,?,?)',
                   (batch, 'R100', 'OS1', 'P1', 'Peça', 'Estrutural', 1, 1500))
        db.execute('INSERT INTO cost_plan(fleet,amount,author,stamp) VALUES(?,?,?,?)',
                   ('R100', 1000, 'Teste', stamp))
server = BoundedServer(('127.0.0.1', int(sys.argv[1])), Quiet)
server.login_lock, server.attempts = threading.Lock(), {}
server.public_origin = None
server.store, server.secure = store, False
server.planning = planning.SimulationWorker(store)
print(f'READY {server.server_address[1]}' if queue_review else 'READY', flush=True)
server.serve_forever()
