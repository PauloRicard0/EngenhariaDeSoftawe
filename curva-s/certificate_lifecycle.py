"""Lifecycle for PCM-generated local TLS only. Imported/IIS certificates are read-only."""
import datetime as dt
import hashlib
import ipaddress
import json
import re
import ssl
from pathlib import Path
from urllib.parse import urlsplit

UTC = dt.timezone.utc
DAYS = 365
RENEW_BEFORE = 30
CHECK_SECONDS = 86400


def policy(c):
    values={"tls_days":c.get("tls_days",DAYS),"tls_renew_before":c.get("tls_renew_before",RENEW_BEFORE),"tls_check_seconds":c.get("tls_check_seconds",CHECK_SECONDS)}
    if any(type(v) not in (int,float) for v in values.values()): raise ValueError('Política TLS: números inválidos.')
    d,r,i=values.values()
    if type(d) is not int or type(r) is not int or not 2<=d<=365 or not 1<=r<d or not 0<i<=86400: raise ValueError('Política TLS: validade 2–365 dias, antecedência menor que a validade, verificação até 86400 segundos.')
    if 'tls_check_seconds' in c and (type(i) is not int or i<60): raise ValueError('Intervalo TLS configurado: mínimo 60 segundos.')
    return values


def generated_base():
    import onedrive_support as od
    return od.local_database_default().resolve().parent.parent / 'certificados_teste'


def _fingerprint(cert):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(cert).read_text(encoding='ascii').split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----')).hexdigest()


def mark_generated(cert, key):
    """Marker stored alongside each generated pair, never on an imported pair."""
    cert, key = Path(cert), Path(key)
    marker = cert.parent / 'pcm-generated.json'
    with marker.open('x', encoding='utf-8') as f:
        json.dump({'version': 1, 'fingerprint': _fingerprint(cert)}, f)


def managed_pair(c):
    """Only explicitly PCM-generated test pairs in the dedicated local directory.
    Legacy V7.23.3 pairs can be adopted if they match its exact self-signed profile.
    Missing/corrupt pairs are not silently replaced.
    """
    if c.get('mode') != 'direct' or c.get('tls_managed') is False:
        return False
    try:
        import corporate_setup as setup
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa, padding
        from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
        cert, key = Path(c['tls_cert']).resolve(), Path(c['tls_key']).resolve()
        if not (cert.is_relative_to(generated_base()) and cert.parent == key.parent and cert.name=='cert.pem' and key.name=='key.pem' and re.fullmatch(r'cert-\d{8}-\d{6}-[0-9a-f]{8}',cert.parent.name) and not setup.synced_path(key)):
            return False
        obj=x509.load_pem_x509_certificate(cert.read_bytes())
        pub=obj.public_key()
        if obj.subject!=obj.issuer or not isinstance(pub,rsa.RSAPublicKey) or pub.key_size!=2048 or not isinstance(obj.signature_hash_algorithm,hashes.SHA256): return False
        pub.verify(obj.signature,obj.tbs_certificate_bytes,padding.PKCS1v15(),obj.signature_hash_algorithm)
        private=serialization.load_pem_private_key(key.read_bytes(),password=None)
        if not isinstance(private,rsa.RSAPrivateKey) or private.public_key().public_numbers()!=pub.public_numbers(): return False
        sans=list(obj.extensions.get_extension_for_class(x509.SubjectAlternativeName).value)
        if len(sans)!=1 or not isinstance(sans[0],x509.IPAddress) or not isinstance(sans[0].value,ipaddress.IPv4Address): return False
        cn=obj.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        if len(obj.subject)!=1 or len(cn)!=1 or cn[0].value!=str(sans[0].value): return False
        if obj.extensions.get_extension_for_class(x509.BasicConstraints).value.ca: return False
        if list(obj.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value)!=[ExtendedKeyUsageOID.SERVER_AUTH]: return False
        usage=obj.extensions.get_extension_for_class(x509.KeyUsage).value
        if not usage.digital_signature or not usage.key_encipherment or usage.key_cert_sign or usage.crl_sign: return False
        marker=cert.parent/'pcm-generated.json'
        if marker.exists():
            return json.loads(marker.read_text(encoding='utf-8')).get('fingerprint')==_fingerprint(cert)
        # V7.23.3 generated this precise profile, in this exact directory.
        return c.get('tls_managed') is not True and set(e.oid.dotted_string for e in obj.extensions)=={'2.5.29.17','2.5.29.19','2.5.29.37','2.5.29.15'}
    except Exception:
        return False


