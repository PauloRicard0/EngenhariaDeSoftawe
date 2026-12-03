#!/usr/bin/env python3
"""Executor único dos testes do PCM Maity: um comando, um resultado.

    python tests/run_all.py                          # análise estática, testes Python e verificações Node (sem navegador)
    python tests/run_all.py --browser                # inclui as verificações em navegador (Chrome, `npm install` e Playwright)
    python tests/run_all.py --jobs 2                 # módulos Python em paralelo
    python tests/run_all.py --only python            # uma etapa: static | python | node | browser
    python tests/run_all.py -k planning              # só os arquivos com esse texto no nome
    python tests/run_all.py --at "2027-03-06 03:00"  # simula outro dia e hora (nenhum teste deve depender de "hoje")
    python tests/run_all.py --report docs/resultados/RESULTADOS_TESTES_V8.0.8.txt

Nada é aprovado em silêncio: o que não puder rodar (Node, ruff, navegador) aparece como PULADO, com o motivo, e vai para o
relatório. O código de saída é 0 somente se nenhuma verificação falhar.
"""
import argparse
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import release_fingerprint  # noqa: E402
TESTS = ROOT / 'tests'
STEPS = ('static', 'python', 'node', 'browser')
SKIP_FOLDERS = {'vendor', 'dados', '__pycache__', 'node_modules', 'corporate_source', 'iis', '.git', '.ruff_cache'}
# Recebem os dados pela entrada padrão e só fazem sentido chamados por um teste Python (tests/test_names.py).
NODE_HELPERS = {'check_names.mjs'}
# Verificações em Python que abrem o navegador (Playwright). Os arquivos qa_*.py são ferramentas de conferência manual.
BROWSER_PYTHON = ('check_restored_browser.py', 'check_cost_buttons_browser.py', 'check_reliability_browser.py', 'check_reliability_tv_browser.py', 'check_delivery_curve_browser.py', 'check_delivery_tv_deck.py', 'check_executive_tv_browser.py',
                  'check_tv_preferences_browser.py', 'check_tv_pagination_browser.py',
                  'check_header_responsive_browser.py', 'check_filters_responsive_browser.py',
                  'check_all_pages_responsive_browser.py', 'check_tv_all_boxes_browser.py',
                  'check_tv_adaptive_queue_browser.py', 'check_tv_grouped_admin_browser.py',
                  'check_service_stay_browser.py', 'check_tv_card_limits_browser.py', 'check_tv_separate_boxes_browser.py',
                  'check_layout_print_browser.py', 'check_agenda_compact_browser.py', 'check_routine_interaction_browser.py',
                  'check_reform_queue_browser.py', 'check_plant_queue_browser.py', 'check_shift_calendar_browser.py', 'check_agenda_drag_browser.py', 'check_outbox_db_browser.py',
                  'check_storytelling_browser.py', 'check_v143_quality_browser.py')
CHROME_NAMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome')
VENDORED_SCRIPTS = ('three', 'pptxgen-bundle')  # bibliotecas de terceiros em static/ (não são código do projeto)


@dataclass
class Result:
    step: str
    name: str
    status: str  # ok | FALHOU | TEMPO | PULADO
    seconds: float = 0.0
    detail: str = ''
    output: str = ''

    @property
    def failed(self):
        return self.status in ('FALHOU', 'TEMPO')


def skipped(step, name, reason):
    return Result(step, name, 'PULADO', detail=reason)


def run(argv, timeout, env=None, cwd=ROOT):
    """Roda um comando e devolve (código, saída, segundos); código None quando passa do tempo.

    A saída vai para um arquivo temporário, não para um pipe: um processo filho que sobra (um servidor de teste que a
    verificação não encerrou) herdaria o pipe e deixaria o executor esperando para sempre. No Linux/macOS o comando roda
    no próprio grupo de processos, encerrado ao final, o que também elimina esses servidores órfãos."""
    started = time.monotonic()
    group = hasattr(os, 'killpg')
    with tempfile.TemporaryFile() as sink:
        try:
            child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=sink, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=group)
        except OSError as error:
            return 127, str(error), time.monotonic() - started
        try:
            code = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if group:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
            if child.poll() is None:
                child.kill()
                child.wait()
        sink.seek(0)
        output = sink.read().decode('utf-8', 'replace')
    return code, output, time.monotonic() - started


def project_files(suffix):
    for path in sorted(ROOT.rglob('*' + suffix)):
        if not SKIP_FOLDERS & set(path.relative_to(ROOT).parts):
            yield path


