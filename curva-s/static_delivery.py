"""Entrega dos arquivos públicos de static/ (nenhum dado de usuário passa por aqui).

Versão de build: um hash de todo o conteúdo de static/. Ao servir .html, .js e .css, toda referência a outro arquivo de static/
("/app.js", "/style.css?v=antigo", "/maity-logo.png") é reescrita para "/arquivo?v=<build>". Pedidos com o ?v= da build atual
recebem cache imutável de um ano; os demais (index.html, mobile-check, ícones montados em tempo de execução) são revalidados a
cada uso. Assim uma atualização troca todos os arquivos de uma vez — nunca JS novo com CSS antigo — e, entre atualizações, abrir o
PCM não gera nenhuma revalidação.
"""
from functools import lru_cache
import gzip
import hashlib
import os
from pathlib import Path
import re
import threading

from http_compression import accepts_gzip

IMMUTABLE = 'public, max-age=31536000, immutable'
REVALIDATE = 'no-cache'
REWRITE_SUFFIXES = ('.js', '.css', '.html')
# Caminhos entre aspas ou parênteses, absolutos ou relativos à raiz de static/: '/app.js', './util.js',
# "/style.css?v=123", url(/maity-logo.png). Todos viram a MESMA URL absoluta e versionada: o navegador identifica um módulo
# ES pela URL, e '/util.js?v=…' e '/util.js' seriam duas instâncias do mesmo módulo, com estado separado.
REFERENCE = re.compile(r'''(?<=['"(])\.?/([a-z0-9][a-z0-9_\-/]*\.(?:js|css|png|webp|xlsx))(?:\?v=[0-9A-Za-z]+)?(?=['")])''')

_build_lock = threading.Lock()
_build_cache = {}


def _signature(folder):
    files = []
    def visit(directory, prefix):
        with os.scandir(directory) as entries:
            for entry in entries:
                name = prefix + entry.name
                if entry.is_dir(follow_symlinks=False):
                    visit(entry.path, name + '/')
                elif entry.is_file():
                    stat = entry.stat()
                    files.append((name, stat.st_mtime_ns, stat.st_size))
    visit(folder, '')
    return tuple(sorted(files))


def build_id(folder):
    """Hash curto do conteúdo de static/; recalculado só quando um arquivo muda (data ou tamanho)."""
    folder = Path(folder)
    signature = _signature(folder)
    with _build_lock:
        cached = _build_cache.get(folder)
        if cached and cached[0] == signature:
            return cached[1]
        digest = hashlib.sha256()
        for name, _, _ in signature:
            digest.update(name.encode() + b'\0' + (folder / name).read_bytes() + b'\0')
        value = digest.hexdigest()[:12]
        _build_cache[folder] = (signature, value)
        return value


def rewrite(text, folder, build):
    folder = Path(folder)
    def versioned(match):
        name = match.group(1)
        return f'/{name}?v={build}' if (folder / name).is_file() else match.group(0)
    return REFERENCE.sub(versioned, text)


@lru_cache(maxsize=256)
def _asset(path, mtime, size, build):
    body = path.read_bytes()
    if build and path.suffix in REWRITE_SUFFIXES:
        body = rewrite(body.decode('utf-8'), path.parent, build).encode('utf-8')  # .html/.js/.css ficam na raiz de static/
    compressed = gzip.compress(body, compresslevel=5, mtime=0) if path.suffix in REWRITE_SUFFIXES and len(body) > 1024 else None
    return ((body, '"' + hashlib.sha256(body).hexdigest() + '"'),
            (compressed, '"' + hashlib.sha256(compressed).hexdigest() + '"') if compressed is not None else None)


def representation(path, accept='', build=''):
    stat = path.stat()
    body, compressed = _asset(path, stat.st_mtime_ns, stat.st_size, build)
    use_gzip = compressed is not None and accepts_gzip(accept)
    selected, tag = compressed if use_gzip else body
    return selected, 'gzip' if use_gzip else None, tag


