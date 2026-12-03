"""Compila os iniciadores do PCM (Windows, 64 bits) e atualiza SHA256SUMS. Precisa do Go instalado (go.dev/dl).

    python corporate_source/build.py            # compila e grava os .exe na pasta do projeto
    python corporate_source/build.py --check    # só confere se os .exe da pasta batem com o SHA256SUMS

Os binários entregues no pacote foram feitos com o Go 1.23.2 e as opções abaixo (`go version -m PCM_Server.exe` mostra isso).
Outra versão do Go gera binários diferentes byte a byte; depois de compilar, o SHA256SUMS é regravado e vale como o novo
registro do que foi entregue. O PCM_Diagnostico.exe é o mesmo programa do PCM_Server.exe: o nome do arquivo escolhe a tela.
"""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SUMS = ROOT / 'SHA256SUMS'
# (arquivo gerado, pacote, opções de `go build`)
BUILDS = [
    ('PCM_Server.exe', '.', ['-ldflags=-H windowsgui -s -w']),
    ('PCM_Parar.exe', './parar', ['-trimpath']),
    ('Iniciar_Homologacao_PCM.exe', './homologacao', ['-trimpath']),
]
COPIES = [('PCM_Server.exe', 'PCM_Diagnostico.exe')]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def listed():
    """{arquivo: hash} do SHA256SUMS."""
    found = {}
    for line in SUMS.read_text(encoding='utf-8').splitlines():
        if line.strip():
            value, name = line.split(maxsplit=1)
            found[name.lstrip('*').strip()] = value
    return found


def check():
    expected, problems = listed(), []
    for name, value in expected.items():
        path = ROOT / name
        if not path.is_file():
            problems.append(f'{name}: arquivo ausente')
        elif digest(path) != value:
            problems.append(f'{name}: o conteúdo não bate com o SHA256SUMS')
    for path in sorted(ROOT.glob('*.exe')):
        if path.name not in expected:
            problems.append(f'{path.name}: executável fora do SHA256SUMS')
    return problems


def build():
    go = shutil.which('go')
    if not go:
        sys.exit('Go não encontrado. Instale em https://go.dev/dl/ (o pacote entregue usa a versão 1.23.2).')
    env = dict(os.environ, GOOS='windows', GOARCH='amd64', CGO_ENABLED='0')
    print(subprocess.run([go, 'version'], capture_output=True, text=True).stdout.strip())
    for name, package, options in BUILDS:
        subprocess.run([go, 'build', *options, '-o', str(ROOT / name), package], cwd=HERE, env=env, check=True)
        print('gerado', name)
    for source, target in COPIES:
        shutil.copyfile(ROOT / source, ROOT / target)
    names = sorted([name for name, _, _ in BUILDS] + [target for _, target in COPIES])
    SUMS.write_text(''.join(f'{digest(ROOT / name)} *{name}\n' for name in names), encoding='utf-8')
    print('SHA256SUMS atualizado com', ', '.join(names))


if __name__ == '__main__':
    if '--check' in sys.argv[1:]:
        found = check()
        print('\n'.join(found) if found else 'Os executáveis batem com o SHA256SUMS.')
        sys.exit(1 if found else 0)
    build()