def child_env(extra=None):
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    chrome = os.environ.get('CHROME_PATH') or next(filter(None, map(shutil.which, CHROME_NAMES)), None)
    if chrome:
        env.setdefault('CHROME_PATH', chrome)
    env.update(extra or {})
    return env


# ---------------------------------------------------------------- análise estática
def check_syntax():
    started = time.monotonic()
    files = list(project_files('.py'))
    broken = []
    for path in files:
        try:
            compile(path.read_text(encoding='utf-8'), str(path), 'exec', dont_inherit=True)
        except (SyntaxError, ValueError, UnicodeDecodeError) as error:
            broken.append(f'{path.relative_to(ROOT)}: {error}')
    return Result('static', 'sintaxe Python', 'FALHOU' if broken else 'ok', time.monotonic() - started,
                  f'{len(files)} arquivos', '\n'.join(broken))


def check_ruff():
    # Primeiro o ruff do mesmo Python que roda os testes (a versão fixada em requirements-dev.txt); só depois o que estiver no PATH.
    command = [sys.executable, '-m', 'ruff']
    probe = run(command + ['--version'], 30)
    if probe[0] != 0 and shutil.which('ruff'):
        command = [shutil.which('ruff')]
        probe = run(command + ['--version'], 30)
    if probe[0] != 0:
        return skipped('static', 'ruff (importações e nomes)', 'ruff não instalado: python -m pip install -r requirements-dev.txt')
    requirement = re.search(r'^ruff==([^\s#]+)', (ROOT / 'requirements-dev.txt').read_text(), re.M)
    if requirement and probe[1].strip().split()[:2] != ['ruff', requirement.group(1)]:
        return Result('static', 'ruff (versão)', 'FALHOU', detail='Instale a versão de requirements-dev.txt.')
    code, output, seconds = run(command + ['check', '--no-cache'], 120)
    return Result('static', 'ruff (importações e nomes)', 'ok' if code == 0 else 'FALHOU', seconds,
                  probe[1].strip(), '' if code == 0 else output)


def check_node_syntax():
    node = shutil.which('node')
    if not node:
        return skipped('static', 'node --check static/*.js', 'Node.js não encontrado')
    started = time.monotonic()
    failures, count = [], 0
    with tempfile.TemporaryDirectory() as folder:
        for path in sorted((ROOT / 'static').glob('*.js')):
            if path.stem.startswith(VENDORED_SCRIPTS):
                continue
            count += 1
            # Como módulo: é assim que o navegador carrega, e vale também para arquivos com import/export.
            copy = Path(folder) / (path.stem + '.mjs')
            copy.write_text(path.read_text(encoding='utf-8'), encoding='utf-8')
            code, output, _ = run([node, '--check', str(copy)], 60)
            if code != 0:
                failures.append(f'{path.name}: {output.strip()}')
    return Result('static', 'node --check static/*.js', 'FALHOU' if failures else 'ok', time.monotonic() - started,
                  f'{count} arquivos', '\n'.join(failures))


def check_go():
    name = 'go vet + go test (iniciadores)'
    go = shutil.which('go')
    code, version, _ = run([go, 'version'], 15) if go else (1, '', 0)
    if code or not version.startswith('go version go'):
        return skipped('static', name, 'Compilador Go não disponível (necessário para verificar os iniciadores)')
    folder = ROOT / 'corporate_source'
    started = time.monotonic()
    # Os iniciadores são programas do Windows: a análise é feita para ele, em qualquer sistema. O teste roda no sistema atual.
    windows = dict(child_env(), GOOS='windows', GOARCH='amd64', CGO_ENABLED='0')
    code, output, _ = run([go, 'vet', './...'], 300, windows, folder)
    if code == 0:
        code, output, _ = run([go, 'test', './homologacao/'], 300, child_env(), folder)
    return Result('static', name, 'ok' if code == 0 else 'FALHOU', time.monotonic() - started,
                  version.split()[2],
                  '' if code == 0 else output)


# ---------------------------------------------------------------- Python
def skipped_tests(results):
    """Testes que o unittest pulou (`skipped=N`), somados dos módulos Python: estão dentro da contagem de testes, mas não rodaram."""
    return sum(int(m.group(1)) for r in results if r.step == 'python' and (m := re.search(r'skipped=(\d+)', r.detail)))


def skipped_text(count):
    return f'{count} pulado' + ('s' if count != 1 else '') + ' pelo próprio teste' if count else ''


