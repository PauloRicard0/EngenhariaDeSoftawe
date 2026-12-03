"""Executar com PYTHONPATH incluindo a raiz do projeto e a pasta tests."""
from datetime import datetime
from pathlib import Path
from test_routine_maintenance import Routine
from box_release import OFFICE_TZ
from motor import schedule, annual_calendar
from catalog_validation import task_data
from datetime import date
import planning
import recovery_check

fixture = Routine()
fixture.setUp()
try:
    row = task_data(dict(fleet='C', stage='1', equipment='Trator C', group='Máquinas',
                         sector='Mecânica', backlog=4, duration=4, crew=1, **{'class':'Trator'}))
    plan = schedule([row], fixture.config['resources'], annual_calendar(),
                    date(2027, 1, 4), date(2027, 1, 15))
    assert len(plan['rows']) == 1 and not plan['errors']
    with fixture.store.db(True, actor='PCM') as db:
        planning.add_plan_version(db, plan, 'PCM', '2026-11-20T08:00:00')
    before = recovery_check.content_hashes(fixture.path)
    order = fixture.action(fixture.save(fixture.payload()), 'start')
    order = fixture.action(order, 'progress', pct=50)
    order = fixture.action(order, 'suspend', reason='Material', remove_box=True)
    order = fixture.action(order, 'rebook_balance', start='2026-12-02T07:30', end='2026-12-02T09:30')
    fixture.clock = datetime(2026, 12, 2, 8, tzinfo=OFFICE_TZ)
    order = fixture.action(order, 'resume', confirmed_entry=True)
    after = recovery_check.content_hashes(fixture.path)
    assert before['baseline'] == after['baseline']
    assert before['routine_order'] != after['routine_order']
    backup = Path(fixture.tmp.name) / 'backup.sqlite3'
    fixture.store.backup(backup)
    result = recovery_check.check(backup)
    assert result['counts']['baseline'] == 1 and result['foreign_key_violations'] == 0
    print('Baseline idêntica após início, avanço, suspensão, reprogramação e retomada.')
    print('Backup conferido:', result['content_tables_verified'], 'tabelas,',
          result['foreign_key_violations'], 'violações de chave estrangeira.')
finally:
    fixture.doCleanups()
