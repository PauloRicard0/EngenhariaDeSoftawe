"""Ícones próprios da oficina: imagens enviadas pelo administrador para usar no lugar dos ícones do catálogo.

Ficam numa tabela própria (não no cadastro geral, que vai para todas as telas a cada atualização) e são servidos por
`GET /api/office-asset?id=…` só para quem tem sessão. Só PNG, JPEG e WebP (conferidos pelos bytes, não pela extensão);
SVG não é aceito porque pode carregar script. Ao excluir um ícone em uso, as classes e frotas que o usavam voltam ao
automático na mesma transação.
"""
import base64
import re
import secrets

SCHEMA = '''
CREATE TABLE IF NOT EXISTS office_asset (
 id TEXT PRIMARY KEY, label TEXT NOT NULL, mime TEXT NOT NULL, data BLOB NOT NULL, stamp TEXT NOT NULL, author TEXT NOT NULL
);
'''
MAX_BYTES = 300 * 1024
MAX_ASSETS = 60
ID = re.compile(r'u-[a-z0-9]{10}')


def ensure(db):
    db.executescript(SCHEMA)


def mime_of(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    raise ValueError('Envie uma imagem PNG, JPEG ou WebP.')


def label_of(value):
    text = ' '.join(str(value or '').split())
    if not text or len(text) > 40 or any(ord(char) < 32 for char in text):
        raise ValueError('Informe um nome de até 40 caracteres para o ícone.')
    return text


def decode(value):
    if not isinstance(value, str) or len(value) > MAX_BYTES * 2:
        raise ValueError('A imagem deve ter até 300 KB.')
    if value.startswith('data:'):
        value = value.split(',', 1)[-1]
    try:
        data = base64.b64decode(value, validate=True)
    except ValueError:
        raise ValueError('Imagem inválida.') from None
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError('A imagem deve ter até 300 KB.')
    return data, mime_of(data)


def listing(db):
    return [[row[0], row[1]] for row in db.execute('SELECT id,label FROM office_asset ORDER BY label COLLATE NOCASE')]


def known(db):
    return {row[0] for row in db.execute('SELECT id FROM office_asset')}


def read(db, ident):
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        return None
    return db.execute('SELECT mime,data FROM office_asset WHERE id=?', (ident,)).fetchone()


def change(db, payload, author, stamp):
    """upload, rename, replace ou delete. Devolve o resultado e as referências retiradas (para o delete)."""
    action = payload.get('action')
    if action == 'upload':
        if db.execute('SELECT COUNT(*) FROM office_asset').fetchone()[0] >= MAX_ASSETS:
            raise ValueError(f'Limite de {MAX_ASSETS} ícones próprios. Exclua algum antes de enviar outro.')
        data, mime = decode(payload.get('data'))
        ident = 'u-' + secrets.token_hex(5)
        db.execute('INSERT INTO office_asset(id,label,mime,data,stamp,author) VALUES(?,?,?,?,?,?)',
                   (ident, label_of(payload.get('label')), mime, data, stamp, author))
        return {'id': ident}
    ident = payload.get('id')
    if not isinstance(ident, str) or not ID.fullmatch(ident) or not db.execute('SELECT 1 FROM office_asset WHERE id=?', (ident,)).fetchone():
        raise ValueError('Ícone não encontrado.')
    if action == 'rename':
        db.execute('UPDATE office_asset SET label=?,stamp=?,author=? WHERE id=?', (label_of(payload.get('label')), stamp, author, ident))
        return {'id': ident}
    if action == 'replace':
        data, mime = decode(payload.get('data'))
        db.execute('UPDATE office_asset SET mime=?,data=?,stamp=?,author=? WHERE id=?', (mime, data, stamp, author, ident))
        return {'id': ident}
    if action == 'delete':
        db.execute('DELETE FROM office_asset WHERE id=?', (ident,))
        return {'id': ident, 'deleted': True}
    raise ValueError('Operação de ícone inválida.')


def drop_references(config, ident):
    """Cadastro sem as referências a um ícone excluído (classes e frotas voltam ao automático)."""
    looks = dict(config.get('office_looks') or {'classes': {}})
    classes = {}
    for name, item in (looks.get('classes') or {}).items():
        item = {key: value for key, value in item.items() if not (key == 'icon' and value == ident)}
        if item:
            classes[name] = item
    looks['classes'] = classes
    equipment = [{key: value for key, value in row.items() if not (key == 'office_icon' and value == ident)}
                 for row in config.get('equipment', [])]
    boxes = [{key: value for key, value in row.items() if not (key == 'office_icon' and value == ident)}
             for row in config.get('resources', {}).get('boxes', [])]
    return {**config, 'office_looks': looks, 'equipment': equipment,
            'resources': {**config.get('resources', {}), 'boxes': boxes}}