def python_job(path, at, timeout):
    argv = [sys.executable, str(TESTS / 'run_module.py'), path.stem] + (['--at', at] if at else [])
    code, output, seconds = run(argv, timeout, child_env())
    counted = re.search(r'^Ran (\d+) tests?', output, re.M)
    total = int(counted.group(1)) if counted else 0
    extra = re.search(r'^(?:OK|FAILED) \((.*)\)\s*$', output, re.M)
    detail = f'{total} testes' + (f' ({extra.group(1)})' if extra else '')
    if code is None:
        return Result('python', path.stem, 'TEMPO', seconds, f'passou de {timeout} s', output)
    return Result('python', path.stem, 'ok' if code == 0 else 'FALHOU', seconds, detail, '' if code == 0 else output)


# ---------------------------------------------------------------- Node e navegador
def node_checks():
    """(puros, de navegador): um arquivo que cita puppeteer abre o navegador."""
    pure, browser = [], []
    for path in sorted(TESTS.glob('check_*.mjs')):
        if path.name in NODE_HELPERS:
            continue
        (browser if 'puppeteer' in path.read_text(encoding='utf-8') else pure).append(path)
    return pure, browser


# "TimeoutError: ...", "Error [TypeError]: ...", "AssertionError [ERR_ASSERTION]: ...": a linha que diz o que deu errado.
ERROR_LINE = re.compile(r'^(?:Uncaught\s+)?(?:\w+\.)*\w*(?:Error|Exception)\b(?:\s*\[[^\]]*\])?:\s*\S')


def summary_line(output, failed):
    """Uma linha para a tabela: a mensagem de erro quando falhou (e não o "Node.js v22" que fecha a pilha); a última, quando passou."""
    lines = [line.strip() for line in output.strip().splitlines() if line.strip()]
    if failed:
        found = next((line for line in lines if ERROR_LINE.match(line)), None)
        if found:
            return found
        lines = [line for line in lines if not line.startswith('Node.js v')] or lines
    return lines[-1] if lines else ''


def command_job(step, path, argv, timeout, env=None):
    code, output, seconds = run(argv, timeout, env)
    if code is None:
        return Result(step, path.name, 'TEMPO', seconds, f'passou de {timeout} s', output)
    return Result(step, path.name, 'ok' if code == 0 else 'FALHOU', seconds, summary_line(output, code != 0)[:100],
                  '' if code == 0 else output)


def browser_prerequisites():
    """Motivo para pular as verificações de navegador, ou '' se dá para rodar."""
    if not (os.environ.get('CHROME_PATH') or any(map(shutil.which, CHROME_NAMES))):
        return 'Chrome/Chromium não encontrado (defina CHROME_PATH)'
    return ''


def build_jobs(args):
    wanted = set(args.only or STEPS)
    pool, serial, results = [], [], []
    match = (lambda path: args.k in path.name) if args.k else (lambda path: True)
    node = shutil.which('node')
    if 'static' in wanted and not args.k:
        serial += [check_syntax, check_ruff, check_node_syntax, check_go]
    if 'python' in wanted:
        pool += [(lambda path=path: python_job(path, args.at, args.timeout)) for path in sorted(TESTS.glob('test_*.py'))
                 if match(path)]
    pure, browser = node_checks()
    if 'node' in wanted:
        if node:
            serial += [(lambda path=path: command_job('node', path, [node, str(path)], 180, child_env()))
                       for path in pure if match(path)]
        elif not args.k:
            results.append(skipped('node', f'{len(pure)} verificações .mjs', 'Node.js não encontrado'))
    if 'browser' in wanted:
        why = browser_prerequisites()
        if not args.browser:
            why = why or 'não pedido: use --browser'
        scripts = [p for p in map(TESTS.joinpath, BROWSER_PYTHON) if match(p)]
        scripts_node = [p for p in browser if match(p)]
        if args.browser and not why:
            deps = os.environ.get('OFFICE_QA_DEPS')
            if scripts_node and not node:
                results.append(skipped('browser', f'{len(scripts_node)} verificações .mjs', 'Node.js não encontrado'))
            elif scripts_node and not ((ROOT / 'node_modules' / 'puppeteer-core').is_dir() or deps):
                results.append(skipped('browser', f'{len(scripts_node)} verificações .mjs', 'faltou: npm install'))
            else:
                serial += [(lambda path=path: command_job('browser', path, [node, str(path)], 300, child_env()))
                           for path in scripts_node]
            if scripts and not python_has('playwright'):
                results.append(skipped('browser', f'{len(scripts)} verificações Python', 'faltou: pip install playwright'))
            else:
                serial += [(lambda path=path: command_job('browser', path, [sys.executable, str(path)], 300, child_env()))
                           for path in scripts]
        elif not args.k:
            results.append(skipped('browser', f'{len(scripts_node) + len(scripts)} verificações de navegador', why))
    return pool, serial, results


def python_has(module):
    return subprocess.run([sys.executable, '-c', f'import {module}'], capture_output=True).returncode == 0


