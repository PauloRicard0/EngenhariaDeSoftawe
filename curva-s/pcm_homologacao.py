"""Iniciador exclusivo de homologação PCM 7.22.0. Sem envio de e-mail."""
import argparse
import getpass
import os
from pathlib import Path
import secrets
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent

def prepare(source, target, password=None):
    from storage import Store, readonly, verify_database, copy_database, SCHEMA_VERSION, password_hash
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target or not source.is_file() or target.exists():
        raise ValueError('Informe banco existente e destino novo e independente.')
    if not target.is_relative_to(ROOT / 'dados_homologacao'):
        raise ValueError('Destino fora da pasta de homologação.')
    if password is None:
        password = getpass.getpass('Senha exclusiva de homologação (mínimo 12 caracteres): ')
        if password != getpass.getpass('Confirme a senha: '):
            raise ValueError('Senhas diferentes.')
    if not 12 <= len(password) <= 256:
        raise ValueError('Senha deve ter entre 12 e 256 caracteres.')
    target.parent.mkdir(parents=True, exist_ok=True)
    with readonly(source) as db:
        verify_database(db)
        if db.execute('PRAGMA user_version').fetchone()[0] not in range(12, SCHEMA_VERSION + 1):
            raise ValueError('Versão do banco diferente da versão esperada. Solicite uma cópia compatível à TI.')
        copy_database(db, target, independent=True)
    try:
        from project_migration import migrate_staged
        migrate_staged(target)
        store = Store(target)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    with store.db(True, actor='Homologação - preparação') as db:
        db.execute('PRAGMA secure_delete=ON')
        db.execute('DELETE FROM session')
        db.execute('UPDATE users SET active=0, hash=?', (password_hash(secrets.token_urlsafe(48)),))
        db.execute('DELETE FROM mail_settings')
        db.execute('DELETE FROM mail_state')
        # 12.6: a cópia de teste não leva códigos de recuperação, TVs pareadas nem situação de senha da produção.
        for table in ('recovery_code', 'device_pairing', 'device', 'account_policy'):
            db.execute(f'DELETE FROM {table}')
        name = 'pcm-homologacao'
        while db.execute('SELECT 1 FROM users WHERE name=?', (name,)).fetchone():
            name = 'pcm-homologacao-' + secrets.token_hex(3)
        store.user(name, password, 'administrador', db=db)
    print('Usuário exclusivo de teste:', name, flush=True)
    print('Cópia criada:', target, flush=True)

def serve(db, bind, port, cert, key):
    import app
    import mailer
    db = Path(db).resolve()
    if not db.is_relative_to(ROOT / 'dados_homologacao') or not db.is_file():
        raise ValueError('Servidor de homologação só aceita banco existente de homologação.')
    os.environ.pop('PCM_SMTP_PASSWORD', None)
    def no_mail(*args, **kwargs):
        raise ValueError('Envio de e-mail desativado no ambiente de homologação.')
    def idle_mail(store, stop, interval=30):
        stop.wait()
    mailer.run_mail = idle_mail
    mailer.send_test = no_mail
    mailer.send_now = no_mail
    app.API.send_mail = no_mail
    app.main(['serve','--db',str(db),'--bind',bind,'--port',str(port),'--tls-cert',cert,'--tls-key',key,'--secure-cookie','--environment','homologacao'])

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='action', required=True)
    a = sub.add_parser('prepare'); a.add_argument('source'); a.add_argument('target')
    a = sub.add_parser('serve'); a.add_argument('db'); a.add_argument('bind'); a.add_argument('port', type=int); a.add_argument('cert'); a.add_argument('key')
    args = vars(p.parse_args()); action = args.pop('action')
    try:
        (prepare if action == 'prepare' else serve)(**args)
    except (ValueError, OSError, sqlite3.Error) as error:
        print('ERRO:', error, file=sys.stderr); sys.exit(1)
