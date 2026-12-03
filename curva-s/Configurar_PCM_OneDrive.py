# -*- coding: utf-8 -*-
"""PCM Maity V7.23.2: prepara banco local e TLS, mantendo projeto no OneDrive.
Execute na pasta curva-s, com todas as instancias do PCM encerradas.
Nao inicia servidor, nao altera firewall, nao instala certificados confiaveis.
"""
import argparse
import datetime as dt
import importlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
import site
import socket
import ssl
import subprocess
import sys
import uuid
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / 'corporate.json'


def prompt(label, default=''):
    suffix = f' [{default}]' if default else ''
    return input(f'{label}{suffix}: ').strip().strip('"') or str(default)


def yes(label):
    return input(label + ' [digite SIM para confirmar]: ').strip().upper() == 'SIM'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def path_from(text, root=ROOT):
    require(bool(str(text).strip()), 'Caminho vazio.')
    p = Path(os.path.expandvars(str(text))).expanduser()
    return (p if p.is_absolute() else root / p).resolve()


def load_raw(root):
    import corporate_setup as setup
    c = setup.defaults(root)
    config = root / 'corporate.json'
    if config.exists():
        raw = json.loads(config.read_text(encoding='utf-8-sig'))
        require(isinstance(raw, dict), 'corporate.json invalido.')
        c.update(raw)
    return c


def require_local(p):
    import corporate_setup as setup
    require(not setup.synced_path(p), f'O caminho deve estar fora do OneDrive: {p}')
    if os.name == 'nt':
        import ctypes
        require(ctypes.windll.kernel32.GetDriveTypeW(p.anchor) == 3,
                f'O destino precisa estar em disco local fixo: {p}')


def verify_db(path):
    import storage
    require(path.is_file(), f'Banco inexistente: {path}')
    with storage.readonly(path) as conn:
        storage.verify_database(conn)
        require(conn.execute('PRAGMA user_version').fetchone()[0] == storage.SCHEMA_VERSION,
                'Esquema do banco incompatível. Use Gerenciador de instalação > Iniciar projeto a partir de backup para migrar uma cópia.')
        ident = conn.execute('SELECT value FROM database_identity WHERE id=1').fetchone()
        require(ident and ident[0], 'Banco sem identidade valida.')
        return ident[0]


def prepare_db(source, destination, *, stopped=False):
    import onedrive_support as od
    require(stopped, 'Encerre todas as instancias antes de preparar o banco.')
    source, destination = Path(source).resolve(), Path(destination).resolve()
    ident = verify_db(source)
    require_local(destination)
    require(not destination.exists(), 'Banco local ja existe. Nao sera sobrescrito.')
    od.prepare_local_database(source, destination, stopped=True)
    require(verify_db(destination) == ident, 'Identidade do banco local divergente.')
    return destination