def certificate_info(c, now=None):
    if c.get('mode')=='iis': return {'status':'external','message':'Certificado administrado pelo IIS/TI; validade não consultada pelo PCM.'}
    if c.get('mode')!='direct' or not c.get('tls_cert'): return {'status':'unavailable','message':'TLS direto não configurado.'}
    now=now or dt.datetime.now(UTC)
    try:
        # CPython exposes the same certificate decoder used by ssl diagnostics.
        # No private key is read for the validity dates.
        decoded=ssl._ssl._test_decode_cert(str(c['tls_cert']))
        end=dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(decoded['notAfter']),UTC)
        start=dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(decoded['notBefore']),UTC)
        import math
        remaining=math.ceil((end-now).total_seconds()/86400)
        level=next((d for d in (1,7,15,30) if (end-now).total_seconds()<=d*86400),None)
        status='expired' if now>=end else 'not_yet_valid' if now<start else 'warning' if level is not None else 'valid'
        return {'status':status,'days_remaining':max(0,remaining),'expires_at':end.isoformat(),'valid_from':start.isoformat(),'warning_days':level,'managed':managed_pair(c),'fingerprint':_fingerprint(c['tls_cert'])}
    except Exception:
        return {'status':'unavailable','message':'Não foi possível ler a validade do certificado.'}


def needs_renewal(c, now=None):
    info=certificate_info(c,now)
    return info.get('managed') is True and (info.get('status')=='expired' or info.get('days_remaining',999)<=policy(c)['tls_renew_before'])


def prepare_rotation(c):
    """Create a new pair without changing config. Require the same authorized IP."""
    from Configurar_PCM_OneDrive import generate_tls, validate_tls
    import corporate_setup as setup
    if not managed_pair(c): raise ValueError('Certificado não gerenciado pelo PCM; solicite renovação à TI.')
    host=urlsplit(c['origin']).hostname
    addr=ipaddress.IPv4Address(host)
    if str(addr)!=c['bind'] or str(addr) not in setup.detect_ips() or not any(addr in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('IP mudou ou não está disponível; execute PCM_Rede_Local para confirmar a rede.')
    cert,key=generate_tls(generated_base(),str(addr),policy(c)['tls_days'])
    validate_tls(cert,key,str(addr))
    return {**c,'tls_cert':str(cert),'tls_key':str(key),'tls_managed':True}


def commit_rotation(config, old, new):
    """Atomic config update; refuse edits made since preparation."""
    from Configurar_PCM_OneDrive import save_config
    import corporate_setup as setup
    config=Path(config).resolve()
    raw=json.loads(config.read_text(encoding='utf-8-sig'))
    normalized=setup.normalize(raw,config.parent)
    for k in ('tls_cert','tls_key','db','origin','bind','port','mode','approved_by_it','tls_days','tls_renew_before','tls_check_seconds'):
        if normalized.get(k)!=old.get(k): raise ValueError('Configuração mudou durante a renovação; nenhuma substituição realizada.')
    raw.update(tls_cert=new['tls_cert'],tls_key=new['tls_key'],tls_managed=True)
    save_config(config.parent,raw,generated_base().parent)


def describe(info):
    if 'expires_at' not in info: return info.get('message','Validade indisponível.')
    label={'valid':'Válido','warning':'Vence em breve','expired':'Vencido','not_yet_valid':'Ainda não válido'}.get(info['status'],'Verificar')
    return f"{label} · {info['days_remaining']} dia(s) · vence {info['expires_at'][:10]} UTC · " + ('teste gerenciado pelo PCM' if info['managed'] else 'renovação pela TI')
