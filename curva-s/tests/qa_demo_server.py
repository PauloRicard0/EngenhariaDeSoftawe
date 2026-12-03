"""Servidor de demonstração com dados fictícios para avaliar a Oficina 3D, o Modo TV e o Layout.

Cria 18 frotas em 15 boxes da planta, com várias disciplinas por frota, avanços variados, uma frota
parada por falta de peça (impedimento registrado).
Contas: admin / admin-pass-2026 · plano / plano-pass-2026 · tv / tv-pass-2026-xx.
Uso: python3 tests/qa_demo_server.py PORTA
"""
import sys, tempfile, threading
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
from support import start_server_clock  # noqa: E402 — antes de importar o PCM: o relógio fixo vale desde o início
SERVER_CLOCK = start_server_clock()
from datetime import timedelta
from app import API, Store, BoundedServer, save_actual, today, task_data
import planning
from motor import schedule
from storage import encode, now


class Quiet(API):
    def log_message(self, *a): pass
    def log_request(self, *a, **k): pass


tmp = tempfile.TemporaryDirectory()
store = Store(Path(tmp.name) / 'demo.sqlite3')
SECTORS = [('Mecânica', 'Principal'), ('Elétrica', 'Elétrica'), ('Caldeiraria', 'Caldeiraria'), ('Pintura', 'Pintura')]
FLEETS = [  # frota, equipamento, classe, grupo, box, avanço alvo (0–100), situação
    ('QA-101', 'Motobomba TCA', 'Motobombas', 'Irrigação', 'Lubrificação', 0),
    ('QA-109', 'Reboque canavieiro', 'Reboques', 'Transporte', 'Reboques', 13),
    ('QA-117', 'Trator 4x4', 'Tratores', 'Apoio agrícola', 'Ar-condicionado', 91),
    ('QA-201', 'Veículo leve', 'Veículos leves', 'Apoio agrícola', 'Veículos leves', 26),
    ('QA-207', 'Caminhão basculante', 'Caminhões', 'Transporte', 'Caminhões', 68),
    ('QA-213', 'Pá carregadeira', 'Máquinas agrícolas', 'Apoio agrícola', 'Máquinas agrícolas 1', 52),
    ('QA-222', 'Trator médio', 'Máquinas agrícolas', 'Apoio agrícola', 'Máquinas agrícolas 2', 35),
    ('QA-231', 'Carretel irrigador', 'Carretéis', 'Irrigação', 'Carretel irrigador', 74),
    ('QA-242', 'Motobomba', 'Motobombas', 'Irrigação', 'Motobomba', 17),
    ('QA-308', 'Colhedora de cana', 'Colhedoras', 'Colheita', 'Colhedoras · fundo', 78),
    ('QA-315', 'Transbordo', 'Transbordos', 'Colheita', 'Transbordo', 30),
    ('QA-320', 'Caminhão comboio', 'Caminhões', 'Transporte', 'Caldeiraria', 43),
    ('QA-330', 'Colhedora de cana', 'Colhedoras', 'Colheita', 'Colhedoras · frente', 96),
    ('QA-341', 'Trator pesado', 'Máquinas agrícolas', 'Apoio agrícola', 'Elétrica', 8),
    ('QA-352', 'Reboque canavieiro', 'Reboques', 'Transporte', 'Borracharia', 100),
]
BOXES = [('Lubrificação', 'Lubrificação'), ('Reboques', 'Principal'), ('Ar-condicionado', 'Ar-condicionado'),
         ('Veículos leves', 'Principal'), ('Caminhões', 'Principal'), ('Máquinas agrícolas 1', 'Principal'),
         ('Máquinas agrícolas 2', 'Principal'), ('Carretel irrigador', 'Principal'), ('Motobomba', 'Principal'),
         ('Colhedoras · fundo', 'Principal'), ('Colhedoras · frente', 'Principal'), ('Transbordo', 'Principal'),
         ('Caldeiraria', 'Caldeiraria'), ('Elétrica', 'Elétrica'), ('Borracharia', 'Borracharia'),
         ('Pintura', 'Pintura'), ('Motocicletas', 'Principal')]
PEOPLE = ['Carlos Souza', 'Ana Lima', 'Renata Dias', 'João Costa', 'Bianca Reis', 'Paulo Nunes', 'Marta Alves', 'Diego Rocha']

