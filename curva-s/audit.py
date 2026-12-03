"""History of business changes, written in the same SQLite transaction."""
from uuid import uuid4

AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_event (
    id INTEGER PRIMARY KEY, operation TEXT NOT NULL, actor TEXT NOT NULL, stamp TEXT NOT NULL,
    entity TEXT NOT NULL, record_key TEXT NOT NULL, action TEXT NOT NULL,
    before_data TEXT, after_data TEXT
);
CREATE INDEX IF NOT EXISTS audit_entity_id ON audit_event(entity,id);
CREATE INDEX IF NOT EXISTS audit_entity_key_id ON audit_event(entity,record_key,id);
CREATE INDEX IF NOT EXISTS audit_actor_id ON audit_event(actor,id);
"""

# Each expression uses the trigger row alias. Sessions and credential hashes are excluded.
TABLES = {
    'routine_order': ('Ordem de manutenção de rotina', 'NEW.id', '{row}.data'),
    'fleet_readiness': ('Prontidão e liberação técnica', 'NEW.fleet', '{row}.data'),
    'settings': ('Safra, recursos e calendário', 'NEW.id', '{row}.data'),
    'maintenance_structure': ('Estrutura de manutenção', "NEW.class_name || ' · ' || NEW.stage", '{row}.data'),
    'activity': ('Atividade por frota', 'NEW.id', '{row}.data'),
    'baseline': ('Baseline', 'NEW.id', "json_object('versao',{row}.id,'aprovada_em',{row}.approved,'aprovada_por',{row}.author)"),
    'actual': ('Apontamento', 'NEW.id', '{row}.data'),
    'location': ('Movimento de box', 'NEW.fleet', "json_object('frota',{row}.fleet,'box',{row}.box,'movimento',{row}.id)"),
    'finance': ('Custos e materiais', 'NEW.activity', '{row}.data'),
    'cost_plan': ('Custo planejado', 'NEW.fleet', "json_object('frota',{row}.fleet,'planejado',{row}.amount)"),
    'cost_batch': ('Importação de custos', 'NEW.id', "json_object('lote',{row}.id,'tipo',{row}.kind,'dados',json({row}.data))"),
    'substitution': ('Troca de frota', 'NEW.planned_id', '{row}.data'),
    'replan_request': ('Pedido de replanejamento', 'NEW.fleet',
                       "json_object('pedido',{row}.id,'frota',{row}.fleet,'troca_com',{row}.partner,'situacao',{row}.status,'dados',json({row}.data))"),
    'commitment': ('Nova data prometida', 'NEW.activity',
                   "json_object('atividade',{row}.activity,'frota',{row}.fleet,'prometida_para',{row}.promised_end,'motivo',{row}.reason,'detalhe',{row}.note)"),
    'users': ('Conta de usuário', 'NEW.name', "json_object('usuario',{row}.name,'nome',NULLIF({row}.display,''),'perfil',{row}.role,'permissoes',json({row}.permissions),'frotas',json(NULLIF({row}.scope,'')),'acesso',json(NULLIF({row}.access,'')))"),
}

# Cadastros (settings) são um documento grande (dezenas de KB). Desde a 12.6 a auditoria da alteração guarda só as chaves
# de primeiro nível que mudaram, antes e depois; criação e exclusão continuam com o documento inteiro.
SETTINGS_DIFF_MARK = '/* pcm-12.6 diff */'


def _changed_keys(source, other):
    return (f"(SELECT json_group_object(o.key, CASE WHEN o.type IN ('object','array') THEN json(o.value) ELSE o.value END) "
            f"FROM json_each({source}.data) o WHERE json_extract({other}.data, '$.\"' || o.key || '\"') IS NOT o.value "
            f"OR json_type({other}.data, '$.\"' || o.key || '\"') IS NULL)")


def settings_update_trigger():
    return f"""
CREATE TRIGGER IF NOT EXISTS audit_settings_update
AFTER UPDATE ON settings WHEN OLD.data IS NOT NEW.data
BEGIN {SETTINGS_DIFF_MARK}
    INSERT INTO audit_event(operation,actor,stamp,entity,record_key,action,before_data,after_data)
    VALUES(audit_operation(),audit_actor(),audit_stamp(),'{TABLES['settings'][0]}',NEW.id,'Alterou',
           {_changed_keys('OLD','NEW')},{_changed_keys('NEW','OLD')});
END;
"""


def ensure_settings_diff(db):
    """Troca o gatilho antigo (documento inteiro) pelo de diferenças, em bancos já existentes, sem migração de esquema."""
    row = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='audit_settings_update'").fetchone()
    if row and SETTINGS_DIFF_MARK in (row[0] or ''):
        return False
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='settings'").fetchone():
        return False
    db.execute('DROP TRIGGER IF EXISTS audit_settings_update')
    db.execute(settings_update_trigger().strip())
    return True


def triggers():
    statements = []
    for table, (label, reference, payload) in TABLES.items():
        old, new = (payload.format(row=row) for row in ('OLD', 'NEW'))
        for event, action, before, after in (
            ('INSERT', 'Criou', 'NULL', new),
            ('UPDATE', 'Alterou', old, new),
            ('DELETE', 'Excluiu', old, 'NULL'),
        ):
            if table == 'settings' and event == 'UPDATE':
                statements.append(settings_update_trigger())
                continue
            key = reference.replace('NEW.', 'OLD.') if event == 'DELETE' else reference
            when = ''
            if event == 'UPDATE':
                when = f'WHEN {old} IS NOT {new}'
                if table == 'users':
                    when += ' OR OLD.hash IS NOT NEW.hash'
                    after = f"json_set({after},'$.senha_redefinida',OLD.hash IS NOT NEW.hash)"
            statements.append(f"""
CREATE TRIGGER IF NOT EXISTS audit_{table}_{event.lower()}
AFTER {event} ON {table} {when}
BEGIN
    INSERT INTO audit_event(operation,actor,stamp,entity,record_key,action,before_data,after_data)
    VALUES(audit_operation(),audit_actor(),audit_stamp(),'{label}',{key},'{action}',{before},{after});
END;
""")
    for action in ('UPDATE', 'DELETE'):
        statements.append(f"""
CREATE TRIGGER IF NOT EXISTS audit_history_no_{action.lower()}
BEFORE {action} ON audit_event
BEGIN SELECT RAISE(ABORT,'Histórico protegido'); END;
""")
    return ''.join(statements)

def attach(db, actor, stamp):
    operation = uuid4().hex
    db.create_function('audit_actor', 0, lambda: actor)
    db.create_function('audit_stamp', 0, lambda: stamp)
    db.create_function('audit_operation', 0, lambda: operation)

def record_event(db, entity, key, action, before, after=None):
    db.execute('INSERT INTO audit_event(operation,actor,stamp,entity,record_key,action,before_data,after_data) '
               'VALUES(audit_operation(),audit_actor(),audit_stamp(),?,?,?,?,?)',
               (entity,key,action,before,after))
