#!/usr/bin/env python3
"""Monta o ZIP da release do PCM a partir desta pasta e confere o que não pode faltar nem sobrar.

    python tools/empacotar_release.py                          # confere e grava dist/PCM-Maity-V<versão>.zip (+ .sha256)
    python tools/empacotar_release.py --check                  # só confere; não grava nada
    python tools/empacotar_release.py --nome Historico-Frota   # dist/PCM-Maity-V<versão>-Historico-Frota.zip
    python tools/empacotar_release.py --saida D:\\entregas      # outra pasta de saída

Recusa empacotar (e diz o motivo de cada recusa) quando:
  - release.json é inválido pelas regras da Central de atualizações (versão, protocolo, esquema do SQLite);
  - CHANGELOG.md não tem a seção "## <versão> — ...";
  - docs/resultados/RESULTADOS_TESTES_V<versão>.txt não existe, está vazio, não é desta versão ou registra falha;
  - um .exe da pasta não bate com o SHA256SUMS (ou não está nele): o executável entregue tem de ser o que foi registrado;
  - a pasta tem links simbólicos.

Fica de fora do ZIP o que é de cada instalação ou foi gerado: bancos SQLite, certificados e chaves, a pasta dados (menos o
LEIA-ME.txt), logs e backups, __pycache__, node_modules, .ruff_cache, .git e dist. As regras da Central de atualizações
(`update_center.EXCLUDE`) valem aqui também, para o ZIP e o manifesto dela nunca divergirem.

O ZIP tem a pasta `curva-s/` na raiz (o formato que a Central de atualizações espera) e é reproduzível: mesmos arquivos, mesmos
bytes. Aviso (não bloqueia): o manual não citar a versão.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT))

import update_center  # as regras de exclusão são as da Central de atualizações
import release_fingerprint  # o relatório de testes precisa ser do código atual

TOP = 'curva-s'
# Além das regras da Central de atualizações: ferramentas de desenvolvimento e saída desta própria ferramenta.
EXTRA_EXCLUDED = {'node_modules', '.ruff_cache', 'dist', '.pytest_cache', '.mypy_cache'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.sqlite3', '.sqlite', '.db', '.pem', '.pfx', '.key', '.sqlite3-wal', '.sqlite3-shm'}
KEEP = {'dados/LEIA-ME.txt'}  # a pasta dados vai vazia, só com o aviso que o instalador espera


class Recusa(Exception):
    """A release não está pronta; a mensagem diz o que falta."""


def excluded(relative):
    """Este caminho (relativo à raiz) fica fora do ZIP?"""
    if relative.as_posix() in KEEP:
        return False
    parts = {part.casefold() for part in relative.parts}
    if parts & {name.casefold() for name in update_center.EXCLUDE | EXTRA_EXCLUDED}:
        return True
    return relative.suffix.casefold() in EXCLUDED_SUFFIXES


def package_files(root):
    """{caminho relativo, com "/": arquivo no disco}, em ordem estável. Recusa links simbólicos."""
    root = Path(root)
    found, links = {}, []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if excluded(relative):
            continue
        if path.is_symlink():
            links.append(relative.as_posix())
        elif path.is_file():
            found[relative.as_posix()] = path
    if links:
        raise Recusa('Links simbólicos não entram no pacote: ' + ', '.join(links))
    return found


def checksums(root):
    """{arquivo: sha256} do SHA256SUMS (formato do sha256sum: hash, espaço, [*]nome)."""
    listed = {}
    sums = Path(root) / 'SHA256SUMS'
    if not sums.is_file():
        return listed
    for line in sums.read_text(encoding='utf-8').splitlines():
        if line.strip():
            value, name = line.split(maxsplit=1)
            listed[name.lstrip('*').strip()] = value.lower()
    return listed


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def problems(root):
    """(recusas, avisos) da pasta. Vazio em recusas = pronta para empacotar."""
    root = Path(root)
    refusals, warnings = [], []
    try:
        version = update_center.release(root)['version']
    except (ValueError, OSError, KeyError) as error:
        return [f'release.json: {error}'], warnings

    manifest = json.loads((root / 'release.json').read_text(encoding='utf-8'))
    commercial = manifest.get('commercial_version')
    if commercial:
        readme = root / 'README.md'
        expected = f'Versão {version} (comercial {commercial})'
        if not readme.is_file() or expected not in readme.read_text(encoding='utf-8'):
            refusals.append('Atualize a versão técnica e comercial no README.md.')
        version_file = root / 'VERSION'
        if not version_file.exists() or version_file.read_text().strip() != commercial:
            refusals.append('VERSION diverge da versão comercial.')

    changelog = root / 'CHANGELOG.md'
    if not changelog.is_file() or not re.search(rf'^## {re.escape(version)} — ', changelog.read_text(encoding='utf-8'), re.M):
        refusals.append(f'CHANGELOG.md não tem a seção "## {version} — ...".')

    results = root / 'docs' / 'resultados' / f'RESULTADOS_TESTES_V{version}.txt'
    if not results.is_file() or not results.read_text(encoding='utf-8').strip():
        refusals.append(f'Falta o arquivo de resultados dos testes: {results.relative_to(root).as_posix()}. '
                        'Gere com: python tests/run_all.py --report <arquivo>')
    else:
        text = results.read_text(encoding='utf-8')
        if f'V{version}' not in text.splitlines()[0]:
            refusals.append(f'{results.name} não é desta versão (a primeira linha deveria citar V{version}).')
        if re.search(r'^- \w+: .*FALHOU em ', text, re.M):
            refusals.append(f'{results.name} registra verificações com falha; corrija e rode de novo antes de empacotar.')
        for step in ('static', 'python', 'node'):
            if not re.search(rf'^- {step}: .*: OK$', text, re.M):
                refusals.append(f'{results.name} não registra a etapa "{step}" aprovada; rode a suíte completa (sem --only).')
        if manifest.get('channel') in ('producao','production','stable','estavel','oficial') and not re.search(r'^- browser: .*: OK$', text, re.M):
            refusals.append('Release oficial exige verificações de navegador aprovadas (tests/run_all.py --browser).')
        recorded = re.search(r'^Código: ([0-9a-f]+)$', text, re.M)
        current = release_fingerprint.fingerprint(root)
        if not recorded:
            refusals.append(f'{results.name} não traz a impressão digital do código; gere de novo com tests/run_all.py --report.')
        elif recorded.group(1) != current:
            refusals.append(f'{results.name} foi gerado para outro código ({recorded.group(1)}; atual {current}). '
                            'O código mudou depois dos testes: rode a suíte de novo.')

    listed = checksums(root)
    executables = sorted(path.name for path in root.glob('*.exe'))
    for name in executables:
        if name not in listed:
            refusals.append(f'{name} não está no SHA256SUMS. Compile com corporate_source/build.py ou registre o hash.')
        elif digest(root / name) != listed[name]:
            refusals.append(f'{name} não bate com o SHA256SUMS: o executável mudou sem o registro ser atualizado.')
    for name in sorted(set(listed) - set(executables)):
        refusals.append(f'SHA256SUMS cita {name}, que não existe na pasta.')

    try:
        package_files(root)
    except Recusa as error:
        refusals.append(str(error))

    manual = root / 'MANUAL_GERAL_PCM.md'
    if not manual.is_file() or f'V{version}' not in manual.read_text(encoding='utf-8'):
        warnings.append(f'O MANUAL_GERAL_PCM.md não cita V{version}; confirme que não há nada novo a explicar para a TI.')
    return refusals, warnings


def build(root, output, label=''):
    """Grava o ZIP e o .sha256 ao lado; devolve (caminho do zip, sha256, quantidade de arquivos)."""
    root, output = Path(root), Path(output)
    version = json.loads((root / 'release.json').read_text(encoding='utf-8'))['version']
    files = {name: path for name, path in package_files(root).items()
             if not name.startswith('docs/resultados/') or name == f'docs/resultados/RESULTADOS_TESTES_V{version}.txt'}
    name = f'PCM-Maity-V{version}' + (f'-{label}' if label else '') + '.zip'
    output.mkdir(parents=True, exist_ok=True)
    target = output / name
    # Data fixa por pacote: a do arquivo mais novo. Mesma pasta, mesmos bytes.
    newest = max(path.stat().st_mtime for path in files.values())
    stamp = max(time.gmtime(newest)[:6], (1980, 1, 1, 0, 0, 0))
    temporary = target.with_suffix('.zip.parcial')
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative, path in files.items():
            info = zipfile.ZipInfo(f'{TOP}/{relative}', stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED, 9)
    with zipfile.ZipFile(temporary) as archive:
        if archive.testzip() is not None or sorted(archive.namelist()) != sorted(f'{TOP}/{r}' for r in files):
            temporary.unlink()
            raise Recusa('O ZIP gravado não confere com a lista de arquivos; nada foi entregue.')
    temporary.replace(target)
    value = digest(target)
    (output / (name + '.sha256')).write_text(f'{value} *{name}\n', encoding='utf-8')
    return target, value, len(files)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Monta o ZIP da release do PCM e confere se está pronta.')
    parser.add_argument('--check', action='store_true', help='só confere; não grava o ZIP')
    parser.add_argument('--nome', default='', help='sufixo do nome do arquivo, depois da versão')
    parser.add_argument('--saida', default='', help='pasta de saída (padrão: dist/ no projeto)')
    parser.add_argument('--raiz', default=str(PROJECT), help='pasta a empacotar (padrão: este projeto)')
    args = parser.parse_args(argv)
    root = Path(args.raiz).resolve()
    refusals, warnings = problems(root)
    for warning in warnings:
        print('aviso:', warning)
    if refusals:
        print('A release NÃO está pronta:')
        for refusal in refusals:
            print(' -', refusal)
        return 1
    version = update_center.release(root)['version']
    count = len(package_files(root))
    if args.check:
        print(f'Pronta: V{version}, {count} arquivos. Nada foi gravado (--check).')
        return 0
    target, value, count = build(root, args.saida or root / 'dist', args.nome)
    print(f'V{version}: {count} arquivos → {target} ({target.stat().st_size / 1024 / 1024:.1f} MiB)')
    print(f'sha256 {value}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
