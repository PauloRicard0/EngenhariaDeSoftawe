"""Local account-bound SMTP credentials outside portable project backups."""
import os
import re
import subprocess
import uuid
from pathlib import Path


class CredentialUnavailable(OSError):
    """The service account could not persist an SMTP credential."""


FERNET_PREFIX = 'pcm-fernet-v1:'


def can_store():
    return os.name=='nt' or bool(os.environ.get('PCM_SMTP_VAULT_KEY'))


def _cipher():
    key=os.environ.get('PCM_SMTP_VAULT_KEY')
    if not key:
        raise CredentialUnavailable('Configure PCM_SMTP_PASSWORD ou o cofre SMTP com PCM_SMTP_VAULT_KEY na conta do serviço.')
    try:
        from cryptography.fernet import Fernet
        return Fernet(key.encode('ascii'))
    except (ImportError,ValueError) as error:
        raise CredentialUnavailable('A chave PCM_SMTP_VAULT_KEY ou a biblioteca cryptography não está disponível para a conta do serviço.') from error


def vault():
    base = Path(os.environ['LOCALAPPDATA']) if os.name == 'nt' else Path.home() / '.local' / 'share'
    folder = base / 'PCM-Maity' / 'smtp-secrets'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


def windows_transform(value, decrypt=False):
    import base64
    prefix = "$ErrorActionPreference='Stop';$v=[Console]::In.ReadToEnd();"
    if decrypt:
        code = "$s=ConvertTo-SecureString $v;$p=[Net.NetworkCredential]::new('',$s).Password;[Console]::Write([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($p)))"
    else:
        value = base64.b64encode(value.encode()).decode()
        code = "$p=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($v));[Console]::Write((ConvertFrom-SecureString (ConvertTo-SecureString $p -AsPlainText -Force)))"
    proc = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',prefix+code],
                          input=value, capture_output=True, text=True, timeout=20)
    if proc.returncode:
        raise OSError('A conta do serviço não conseguiu acessar a credencial SMTP protegida.')
    return base64.b64decode(proc.stdout).decode() if decrypt else proc.stdout


def save(value):
    reference = uuid.uuid4().hex
    try:
        data = windows_transform(value) if os.name == 'nt' else FERNET_PREFIX+_cipher().encrypt(value.encode('utf-8')).decode('ascii')
        path = vault() / reference
        with os.fdopen(os.open(path, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600), 'w', encoding='utf-8') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except CredentialUnavailable:
        raise
    except (OSError, KeyError, subprocess.TimeoutExpired):
        raise CredentialUnavailable('A conta do servidor não conseguiu guardar a credencial SMTP. Solicite à TI a conferência da conta do serviço e tente novamente.') from None
    return reference


def read(reference):
    if not re.fullmatch('[a-f0-9]{32}', reference):
        raise ValueError('Referência SMTP inválida.')
    try:
        value = (vault() / reference).read_text(encoding='utf-8')
    except OSError:
        raise OSError('Cadastre a senha SMTP para a conta que executa o servidor neste computador.') from None
    if value.startswith(FERNET_PREFIX):
        cipher=_cipher()
        from cryptography.fernet import InvalidToken
        try:
            return cipher.decrypt(value[len(FERNET_PREFIX):].encode('ascii')).decode('utf-8')
        except (InvalidToken,UnicodeError) as error:
            raise CredentialUnavailable('A credencial SMTP não corresponde à chave do cofre da conta do serviço.') from error
    # Passwords already provisioned on an earlier release stay readable during migration.
    return windows_transform(value, True) if os.name == 'nt' else value


def remove(reference):
    if not isinstance(reference,str) or not re.fullmatch('[a-f0-9]{32}',reference):
        raise ValueError('Referência SMTP inválida.')
    (vault()/reference).unlink(missing_ok=True)
