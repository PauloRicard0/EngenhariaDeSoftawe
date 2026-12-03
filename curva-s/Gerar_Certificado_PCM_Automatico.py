"""Certificados HTTPS de homologação PCM, com instalação automática da dependência. Não altera firewall, banco ou confiança do Windows."""
import argparse
import datetime as dt
import ipaddress
import os
import socket
import ssl
import subprocess
import sys
import site
from pathlib import Path

def instalar_dependencia():
    """Instala somente a biblioteca necessária, no Python que executa o script."""
    if os.environ.get('PCM_CERT_PIP_REEXEC') == '1':
        sys.exit('ERRO: cryptography continua indisponível após a instalação. Verifique o Python e as permissões.')
    print('Biblioteca cryptography não encontrada. Instalando automaticamente...', flush=True)
    try:
        pip = subprocess.run([sys.executable, '-m', 'pip', '--version'],
                             capture_output=True, timeout=30)
        if pip.returncode != 0:
            print('Preparando o pip...', flush=True)
            subprocess.run([sys.executable, '-m', 'ensurepip', '--upgrade'],
                           check=True, timeout=120)
        cmd = [sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', 'cryptography']
        if sys.prefix == sys.base_prefix and site.ENABLE_USER_SITE:
            cmd.append('--user')
        subprocess.run(cmd, check=True, timeout=300)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        sys.exit(f'ERRO: não foi possível instalar a biblioteca automaticamente: {e}. '
                 'Confira a conexão, o pip e as permissões. Em rede corporativa, consulte a TI.')
    print('Instalação concluída. Reiniciando o script...', flush=True)
    env = os.environ.copy()
    env['PCM_CERT_PIP_REEXEC'] = '1'
    sys.exit(subprocess.call([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], env=env))


try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
except ImportError:
    if __name__ == '__main__':
        instalar_dependencia()
    else:
        raise


def detectar_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1', 9))  # Apenas consulta a rota local; não envia dados.
            return s.getsockname()[0]
    except OSError:
        return ''


def validar(cert_path, key_path, ip):
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    chave = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    fmt = serialization.PublicFormat.SubjectPublicKeyInfo
    enc = serialization.Encoding.DER
    if cert.public_key().public_bytes(enc, fmt) != chave.public_key().public_bytes(enc, fmt):
        raise ValueError('Certificado e chave não correspondem.')
    agora = dt.datetime.now(dt.timezone.utc)
    # Compatibilidade com versões anteriores da biblioteca.
    inicio = cert.not_valid_before_utc if hasattr(cert, 'not_valid_before_utc') else cert.not_valid_before.replace(tzinfo=dt.timezone.utc)
    fim = cert.not_valid_after_utc if hasattr(cert, 'not_valid_after_utc') else cert.not_valid_after.replace(tzinfo=dt.timezone.utc)
    if not inicio <= agora < fim:
        raise ValueError('Certificado fora do período de validade.')
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    if ip not in san.get_values_for_type(x509.IPAddress):
        raise ValueError('O IP informado não consta no SAN do certificado.')
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(str(cert_path), str(key_path))
    print('\nOK: chave correspondente, validade, IP no SAN e carregamento TLS.')
    print('Validade até:', fim.astimezone().isoformat(timespec='seconds'))
    print('Impressão digital SHA-256:', cert.fingerprint(hashes.SHA256()).hex(':').upper())
    print('Observação: não foi validada a confiança da cadeia no Windows ou navegador.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ip', help='IPv4 local do servidor')
    p.add_argument('--validar', nargs=2, metavar=('CERT', 'CHAVE'), help='Valida arquivos existentes sem alterá-los')
    p.add_argument('--pasta', type=Path, default=Path(os.environ.get('LOCALAPPDATA') or (Path.home()/'.local'/'share')) / 'PCM-Maity' / 'certificados_teste')
    args = p.parse_args()
    if args.ip:
        ip = ipaddress.IPv4Address(args.ip)
    else:
        sugestao = detectar_ip()
        ip = ipaddress.IPv4Address(input(f'IPv4 do servidor [{sugestao}]: ').strip() or sugestao)
    if ip.is_unspecified or ip.is_multicast or ip.is_loopback or ip.is_reserved:
        raise ValueError('Informe o IPv4 específico da rede local, não 0.0.0.0 ou localhost.')
    if args.validar:
        cert_path, key_path = map(Path, args.validar)
    else:
        print('Certificado autoassinado para homologação; não serve como autorização de produção.')
        agora = dt.datetime.now(dt.timezone.utc)
        chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, str(ip))])
        cert = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome)
                .public_key(chave.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(agora-dt.timedelta(minutes=5)).not_valid_after(agora+dt.timedelta(days=1))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True, data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
                .sign(chave, hashes.SHA256()))
        pasta = args.pasta.resolve() / agora.strftime('%Y%m%d-%H%M%S-%f')
        pasta.mkdir(parents=True, mode=0o700, exist_ok=False)
        cert_path, key_path = pasta/'cert.pem', pasta/'key.pem'
        with os.fdopen(os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
            f.write(chave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    validar(cert_path, key_path, ip)
    print('\nCertificado PEM:', cert_path.resolve())
    print('Chave privada PEM:', key_path.resolve())
    print('Endereço sugerido:', f'https://{ip}:8081')
    print('Guarde a chave em pasta local com acesso restrito. Não compartilhe nem sincronize.')
    print('Para produção, use certificado confiável fornecido pela TI.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, x509.ExtensionNotFound) as e:
        sys.exit(f'ERRO: {e}')
