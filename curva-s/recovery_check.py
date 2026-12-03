"""Ensaio local de recuperação: só abre backup selecionado e migra cópia temporária."""
from pathlib import Path
import hashlib
import json
from tempfile import TemporaryDirectory
import storage
import agenda_storage
import project_migration as migration

TABLES=('settings','activity','baseline','actual','users','location','maintenance_structure','finance','cost_line','cost_plan')

def counts(path):
    with storage.readonly(path) as db:
        return {t:db.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in TABLES}

def content_hashes(path):
    """Compare exact business values, not only record counts. Exclude sessions and identity."""
    result={}
    with storage.readonly(path) as db:
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for name in (*TABLES,'fleet_readiness','commitment','audit_event','substitution','entry_reservation','cost_batch','routine_order','cost_center','cc_service','location_correction','financial_baseline','manual_cost_reconciliation','cost_line_meta','cost_line_history','cost_balance_observation','cost_observation_link','physical_fact','operational_receipt','reform_queue','reform_queue_receipt','work_order','work_order_batch','work_order_settings'):
            if name not in names: continue
            columns=len(db.execute(f'PRAGMA table_info("{name}")').fetchall())
            order=','.join(str(i) for i in range(1,columns+1))
            digest=hashlib.sha256()
            for row in db.execute(f'SELECT * FROM "{name}" ORDER BY {order}'):
                if name=="settings":
                    row=(row[0],json.dumps(agenda_storage.hydrate(db,json.loads(row[1])),sort_keys=True,ensure_ascii=False),row[2])
                digest.update(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
            result[name]=digest.hexdigest()
    return result


def check(source):
    source=Path(source).resolve()
    if not source.is_file(): raise ValueError('Selecione um arquivo de backup existente.')
    with migration.unpack(source) as (db,meta), TemporaryDirectory(prefix='pcm-ensaio-recuperacao-') as folder:
        identity,schema=migration.verify_restore_source(db)
        original_hash=migration.digest(source)
        before=counts(db)
        hashes=content_hashes(db)
        target=Path(folder)/'recuperacao.sqlite3'
        migration.snapshot(db,target)
        migration.migrate_staged(target)
        target_identity,target_schema=migration.verify_restore_source(target)
        after=counts(target)
        after_hashes=content_hashes(target)
        if any(after_hashes.get(k)!=v for k,v in hashes.items()):
            raise ValueError("Divergência no conteúdo de tabelas críticas após recuperação.")
        if identity!=target_identity or before!=after or target_schema!=storage.SCHEMA_VERSION:
            raise ValueError('Divergência na identidade, esquema ou quantidade de registros da cópia.')
        with storage.readonly(target) as conn:
            if conn.execute('SELECT count(*) FROM session').fetchone()[0]: raise ValueError('Sessões antigas na cópia.')
            violations=sum(1 for _ in conn.execute('PRAGMA foreign_key_check'))
        if migration.digest(source)!=original_hash: raise ValueError('O arquivo de origem mudou durante a conferência; repita com uma cópia estável.')
        return {'source':str(source),'source_date':meta.get('created_at','—'),'source_schema':schema,'target_schema':target_schema,'counts':after,'content_tables_verified':len(hashes),'foreign_key_violations':violations}