with store.db(True, actor='Teste') as db:
    conf, _ = store.config(db)
    res = conf['resources']
    teams = {'Mecânica': 'EQUIPE MECÂNICA', 'Elétrica': 'EQUIPE ELÉTRICA', 'Caldeiraria': 'EQUIPE CALDEIRARIA', 'Pintura': 'EQUIPE PINTURA'}
    res['teams'] = [dict(id=t, skills=[s], origin=s, capacity=4) for s, t in teams.items()]
    res['people'] = [dict(id=f'39{i:04d}', name=name.upper(), team=list(teams.values())[i % 4]) for i, name in enumerate(PEOPLE)]
    res['boxes'] = [dict(id=name, kind=kind, classes=[], capacity=1) for name, kind in BOXES]
    start = today() - timedelta(days=21)
    start -= timedelta(days=start.weekday())
    tasks, targets = [], {}
    for fleet, equipment, cls, group, box, pct in FLEETS:
        for stage, (sector, resource) in enumerate(SECTORS, 1):
            task = task_data(dict(fleet=fleet, stage=str(stage), equipment=equipment, group=group, sector=sector,
                                  resource=resource, backlog=20, duration=6, crew=1, earliest=str(start)) | {'class': cls})
            if stage > 1:
                task['deps'] = [f'{fleet}|{stage - 1}']
            tasks.append(task)
            targets[task['id']] = pct
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', (task['id'], fleet, str(stage), encode(task)))
    stages = [('Revisão Mecânica', 'Motor', 'Mecânica'), ('Sistema Elétrica', 'Elétrico', 'Elétrica'), ('Reparo da Caldeiraria', 'Chassi', 'Caldeiraria'),
              ('Pintura geral', 'Cabine', 'Pintura'), ('Lavagem técnica', 'Chassis', 'Lubrificação'), ('Inspeção geral', 'Equipamento', 'Mecânica'),
              ('Lubrificação final', 'Lubrificação', 'Lubrificação'), ('Teste e liberação', 'Equipamento', 'Mecânica')]
    for cls in sorted({fleet[2] for fleet in FLEETS}):  # estrutura de manutenção de cada classe, para as telas de Cadastros
        for number, (activity, system, sector) in enumerate(stages, 1):
            row = dict(cls=cls, stage=str(number), position=number, activity=activity, system=system, sector=sector,
                       deps=[str(number - 1)] if number > 1 else [], backlog=4.0 * number, days=0.5 * number, crew=2, effort=8.0 * number,
                       mandatory=number % 2 == 1, box='', box_mode='group' if number == 1 else 'none', preparation=number == 1)
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?)', (cls, str(number), encode(row)))
    plan = schedule(tasks, res, conf['calendar'], start, start + timedelta(days=120))
    db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
    db.execute('UPDATE settings SET data=?,revision=1', (encode(conf),))
    day = str(today() - timedelta(days=2))
    for fleet, _, _, _, box, pct in FLEETS:
        db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)', (fleet, 'admin', now(), box))
        remaining = pct * 4 / 100  # etapas inteiras concluídas e a próxima em andamento
        for stage in range(1, 5):
            key = f'{fleet}|{stage}'
            if remaining >= 1:
                save_actual(db, key, 0, dict(status='Encerrada', pct=100, actual_start=day + 'T07:30', actual_end=day + 'T10:30'), 'admin')
            elif remaining > 0:
                save_actual(db, key, 0, dict(status='Em andamento', pct=int(remaining * 100), actual_start=day + 'T13:00', actual_end='',
                                         block='Aguardando peça: válvula hidráulica' if fleet == 'QA-222' else ''), 'admin')
            remaining -= 1

store.user('admin', 'admin-pass-2026', 'administrador')
store.user('plano', 'plano-pass-2026', 'planejador')
store.user('tv', 'tv-pass-2026-xx', 'tv')
server = BoundedServer(('127.0.0.1', int(sys.argv[1])), Quiet)
server.login_lock, server.attempts = threading.Lock(), {}
server.public_origin = None
server.store, server.secure = store, False
server.planning = planning.SimulationWorker(store)
print('READY', flush=True)
server.serve_forever()