# ---------------------------------------------------------------- saída
def show(result, out=sys.stdout):
    mark = {'ok': 'ok      ', 'FALHOU': 'FALHOU  ', 'TEMPO': 'TEMPO   ', 'PULADO': 'pulado  '}[result.status]
    print(f'{mark}{result.step:8}{result.name:44}{result.detail:34}{result.seconds:6.1f} s', file=out, flush=True)
    if result.failed and result.output.strip():
        lines = result.output.rstrip().splitlines()
        print('\n'.join('    | ' + line for line in lines[-45:]), file=out, flush=True)


def release_version():
    try:
        return json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))['version']
    except (OSError, ValueError, KeyError):
        return '?'


def versions():
    node = shutil.which('node')
    text = subprocess.run([node, '--version'], capture_output=True, text=True).stdout.strip() if node else 'sem Node.js'
    return f'Python {platform.python_version()} · Node {text} · {platform.system()} {platform.release()}'


def write_report(path, results, at, seconds):
    lines = [f'PCM V{release_version()} — validação automática (tests/run_all.py)',
             f'{datetime.now():%Y-%m-%d %H:%M} · {versions()}' + (f' · relógio simulado em {at} UTC' if at else ''),
             f'Código: {release_fingerprint.fingerprint(ROOT)}']
    for step in STEPS:
        group = [r for r in results if r.step == step and r.status != 'PULADO']
        if not group:
            continue
        bad = [r for r in group if r.failed]
        total = sum(int(m.group(1)) for r in group if (m := re.match(r'(\d+) testes', r.detail)))
        idle = skipped_tests(group)
        what = (f'{total} testes' + (f' ({skipped_text(idle)})' if idle else '') + f' em {len(group)} módulos'
                if step == 'python' else f'{len(group)} verificações')
        lines.append(f'- {step}: {what}: ' + ('OK' if not bad else 'FALHOU em ' + ', '.join(r.name for r in bad)))
    pending = [r for r in results if r.status == 'PULADO']
    if pending:
        lines.append('Não executado nesta rodada:')
        lines += [f'- {r.step} · {r.name}: {r.detail}' for r in pending]
    lines.append(f'Duração: {seconds:.0f} s. Este relatório não substitui a homologação em Windows, IIS e com os usuários.')
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    parser = argparse.ArgumentParser(description='Executor único dos testes do PCM Maity.')
    parser.add_argument('--only', action='append', choices=STEPS, help='roda só esta etapa (pode repetir)')
    parser.add_argument('--browser', action='store_true', help='inclui as verificações em navegador')
    parser.add_argument('--jobs', type=int, default=1, help='módulos Python em paralelo (padrão 1)')
    parser.add_argument('--timeout', type=int, default=900, help='segundos por módulo Python (padrão 900)')
    parser.add_argument('--at', help='simula outro instante UTC (AAAA-MM-DD HH:MM[:SS]) para os testes Python')
    parser.add_argument('-k', help='só os arquivos de teste com este texto no nome')
    parser.add_argument('--report', help='grava o resumo neste arquivo de texto')
    args = parser.parse_args(argv)
    if args.only and 'browser' in args.only:
        args.browser = True

    started = time.monotonic()
    pool, serial, results = build_jobs(args)
    for result in results:
        show(result)
    print(f'PCM V{release_version()} · {versions()}' + (f' · relógio simulado em {args.at} UTC' if args.at else ''), flush=True)
    for job in serial:
        results.append(result := job())
        show(result)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as workers:
        for future in as_completed([workers.submit(job) for job in pool]):
            results.append(result := future.result())
            show(result)

    seconds = time.monotonic() - started
    ran = [r for r in results if r.status != 'PULADO']
    failed = [r for r in results if r.failed]
    tests = sum(int(m.group(1)) for r in results if r.step == 'python' and (m := re.match(r'(\d+) testes', r.detail)))
    print('-' * 100)
    idle = skipped_tests(results)
    print(f'{len(ran) - len(failed)} de {len(ran)} verificações aprovadas ({tests} testes Python'
          + (f', {skipped_text(idle)}' if idle else '') + '), '
          f'{sum(r.status == "PULADO" for r in results)} puladas, {len(failed)} com falha, em {seconds:.0f} s.')
    for r in (r for r in results if r.status == 'PULADO'):
        print(f'  pulado: {r.step} · {r.name} — {r.detail}')
    for r in failed:
        print(f'  FALHOU: {r.step} · {r.name} — {r.detail}')
    if args.report:
        write_report(args.report, results, args.at, seconds)
        print(f'Resumo gravado em {args.report}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
