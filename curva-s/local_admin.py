"""Administração local de contas (12.6): usada pelo PCM Server e pela linha de comando no computador servidor.

Quem tem acesso ao computador servidor e ao arquivo do banco já tem controle total dos dados; por isso criar o primeiro
administrador e redefinir a senha de um administrador são feitos aqui, localmente, e ficam registrados no histórico com
o ator "PCM Server (acesso local)". A interface web nunca oferece essas ações sem sessão.
"""
import account_lifecycle
from audit import record_event
from storage import PERMISSIONS, account_data, encode, find_account, login_collisions, write_account

ACTOR = 'PCM Server (acesso local)'


def accounts(store):
    with store.db() as db:
        status = account_lifecycle.setup_status(db)
        overview = account_lifecycle.overview(db)
        rows = [dict(name=row['name'], display=row['display'], role=row['role'], active=bool(row['active']),
                     **overview.get(row['name'], {}), setup=status)
                for row in db.execute('SELECT name,display,role,active FROM users ORDER BY role!="administrador", name')]
    return rows


def describe(row):
    state = 'ativa' if row['active'] else 'inativa'
    last = row.get('last_login') or 'nunca'
    return f"{row['name']:<28} {row['role']:<14} {state:<8} último acesso: {last}"


def status(store):
    """Resumo para a verificação pré-partida e para o painel: situação, administradores ativos e colisões de login."""
    with store.db() as db:
        return dict(setup=account_lifecycle.setup_status(db),
                    admins=[row[0] for row in db.execute("SELECT name FROM users WHERE role='administrador' AND active=1 ORDER BY name")],
                    collisions=login_collisions(db))


def set_admin(store, name, password, *, display=''):
    """Cria o administrador (se o login não existe) ou redefine a senha de um administrador existente e o reativa.

    Uma conta existente de outro perfil não é promovida aqui: isso é feito na Central de Administração, com sessão.
    Devolve também 10 códigos de recuperação novos.
    """
    with store.db(True, actor=ACTOR) as db:
        existing = find_account(db, name, 'name,role')
        if existing and existing['role'] != 'administrador':
            raise ValueError(f'A conta "{existing["name"]}" é do perfil {existing["role"]}. Escolha outro login para o administrador.')
        login = existing['name'] if existing else name
        account = account_data(login, password, 'administrador', PERMISSIONS['administrador'])
        write_account(db, account, '' if not existing else None, None if existing else '', display or None)
        db.execute('UPDATE users SET active=1 WHERE name=?', (account[0],))
        account_lifecycle.clear_temporary(db, account[0])
        record_event(db, 'Segurança de conta', account[0], 'Redefiniu senha localmente' if existing else 'Criou administrador localmente',
                     None, encode({'origem': 'computador servidor'}))
        codes = account_lifecycle.new_recovery_codes(db, account[0], ACTOR)
    return dict(name=account[0], created=not existing, codes=codes)


def recovery_codes(store, name):
    with store.db(True, actor=ACTOR) as db:
        existing = find_account(db, name, 'name')
        if not existing:
            raise ValueError('Conta não encontrada.')
        return account_lifecycle.new_recovery_codes(db, existing['name'], ACTOR)