def cache_control(query, build):
    """Imutável só quando o pedido traz exatamente a build atual."""
    return IMMUTABLE if build and query == f'v={build}' else REVALIDATE


@lru_cache(maxsize=8)
def diagnostic_manifest(folder, build):
    """Follow real local references, retaining missing imports in the diagnosis."""
    folder = Path(folder)
    seen = set()
    pending = ['app.js', 'boot.js', 'index.html']
    required_by = {}
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        target = folder / name
        if not target.is_file() or target.suffix not in REWRITE_SUFFIXES:
            continue
        for match in REFERENCE.finditer(target.read_text(encoding='utf-8')):
            referenced = match.group(1)
            if Path(referenced).suffix not in ('.js', '.css'):
                continue
            required_by.setdefault('/'+referenced, set()).add('/'+name)
            if referenced not in seen:
                pending.append(referenced)
    assets = ['/'+name for name in sorted(seen) if Path(name).suffix in ('.js', '.css')]
    return dict(build=build, assets=assets,
                required_by={key:sorted(value) for key,value in sorted(required_by.items())},
                missing=[path for path in assets if not (folder / path[1:]).is_file()],
                source='live_local_references')


def serve(handler, folder, url, policy):
    path = url.path
    if path == '/asset-manifest.json':
        return handler.send_data(diagnostic_manifest(str(folder), build_id(folder)))
    if path == '/manual-geral.html':
        filename = folder.parent / 'MANUAL_GERAL_PCM.html'
        if not filename.is_file():
            return handler.send_error(404)
        body = filename.read_bytes()
        handler.send_response(200)
        handler.send_header('Content-Type', 'text/html; charset=utf-8')
        handler.send_header('Content-Length', str(len(body)))
        handler.send_header('Cache-Control', REVALIDATE)
        handler.send_header('Content-Security-Policy', policy)
        handler.end_headers()
        handler.wfile.write(body)
        return
    names={'/mobile':'index.html','/mobile-check':'mobile-check.html','/ui-catalog.html':'ui-catalog.html','/':'index.html','/app.js':'app.js','/style.css':'style.css','/operation.css':'operation.css','/office.js':'office.js','/physical-chart.js':'physical-chart.js','/util.js':'util.js',
           '/office-icons.js':'office-icons.js','/three.js':'three.js','/maity-logo.png':'maity-logo.png',
           '/catalogo-cadastros.xlsx':'catalogo-cadastros.xlsx'}
    if path in names:
        filename=folder/names[path]
    elif re.fullmatch(r'/[a-z0-9-]+\.(?:js|css)',path):
        filename=folder/path[1:]
        if not filename.is_file():
            return handler.send_error(404)
    elif re.fullmatch(r'/office-icons/[0-9]{2}_[a-z0-9_]+\.webp',path):
        filename=folder/path[1:]
        if not filename.is_file():
            return handler.send_error(404)
    else:
        return handler.send_error(404)
    kind={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8',
          '.js':'application/javascript; charset=utf-8','.webp':'image/webp','.png':'image/png',
          '.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}[filename.suffix]
    build=build_id(folder)
    body,encoding,tag=representation(filename,handler.headers.get('Accept-Encoding',''),build)
    unchanged=tag in [value.strip() for value in handler.headers.get('If-None-Match','').split(',')]
    handler.send_response(304 if unchanged else 200)
    handler.send_header('ETag',tag)
    handler.send_header('Vary','Accept-Encoding')
    handler.send_header('Cache-Control',cache_control(url.query,build))
    handler.send_header('Content-Type',kind)
    if not unchanged:
        handler.send_header('Content-Length',str(len(body)))
        if encoding: handler.send_header('Content-Encoding',encoding)
    handler.send_header('Content-Security-Policy',policy)
    handler.send_header('X-Content-Type-Options','nosniff')
    handler.end_headers()
    if not unchanged: return handler.write_body(body)
    return