def check_port(ip, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if os.name == 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((ip, port))


def install_crypto():
    try:
        import cryptography  # noqa
        return
    except ImportError:
        print('Instalando cryptography no Python atual...')
    try:
        result = subprocess.run([sys.executable, '-m', 'pip', '--version'],
                                capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if result.returncode:
            subprocess.run([sys.executable, '-m', 'ensurepip', '--upgrade'], check=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        cmd = [sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', 'cryptography']
        if sys.prefix == sys.base_prefix and site.ENABLE_USER_SITE:
            cmd.append('--user')
        subprocess.run(cmd, check=True, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if site.ENABLE_USER_SITE:
            site.addsitedir(site.getusersitepackages())
        importlib.invalidate_caches()
        import cryptography  # noqa
    except (OSError, ImportError, subprocess.SubprocessError) as exc:
        raise RuntimeError('Instalacao da biblioteca falhou; verifique internet e permissoes com a TI.') from exc


def validate_tls(cert, key, host):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.x509.oid import ExtendedKeyUsageOID
    require(cert.is_file() and key.is_file(), 'Certificado ou chave inexistente.')
    obj = x509.load_pem_x509_certificate(cert.read_bytes())
    private = serialization.load_pem_private_key(key.read_bytes(), password=None)
    fmt, enc = serialization.PublicFormat.SubjectPublicKeyInfo, serialization.Encoding.DER
    require(obj.public_key().public_bytes(enc, fmt) == private.public_key().public_bytes(enc, fmt),
            'Certificado e chave privada nao correspondem.')
    now = dt.datetime.now(dt.timezone.utc)
    start = obj.not_valid_before_utc if hasattr(obj, 'not_valid_before_utc') else obj.not_valid_before.replace(tzinfo=dt.timezone.utc)
    end = obj.not_valid_after_utc if hasattr(obj, 'not_valid_after_utc') else obj.not_valid_after.replace(tzinfo=dt.timezone.utc)
    require(start <= now < end, 'Certificado vencido ou ainda nao valido.')
    try:
        san = obj.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound as exc:
        raise ValueError('Certificado sem SAN (nome/IP do servidor).') from exc
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        addr = None
    if addr is not None:
        require(addr in san.get_values_for_type(x509.IPAddress), 'O IP da URL nao consta no certificado.')
    else:
        # Nomes exatos ou wildcard de um unico nivel.
        name = host.lower().rstrip('.')
        names = [v.lower().rstrip('.') for v in san.get_values_for_type(x509.DNSName)]
        require(any(name == n or (n.startswith('*.') and name.endswith(n[1:]) and name.count('.') == n.count('.')) for n in names),
                'O DNS da URL nao consta no certificado.')
    try:
        eku = obj.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        require(ExtendedKeyUsageOID.SERVER_AUTH in eku, 'Certificado nao autoriza autenticacao de servidor.')
    except x509.ExtensionNotFound:
        pass
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(cert), str(key))
    print('TLS: par PEM, validade e nome/IP verificados.')
    print('Validade ate:', end.astimezone().isoformat(timespec='seconds'))
    print('SHA-256 do certificado:', obj.fingerprint(hashes.SHA256()).hex(':').upper())
    if obj.issuer == obj.subject:
        print('ATENCAO: certificado aparentemente autoassinado; confianca TLS nao foi estabelecida.')
    return obj


def cert_dir(base):
    p = base / ('cert-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8])
    require_local(p)
    p.mkdir(mode=0o700, parents=True, exist_ok=False)
    return p


def write_private(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
        f.write(data)


def generate_tls(base, ip, days):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    require(1 <= days <= 365, 'Validade de teste entre 1 e 365 dias.')
    addr = ipaddress.IPv4Address(ip)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = dt.datetime.now(dt.timezone.utc)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, ip)])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=days))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(addr)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
                key_encipherment=True, data_encipherment=False, key_agreement=False,
                key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
            .sign(key, hashes.SHA256()))
    folder = cert_dir(base)
    cert_path, key_path = folder/'cert.pem', folder/'key.pem'
    try:
        write_private(key_path, key.private_bytes(serialization.Encoding.PEM,
                      serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        validate_tls(cert_path, key_path, ip)
        from certificate_lifecycle import mark_generated
        mark_generated(cert_path, key_path)
    except BaseException:
        shutil.rmtree(folder)
        raise
    return cert_path, key_path


def import_tls(base, cert, key, host):
    validate_tls(cert, key, host)
    folder = cert_dir(base)
    cp, kp = folder/'cert.pem', folder/'key.pem'
    try:
        write_private(kp, key.read_bytes())
        cp.write_bytes(cert.read_bytes())
        validate_tls(cp, kp, host)
    except BaseException:
        shutil.rmtree(folder)
        raise
    return cp, kp


def save_config(root, raw, local):
    target = root/'corporate.json'
    if target.exists():
        folder = local/'config_backups'
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = folder/('corporate-' + uuid.uuid4().hex + '.json')
        with backup.open('xb') as f:
            f.write(target.read_bytes())
        print('Configuracao anterior preservada:', backup)
    temp = target.with_name(target.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temp.open('x', encoding='utf-8') as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    if root.resolve() == (local/'config').resolve():
        recovery=local/'config_last_good.json'
        tmp=recovery.with_name(recovery.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            with tmp.open('x',encoding='utf-8') as f:
                json.dump(raw,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,recovery)
        finally: tmp.unlink(missing_ok=True)
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT, help='Pasta curva-s, se o script estiver em outra pasta')
    args = p.parse_args()
    root = args.root.resolve()
    require(sys.version_info >= (3,11), 'Python 3.11 ou superior necessario.')
    require(all((root / x).is_file() for x in ('app.py','storage.py','corporate_setup.py','corporate_server.py','onedrive_support.py')),
            'Coloque este script na pasta curva-s da V7.23.2.')
    sys.path.insert(0, str(root))
    import storage
    import corporate_setup as setup
    print('\nPCM MAITY | PREPARAR SERVIDOR LOCAL + ONEDRIVE\n')
    require(yes('Todas as instancias do PCM estao encerradas (inclusive outros computadores) e voce pode preparar a origem autorizada?'), 'Cancelado sem alterar a configuracao.')
    raw = load_raw(root)
    local = path_from(os.environ.get('LOCALAPPDATA') or str(Path.home()/'.local'/'share'), root)/'PCM-Maity'
    require_local(local)
    default_source = root/'dados'/'oficina.sqlite3'
    try:
        if raw.get('db') and path_from(raw['db'],root).is_file():
            default_source = path_from(raw['db'],root)
    except (OSError,ValueError):
        pass
    source = path_from(prompt('Banco de origem existente',default_source),root)
    identity = verify_db(source)
    print('Banco de origem: OK; esquema',storage.SCHEMA_VERSION)
    ips = setup.detect_ips()
    print('IPv4 encontrados:', ', '.join(ips) or '(nenhum)')
    suggestion = raw.get('bind') if raw.get('bind') in ips else (ips[0] if ips else '')
    ip = str(ipaddress.IPv4Address(prompt('IPv4 deste computador',suggestion)))
    addr = ipaddress.IPv4Address(ip)
    require(not(addr.is_loopback or addr.is_unspecified or addr.is_multicast or addr.is_link_local), 'Selecione o IPv4 da rede local autorizada.')
    port = int(prompt('Porta',raw.get('port',8081)))
    require(1<=port<=65535, 'Porta invalida.')
    check_port(ip,port)
    print('Rede e porta: disponiveis neste momento.')
    default_dest = local/'dados'/'oficina.sqlite3'
    if setup.synced_path(source):
        dest = path_from(prompt('Banco local de destino',default_dest),root)
        require_local(dest)
        if dest.exists():
            require(verify_db(dest)==identity, 'Banco local existente tem identidade diferente. Nao sera substituido.')
            print('ATENCAO: o banco local pode ter apontamentos mais recentes ou mais antigos que a origem.')
            require(yes('Conferiu os dados e confirma que o banco LOCAL EXISTENTE e a unica fonte operacional correta?'), 'Cancelado. Nenhum banco sobrescrito.')
        else:
            require(yes(f'Criar uma copia consistente em {dest}, mantendo a origem intacta?'), 'Cancelado.')
            dest = prepare_db(source,dest,stopped=True)
            print('Banco local preparado. As sessoes copiadas foram encerradas; usuarios e identidade preservados.')
    else:
        require_local(source)
        dest = source
        print('Banco ja esta em disco local. Nenhuma nova copia sera criada.')
    require(yes('A partir de agora, somente o banco local selecionado sera usado; nao inicie o banco antigo no OneDrive. Confirma?'), 'Cancelado. Se uma copia foi criada, ela foi preservada.')
    # Keep a previously authorized OneDrive replica if usable, otherwise suggest a dedicated folder.
    default_replica = root.parent/'PCM_Backups'
    try:
        if raw.get('replica') and setup.synced_path(path_from(raw['replica'],root)) and path_from(raw['replica'],root).is_dir():
            default_replica = path_from(raw['replica'],root)
    except (OSError,ValueError):
        pass
    replica = path_from(prompt('Pasta de backups no OneDrive',default_replica),root)
    require(setup.synced_path(replica), 'Selecione uma pasta sincronizada do OneDrive para a replica de 30 minutos.')
    require(not replica.is_relative_to(dest.parent), 'Replica deve ficar fora da pasta de dados.')
    require(yes('A pasta de replica e autorizada e tem acesso restrito aos dados corporativos?'), 'Cancelado.')
    replica.mkdir(parents=True,exist_ok=True)
    # Do not automatically grant authorization or trust any certificate.
    print('\nCERTIFICADOS: G = gerar novo certificado de TESTE (30 dias); C = selecionar par PEM existente.')
    option = prompt('Escolha G ou C','G').upper()
    require(option in ('G','C'), 'Opcao invalida.')
    install_crypto()
    if option=='G':
        print('Certificado autoassinado apenas para homologacao; nao substitui certificado da TI.')
        days=int(prompt('Validade em dias',30))
        cert,key=generate_tls(local/'certificados_teste',ip,days)
        origin=f'https://{ip}:{port}'
        # A prior approval does not automatically cover a new certificate.
        approved=yes('A TI autorizou expressamente este novo certificado de teste e esta configuracao, inclusive a confianca TLS?')
    else:
        cert=path_from(prompt('Caminho do certificado PEM',raw.get('tls_cert','')),root)
        key=path_from(prompt('Caminho da chave privada PEM',raw.get('tls_key','')),root)
        origin=prompt('URL HTTPS real',f'https://{ip}:{port}')
        from deployment import https_origin
        origin=https_origin(origin)
        u=urlsplit(origin)
        require((u.port or 443)==port, 'Porta da URL diferente da porta escolhida.')
        if setup.synced_path(key):
            print('ATENCAO: chave privada encontrada no OneDrive. A copia local nao elimina a exposicao anterior.')
            print('Para producao, solicite a TI a substituicao/revogacao da chave; nao reutilize uma chave exposta.')
            raise ValueError('Selecione uma chave local protegida ou execute novamente e escolha G para teste.')
        require_local(key)
        validate_tls(cert,key,u.hostname)
        cert,key=import_tls(local/'certificados',cert,key,u.hostname)
        approved=yes('A TI autorizou formalmente esta configuracao de producao, certificado, rede e armazenamento?')
    raw.update(mode='direct',origin=origin,bind=ip,port=port,db=str(dest),
               tls_cert=str(cert),tls_key=str(key),replica=str(replica),approved_by_it=approved,tls_managed=(option=='G'))
    c=setup.normalize(raw,root)
    rows=setup.diagnostics(c,root)
    print('\nDIAGNOSTICO:')
    for name,state,msg in rows:
        print(f'{state} | {name}: {msg}')
    errors=[name for name,state,_ in rows if state=='ERRO' and name!='Autorização da TI']
    require(not errors,'Corrija os requisitos acima. corporate.json nao foi alterado.')
    require(yes('Salvar estes caminhos em corporate.json (sem iniciar servidor)?'), 'Cancelado. Arquivos locais preparados foram preservados.')
    config=save_config(root,c,local)
    print('\nConfiguracao gravada:',config)
    print('Banco local:',dest)
    print('Certificado:',cert)
    print('Chave privada:',key)
    print('Replica OneDrive:',replica)
    print('URL:',origin)
    print('A confianca TLS, firewall, ACL NTFS, criptografia e sincronizacao na nuvem nao foram alterados/verificados.')
    if not approved:
        print('Autorizacao de producao permanece FALSE. Use Iniciar_Homologacao_PCM.exe para testes com uma copia do banco.')
    else:
        print('Abra PCM_Server.exe, execute Diagnostico e valide a confianca TLS com a TI antes de iniciar.')
    print('Nenhum servidor foi iniciado. A origem nao foi sobrescrita.')


if __name__ == '__main__':
    from pcm_install import main as install_main
    install_main()
