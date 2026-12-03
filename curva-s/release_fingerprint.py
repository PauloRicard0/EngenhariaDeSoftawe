"""Impressão digital do código-fonte da release.

O relatório de testes (`tests/run_all.py --report`) grava este valor e o empacotador (`tools/empacotar_release.py`) o recalcula:
um relatório gerado antes de qualquer alteração em código, testes ou interface deixa de valer e a release é recusada.
"""
import hashlib
from pathlib import Path

SUFFIXES = {'.py', '.js', '.mjs', '.css', '.html', '.json', '.cmd', '.ps1', '.config', '.go'}
SKIP_DIRS = {'.git', '__pycache__', 'node_modules', '.ruff_cache', 'dist', 'dados', 'docs', 'logs', 'backups'}
SKIP_FILES = {'package-lock.json'}


def source_files(root):
    root = Path(root)
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if (path.is_file() and path.suffix.lower() in SUFFIXES and path.name not in SKIP_FILES
                and not SKIP_DIRS.intersection(relative.parts[:-1])):
            yield relative


def fingerprint(root):
    root = Path(root)
    digest = hashlib.sha256()
    for relative in source_files(root):
        digest.update(relative.as_posix().encode() + b'\0')
        # Normaliza fim de linha: o mesmo código extraído no Windows e no Linux tem a mesma impressão.
        digest.update((root / relative).read_bytes().replace(b'\r\n', b'\n') + b'\0')
    return digest.hexdigest()[:24]
