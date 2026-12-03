#!/usr/bin/env python3
"""Reproduce the source inventory and architecture map without running PCM.

    python codigo/docs/auditoria-v1632/auditar_estrutura.py \
        --original ../audit_input_v1632

Requires Python 3.11+ and Node with its embedded Acorn parser exposed. Only the
two requested audit outputs are written. No application import, DB access,
network, browser or native launcher execution is performed.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
from zipfile import ZipFile
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
AUDIT_PREFIX = 'codigo/docs/auditoria-v1632/'
OUTPUTS = {AUDIT_PREFIX + name for name in ('MAPA_ARQUITETURA.md', 'METRICAS_E_DEPENDENCIAS.json')}
CACHE_DIRS = {'.git', '__pycache__', '.ruff_cache', '.pytest_cache', '.mypy_cache', 'node_modules', '.venv', 'venv'}
RUNTIME_DIRS = {'dados', 'dados_homologacao', 'backups', 'logs', 'tmp', 'temp'}
SOURCE_EXT = {'.py', '.js', '.mjs', '.cjs', '.css', '.html', '.go', '.ps1', '.cmd'}
TEXT_EXT = SOURCE_EXT | {'.md', '.txt', '.json', '.yml', '.yaml', '.toml', '.xml', '.svg', '.csv', '.patch', '.mod', '.sum'}
THIRD_PARTY_FILES = {'codigo/static/three.js', 'codigo/static/pptxgen-bundle.js',
                     'codigo/LICENSE-three.txt', 'codigo/LICENSE-pptxgenjs.txt', 'codigo/LICENSE-jszip.txt'}


def text(path):
    return path.read_text(encoding='utf-8-sig')


def excluded(path):
    if CACHE_DIRS & set(path.parts):
        return 'cache_or_git_or_installed_dependencies'
    if RUNTIME_DIRS & set(path.parts):
        return 'runtime_data_or_temporary_folder'
    if re.search(r'\.(?:sqlite3?|db)(?:-(?:wal|shm|journal))?$', path.name, re.I):
        return 'database_or_database_journal'
    if path.suffix in {'.pyc', '.pyo', '.tmp', '.temp', '.bak'}:
        return 'cache_or_temporary_file'
    if path.as_posix() in OUTPUTS:
        return 'this_report_output_self_reference'
    return None


def third_party(path):
    return path.startswith(('codigo/qrcode/', 'codigo/vendor/')) or path in THIRD_PARTY_FILES


def roles(path):
    parts = Path(path).parts
    result = []
    if 'tests' in parts or path.endswith('_test.go'):
        result.append('tests_and_test_tools')
    if 'docs' in parts or Path(path).suffix == '.md' or path.startswith(('validacao/', 'validacao_v')) or Path(path).name.startswith(('LEIA', 'MANUAL', 'LICENSE')):
        result.append('documentation_and_validation_evidence')
    if third_party(path):
        result.append('third_party')
    if path.startswith(AUDIT_PREFIX):
        result.append('audit_annex')
    return result


def family(path):
    parts = Path(path).parts
    if len(parts) == 1:
        return '[raiz do pacote]'
    if parts[0] != 'codigo':
        return parts[0] + '/'
    return 'codigo/[módulos e arquivos da raiz]' if len(parts) == 2 else '/'.join(parts[:2]) + '/'


def inventory(root):
    files, omitted = [], Counter()
    for folder, dirs, names in os.walk(root):
        dirs.sort()
        keep = []
        for name in dirs:
            rel = (Path(folder) / name).relative_to(root)
            reason = excluded(rel)
            if reason:
                omitted[reason + ':directory'] += 1
            else:
                keep.append(name)
        dirs[:] = keep
        for name in sorted(names):
            path = Path(folder) / name
            rel = path.relative_to(root)
            reason = excluded(rel)
            if reason:
                omitted[reason + ':file'] += 1
                continue
            data = path.read_bytes()
            lines = None
            if path.suffix.lower() in TEXT_EXT or name in {'LICENSE', 'SHA256SUMS'}:
                try:
                    lines = len(data.decode('utf-8-sig').splitlines())
                except UnicodeError:
                    pass
            files.append(dict(path=rel.as_posix(), bytes=len(data), lines=lines,
                              sha256=hashlib.sha256(data).hexdigest(), extension=path.suffix.lower() or '[sem extensão]',
                              family=family(rel.as_posix()), roles=roles(rel.as_posix())))
    files.sort(key=lambda x: x['path'])
    comparable = [f for f in files if 'audit_annex' not in f['roles']]
    return dict(root=str(root), files=files, counts=counts(files), comparable_counts=counts(comparable),
                omitted=dict(sorted(omitted.items())),
                comparable_tree_sha256=hashlib.sha256('\n'.join(f['path'] + '\0' + f['sha256'] for f in comparable).encode()).hexdigest())


def counts(files):
    by_family, by_extension, by_role = {}, {}, {}
    for key, target in (('family', by_family), ('extension', by_extension)):
        for name in sorted({f[key] for f in files}):
            items = [f for f in files if f[key] == name]
            target[name] = dict(files=len(items), bytes=sum(f['bytes'] for f in items), lines=sum(f['lines'] or 0 for f in items))
    for role in sorted({r for f in files for r in f['roles']}):
        items = [f for f in files if role in f['roles']]
        by_role[role] = dict(files=len(items), bytes=sum(f['bytes'] for f in items))
    return dict(files=len(files), bytes=sum(f['bytes'] for f in files), by_family=by_family, by_extension=by_extension, by_role=by_role)


def python_analysis(root, files):
    candidates = [f for f in files if f['extension'] == '.py' and 'audit_annex' not in f['roles']]
    imports, functions, errors, schema_mentions = [], [], [], []
    module_roots = [root / 'codigo', root / 'codigo/tests', root / 'codigo/tools', root]
    local_roots = {p.stem for directory in module_roots for p in directory.glob('*.py')}
    local_roots |= {p.name for p in (root / 'codigo').iterdir() if p.is_dir() and (p / '__init__.py').exists()}
    external_notes = {
        'openpyxl': ('bundled_wheel', 'Leitura/exportação Excel; carregador adiciona vendor/*.whl ao sys.path.'),
        'defusedxml': ('bundled_wheel', 'Parser XML seguro usado na leitura Excel.'),
        'et_xmlfile': ('bundled_wheel', 'Dependência do openpyxl, entregue em vendor/.'),
        'cryptography': ('external_feature_dependency', 'Certificados TLS e assinatura/verificação Ed25519; importada nos caminhos dessas funções. Não é referência local ausente.'),
        'freezegun': ('declared_test_dependency', 'requirements-dev.txt; controle de relógio da suíte.'),
        'playwright': ('optional_browser_test_dependency', 'requirements-dev.txt comentado; verificações com navegador.'),
        'markdown': ('documentation_build_dependency', 'Apenas tools/gerar_manual_html.py; docstring declara o requisito.'),
        'PIL': ('optional_third_party_backend_or_qa', 'Backends PNG/PIL do qrcode e captura de tela em QA de interface nativa.'),
        'lxml': ('optional_third_party_backend', 'qrcode/compat/etree.py possui fallback para xml.etree.'),
        'png': ('optional_third_party_backend', 'qrcode/compat/png.py captura ImportError e mantém PngWriter=None; esse backend só existe quando PyPNG está instalado.'),
        'colorama': ('optional_third_party_cli', 'Console opcional do pacote qrcode.'),
    }

    def target(module, source, level=0):
        if level:
            base = source.parent
            for _ in range(level - 1):
                base = base.parent
            bases = [base]
        else:
            # Absolute imports inside a package resolve from sys.path, not
            # from that package's directory. In particular qrcode.compat.png
            # imports the external 'png', not itself.
            bases = module_roots if (source.parent / '__init__.py').is_file() else [source.parent, *module_roots]
        for base in bases:
            stem = base.joinpath(*module.split('.')) if module else base
            for p in (stem.with_suffix('.py'), stem / '__init__.py'):
                if p.is_file():
                    return p.relative_to(root).as_posix()
        return None

    for entry in candidates:
        path = root / entry['path']
        try:
            tree = ast.parse(text(path), filename=entry['path'])
        except (SyntaxError, UnicodeError) as exc:
            errors.append(dict(path=entry['path'], error=str(exc)))
            continue

        class Visitor(ast.NodeVisitor):
            def __init__(self):
                self.scope, self.conditions = [], []

            def visit_FunctionDef(self, node):
                functions.append(dict(path=entry['path'], name='.'.join([*self.scope, node.name]), line=node.lineno, end_line=node.end_lineno))
                self.scope.append(node.name)
                self.generic_visit(node)
                self.scope.pop()

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_ClassDef(self, node):
                self.scope.append(node.name)
                self.generic_visit(node)
                self.scope.pop()

            def visit_If(self, node):
                self.conditions.append(ast.unparse(node.test)[:240])
                self.generic_visit(node)
                self.conditions.pop()

            def visit_Try(self, node):
                self.conditions.append('try/except ' + ','.join(ast.unparse(h.type) if h.type else 'BaseException' for h in node.handlers))
                self.generic_visit(node)
                self.conditions.pop()

            def add(self, node, module, names, level=0, kind='import'):
                resolved = target(module, path, level)
                first = module.split('.')[0]
                status, note = 'external_unclassified', 'Não foi encontrada referência local. Exige revisão de dependência externa; não equivale a importação quebrada.'
                if resolved:
                    status, note = 'local', ''
                elif first in sys.stdlib_module_names or first == '__future__':
                    status, note = 'stdlib', 'Dependência de plataforma' if first in {'msvcrt', 'winreg'} else ''
                elif first in external_notes:
                    status, note = external_notes[first]
                elif level or first in local_roots:
                    status, note = 'missing_local_candidate', 'Base local reconhecida, mas arquivo/pacote não foi localizado.'
                imports.append(dict(source=entry['path'], line=node.lineno, kind=kind, module=('.' * level) + module,
                                    imported_names=names, target=resolved, status=status, note=note,
                                    scope='.'.join(self.scope), conditions=list(self.conditions)))
                if isinstance(node, ast.ImportFrom) and resolved:
                    for name in names:
                        submodule = (module + '.' if module else '') + name
                        subtarget = target(submodule, path, level)
                        if subtarget and subtarget != resolved:
                            imports.append(dict(source=entry['path'], line=node.lineno, kind='import_from_submodule',
                                                module=('.' * level) + submodule, imported_names=[], target=subtarget, status='local', note='',
                                                scope='.'.join(self.scope), conditions=list(self.conditions)))

            def visit_Import(self, node):
                for alias in node.names:
                    self.add(node, alias.name, [alias.asname or alias.name])

            def visit_ImportFrom(self, node):
                self.add(node, node.module or '', [alias.name for alias in node.names], node.level, 'from_import')

            def visit_Call(self, node):
                name = ast.unparse(node.func)
                if name in {'importlib.import_module', '__import__'} and node.args:
                    value = node.args[0]
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        self.add(node, value.value, [], kind='literal_dynamic_import')
                self.generic_visit(node)

            def visit_Constant(self, node):
                if isinstance(node.value, str) and 'CREATE TABLE' in node.value.upper():
                    for match in re.finditer(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w]+)', node.value, re.I):
                        schema_mentions.append(dict(source=entry['path'], line=node.lineno, table=match[1], kind='SQL_string_literal'))

        Visitor().visit(tree)
    edges = sorted({(i['source'], i['target']) for i in imports if i['status'] == 'local'})
    fan_in, fan_out = Counter(b for _, b in edges), Counter(a for a, _ in edges)
    own_runtime = lambda p: p.startswith('codigo/') and '/tests/' not in p and not third_party(p)
    runtime_edges = [(a, b) for a, b in edges if own_runtime(a) and own_runtime(b)]
    runtime_in = Counter(b for _, b in runtime_edges)
    return dict(files_parsed=len(candidates) - len(errors), parse_errors=errors, imports=imports,
                counts_by_status=dict(sorted(Counter(x['status'] for x in imports).items())),
                local_edges=[dict(source=a, target=b) for a, b in edges],
                runtime_top_fan_in=[dict(path=p, importers=n) for p, n in runtime_in.most_common(15)],
                all_top_fan_in=[dict(path=p, importers=n) for p, n in fan_in.most_common(15)],
                all_top_fan_out=[dict(path=p, dependencies=n) for p, n in fan_out.most_common(15)],
                functions=functions, schema_mentions=schema_mentions,
                missing_local_candidates=[i for i in imports if i['status'] == 'missing_local_candidate'],
                external_unclassified=[i for i in imports if i['status'] == 'external_unclassified'])


def js_analysis(root, files):
    candidates = [f for f in files if f['extension'] in {'.js', '.mjs', '.cjs'} and 'audit_annex' not in f['roles']]
    request = {'files': [dict(path=f['path'], absolute=str(root / f['path'])) for f in candidates]}
    process = subprocess.run(['node', '--expose-internals', str(HERE / 'analisar_js.cjs')],
                             input=json.dumps(request), text=True, capture_output=True, check=True)
    result = json.loads(process.stdout)
    imports, calls, missing = [], [], []
    for record in result['files']:
        for edge in record['imports']:
            edge['source'] = record['path']
            spec = urlsplit(edge['specifier']).path
            if edge['specifier'].startswith(('.', '/')):
                target = root / 'codigo/static' / spec.lstrip('/') if spec.startswith('/') else (root / record['path']).parent / spec
                target = target.resolve()
                edge['target'] = os.path.relpath(target, root).replace(os.sep, '/')
                edge['status'] = 'local' if target.is_file() else 'missing_local'
                if edge['status'] == 'missing_local':
                    missing.append(edge)
            elif edge['specifier'].startswith(('node:', 'data:')):
                edge['target'], edge['status'] = None, 'node_builtin_or_inline_data'
            elif edge['specifier'] in {'puppeteer-core'}:
                edge['target'], edge['status'] = None, 'declared_browser_test_dependency'
            else:
                edge['target'], edge['status'] = None, 'external_specifier'
            imports.append(edge)
        for call in record['api_calls']:
            calls.append(dict(source=record['path'], **call))
    closure, pending = set(), ['codigo/static/boot.js']
    while pending:
        item = pending.pop()
        if item in closure:
            continue
        closure.add(item)
        pending += [x['target'] for x in imports if x['source'] == item and x['status'] == 'local']
    result.update(imports=imports, missing_local=missing, api_calls=calls,
                  counts_by_status=dict(sorted(Counter(x['status'] for x in imports).items())),
                  boot_reachable_including_lazy=sorted(closure),
                  files_not_in_boot_closure=[f['path'] for f in candidates if f['path'].startswith('codigo/static/') and f['path'] not in closure],
                  regex_only_candidates=[dict(source=f['path'], **x) for f in result['files'] for x in f['regex_only_candidates']])
    return result


class HTMLAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'link' and values.get('rel') == 'stylesheet':
            self.assets.append(dict(kind='stylesheet', url=values.get('href', ''), media=values.get('media', 'all'), line=self.getpos()[0]))
        if tag == 'script' and values.get('src'):
            self.assets.append(dict(kind='script', url=values['src'], script_type=values.get('type', 'classic'), line=self.getpos()[0]))


def split_top(value, separator):
    out, start, quote, escaped, depth = [], 0, None, False, 0
    for i, char in enumerate(value):
        if escaped:
            escaped = False
            continue
        if char == '\\':
            escaped = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in {'"', "'"}:
            quote = char
        elif char in '([':
            depth += 1
        elif char in ')]':
            depth -= 1
        elif char == separator and depth == 0:
            out.append(value[start:i].strip())
            start = i + 1
    out.append(value[start:].strip())
    return out


def css_rules(source):
    # Preserve offsets/line numbers while discarding comments. This scans rule
    # blocks, not CSS specificity, selector equivalence or computed styles.
    clean = re.sub(r'/\*[\s\S]*?\*/', lambda m: ''.join('\n' if x == '\n' else ' ' for x in m.group()), source)
    rules = []

    def parse(start, end, context):
        cursor = start
        while cursor < end:
            while cursor < end and clean[cursor].isspace():
                cursor += 1
            head_start, quote, escaped, parens = cursor, None, False, 0
            while cursor < end:
                char = clean[cursor]
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif quote:
                    if char == quote:
                        quote = None
                elif char in {'"', "'"}:
                    quote = char
                elif char in '([':
                    parens += 1
                elif char in ')]':
                    parens -= 1
                elif char in '{;' and parens == 0:
                    break
                cursor += 1
            if cursor >= end:
                break
            head = ' '.join(clean[head_start:cursor].split())
            if clean[cursor] == ';':
                cursor += 1
                continue
            body_start = cursor + 1
            depth, quote, escaped = 1, None, False
            cursor += 1
            while cursor < end and depth:
                char = clean[cursor]
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif quote:
                    if char == quote:
                        quote = None
                elif char in {'"', "'"}:
                    quote = char
                elif char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                cursor += 1
            body_end = cursor - 1
            if head.startswith(('@media', '@supports', '@container', '@layer', '@scope', '@document')):
                parse(body_start, body_end, [*context, head])
            elif head and not head.startswith('@'):
                declarations = {}
                for declaration in split_top(clean[body_start:body_end], ';'):
                    pair = split_top(declaration, ':')
                    if len(pair) >= 2:
                        declarations[pair[0].strip().lower()] = ':'.join(pair[1:]).strip()
                for selector in split_top(head, ','):
                    if selector:
                        rules.append(dict(selector=selector, line=source.count('\n', 0, head_start) + 1,
                                          context=list(context), declarations=declarations))
    parse(0, len(clean), [])
    return rules


def css_analysis(root):
    parser = HTMLAssets()
    parser.feed(text(root / 'codigo/static/index.html'))
    sheets, groups = [], defaultdict(list)
    for asset in parser.assets:
        if asset['kind'] != 'stylesheet':
            continue
        path = 'codigo/static/' + urlsplit(asset['url']).path.lstrip('/')
        order = len(sheets) + 1
        rules = css_rules(text(root / path)) if (root / path).is_file() else []
        sheets.append(dict(order=order, path=path, media=asset['media'], line_in_index=asset['line'], rules=len(rules), exists=(root / path).is_file()))
        for rule in rules:
            groups[rule['selector']].append(dict(file=path, order=order, media=asset['media'], **{k: v for k, v in rule.items() if k != 'selector'}))
    overlap = []
    for selector, occurrences in groups.items():
        filenames = sorted({o['file'] for o in occurrences})
        if len(filenames) < 2:
            continue
        properties = defaultdict(list)
        for occurrence in occurrences:
            for prop, value in occurrence['declarations'].items():
                properties[prop].append(dict(file=occurrence['file'], line=occurrence['line'], value=value, context=occurrence['context'], media=occurrence['media']))
        shared = {prop: values for prop, values in sorted(properties.items()) if len({v['file'] for v in values}) > 1}
        divergent = [prop for prop, values in shared.items() if len({v['value'] for v in values}) > 1]
        overlap.append(dict(selector=selector, files=filenames, file_count=len(filenames), occurrences=occurrences,
                            properties_in_multiple_files=shared, properties_with_differing_literal_values=divergent))
    overlap.sort(key=lambda x: (-x['file_count'], -len(x['properties_with_differing_literal_values']), x['selector']))
    return dict(index_assets=parser.assets, stylesheets_in_order=sheets, unique_exact_selectors=len(groups),
                selectors_in_multiple_files=len(overlap),
                selectors_with_differing_literal_values=sum(bool(x['properties_with_differing_literal_values']) for x in overlap),
                overlap=overlap,
                limits='Seletores exatos após normalização de espaços; não mede especificidade, equivalência, interseção entre seletores diferentes, layout, estilo computado, condições efetivamente ativas nem precedência real. @keyframes e @font-face são excluídos. Sobreposição é risco de manutenção, não defeito demonstrado.')


def api_analysis(root):
    routes, handlers, refs = [], {}, {}
    tree = ast.parse(text(root / 'codigo/access.py'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'ROUTES' for t in node.targets):
            registry = ast.literal_eval(node.value)
            routes = [dict(method=method, path=path, permissions=list(grants)) for method, items in registry.items() for path, grants in items.items()]
    app = ast.parse(text(root / 'codigo/app.py'))
    for node in ast.walk(app):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            refs[node.name] = node.lineno
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'WRITE_ROUTES' for t in node.targets):
            handlers = {k.value: ast.unparse(v) for k, v in zip(node.value.keys, node.value.values)}
    for route in routes:
        if route['method'] == 'POST' and route['path'] in handlers:
            route['write_handler'] = handlers[route['path']]
            route['handler_line'] = refs[route['write_handler']]
    return dict(routes=routes, counts_by_method=dict(Counter(x['method'] for x in routes)),
                unique_paths=len({x['path'] for x in routes}), write_handlers=handlers, app_function_lines=refs)


def compare(original, current, api_before, api_after):
    before = {f['path']: f for f in original['files'] if 'audit_annex' not in f['roles']}
    after = {f['path']: f for f in current['files'] if 'audit_annex' not in f['roles']}
    added, removed = sorted(after.keys() - before.keys()), sorted(before.keys() - after.keys())
    changed = sorted(p for p in before.keys() & after.keys() if before[p]['sha256'] != after[p]['sha256'])
    same = sorted(p for p in before.keys() & after.keys() if before[p]['sha256'] == after[p]['sha256'])
    bapi = {(r['method'], r['path']) for r in api_before['routes']}
    aapi = {(r['method'], r['path']) for r in api_after['routes']}
    source = lambda p: Path(p).suffix in SOURCE_EXT
    features = {
        'Turnos centralizados e calendário de pessoas': ['codigo/shift_catalog.py', 'codigo/static/shift-catalog-ui.js', 'codigo/workhours.py', 'codigo/motor.py', 'codigo/operational_calendar.py'],
        'Curva S financeira, custos e desvios': ['codigo/static/financial-model.js', 'codigo/static/costs.js', 'codigo/static/physical-chart.js', 'codigo/costs.py', 'codigo/financial_sources.py'],
        'Confiabilidade, grupos e metas': ['codigo/reliability.py', 'codigo/static/reliability.js', 'codigo/static/reliability-context.js', 'codigo/static/reliability-stories.css'],
        'Pausa, presença, saída física e entrada confirmada': ['codigo/reform_physical.py', 'codigo/agenda_lifecycle.py', 'codigo/physical_registry.py', 'codigo/physical_occupancy.py', 'codigo/routine_presence.py', 'codigo/routine_lifecycle.py', 'codigo/static/physical-actions.js'],
        'Dependências, paralelismo e capacidade': ['codigo/precedence_exception.py', 'codigo/operational_dependencies.py', 'codigo/executor_exclusivity.py', 'codigo/static/app.js', 'codigo/static/routine-dependencies.js'],
        'UI, navegação e padronização': ['codigo/static/app.js', 'codigo/static/design-system.css', 'codigo/static/page-registry.js', 'codigo/static/maintenance-dialog.js'],
        'API, permissões, transações e cache': ['codigo/app.py', 'codigo/access.py', 'codigo/storage.py', 'codigo/http_transport.py', 'codigo/state_read_cache.py', 'codigo/state_delta.py', 'codigo/operational_state.py'],
        'Instalação Windows, backup e recuperação': ['codigo/corporate_server.py', 'codigo/backup_engine.py', 'codigo/backup_worker.py', 'codigo/recovery_check.py', 'codigo/project_migration.py', 'codigo/corporate_source/main.go'],
    }
    statuses = lambda p: 'adicionado' if p in added else 'alterado' if p in changed else 'removido' if p in removed else 'idêntico' if p in same else 'não existe em nenhuma árvore'
    return dict(added=added, removed=removed, changed=changed, unchanged=same,
                counts=dict(added=len(added), removed=len(removed), changed=len(changed), unchanged=len(same)),
                source_counts=dict(added=sum(source(p) for p in added), removed=sum(source(p) for p in removed), changed=sum(source(p) for p in changed), unchanged=sum(source(p) for p in same)),
                api_added=[dict(method=m, path=p) for m, p in sorted(aapi - bapi)],
                api_removed=[dict(method=m, path=p) for m, p in sorted(bapi - aapi)],
                features=[dict(feature=label, files=[dict(path=p, status=statuses(p)) for p in paths]) for label, paths in features.items()])


def render(report):
    current, original = report['current'], report['original']
    counts_now, counts_old = current['comparable_counts'], original['comparable_counts']
    py, js, css, api, diff = (report[name] for name in ('python', 'javascript', 'css', 'api', 'comparison'))
    metric = lambda c, ext: c['by_extension'].get(ext, {}).get('files', 0)
    local_stamp = datetime.fromisoformat(report['generated_at']).astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S')
    lines = [
        f"# Mapa estrutural e dependências — PCM V{report['release']['version']}", '',
        '## Escopo e reprodução', '',
        f"Fotografia gerada em **{local_stamp} — America/Sao_Paulo (UTC−03:00)**. Inventário automatizado de todos os arquivos elegíveis do pacote, com caminho, tamanho, linhas e SHA-256; parsing de Python e JavaScript e leitura dirigida dos pontos de integração. **Não houve leitura manual integral, inspeção visual, navegador ou execução dos iniciadores Windows nesta análise.**", '',
        'Os caminhos abaixo são relativos à raiz do pacote. `METRICAS_E_DEPENDENCIAS.json` contém o inventário, o grafo de importações, a tabela de rotas e as ocorrências CSS completas. Os scripts da auditoria somente leem fontes e escrevem estes dois relatórios; não importam o aplicativo nem abrem SQLite.', '',
        '```bash', 'python codigo/docs/auditoria-v1632/auditar_estrutura.py --original ../audit_input_v1632', '```', '',
        f"Ferramentas usadas: Python {report['tools']['python']}; Node {js['node']}; {js['parser']}. O helper JavaScript usa o Acorn já embutido no Node, com `--expose-internals`. Essa dependência é da auditoria, não do PCM. Se a distribuição do Node não expuser esse parser, o script para com erro explícito; não substitui o resultado por regex.", '',
        'Exclusões: Git, caches, ambientes e dependências instaladas, diretórios de dados/backup/log temporários, bancos SQLite e seus journals, temporários e os dois arquivos de saída para evitar autorreferência. O conteúdo de `codigo/docs/auditoria-v1632/` é inventariado como anexo e fica separado da base comparável; métricas de linguagem e família abaixo usam a base comparável. Rodadas futuras podem mudar contagens se outros arquivos forem alterados.', '',
        f"Base original: `{original['root']}`. Árvore atual: `{current['root']}`. Hash do conjunto comparável atual: `{current['comparable_tree_sha256']}`.", '',
        '## Inventário e famílias', '',
        '| Medida | Original | Atual |', '|---|---:|---:|',
        f"| Arquivos comparáveis | {counts_old['files']} | {counts_now['files']} |",
        f"| Tamanho comparável, bytes | {counts_old['bytes']} | {counts_now['bytes']} |",
    ]
    for label, extensions in [('Python', ['.py']), ('JavaScript (.js/.mjs/.cjs)', ['.js', '.mjs', '.cjs']), ('CSS', ['.css']), ('HTML', ['.html']), ('Go', ['.go']), ('CMD/PowerShell', ['.cmd', '.ps1'])]:
        lines.append(f"| {label} | {sum(metric(counts_old, e) for e in extensions)} | {sum(metric(counts_now, e) for e in extensions)} |")
    for label, role in [('Testes e ferramentas de teste', 'tests_and_test_tools'), ('Documentação e evidências', 'documentation_and_validation_evidence'), ('Terceiros e suas licenças', 'third_party')]:
        lines.append(f"| {label} | {counts_old['by_role'].get(role, {}).get('files', 0)} | {counts_now['by_role'].get(role, {}).get('files', 0)} |")
    lines += ['', f"Incluindo os anexos disponíveis desta auditoria, o inventário atual contém {current['counts']['files']} arquivos (sem os dois outputs autorreferentes). Papéis não são aditivos: um teste Python conta em Python e em testes; uma licença de terceiro também conta como documentação.", '',
              '| Família/diretório | Arquivos atuais | Bytes | Papel principal |', '|---|---:|---:|---|']
    descriptions = {
        '[raiz do pacote]': 'Entrada local de homologação, orientação e empacotamento.',
        'codigo/[módulos e arquivos da raiz]': 'Servidor HTTP, regras, persistência, administração, manifestos e binários Windows.',
        'codigo/static/': 'SPA modular, CSS, imagens, oficina 3D e exportações.',
        'codigo/tests/': 'Testes Python/Node, scripts de navegador e QA.',
        'codigo/docs/': 'Documentação, histórico e resultados gravados.',
        'codigo/qrcode/': 'Pacote Python de terceiro incluído no projeto.',
        'codigo/vendor/': 'Wheels para leitura/exportação Excel.',
        'codigo/corporate_source/': 'Fontes Go dos iniciadores Windows e script de compilação.',
        'codigo/iis/': 'Provisionamento e instruções de IIS.',
        'codigo/tools/': 'Ferramentas de manutenção, manual, integridade e release.',
        'codigo/.github/': 'Automação CI.',
    }
    for name, values in counts_now['by_family'].items():
        lines.append(f"| `{name}` | {values['files']} | {values['bytes']} | {descriptions.get(name, 'Evidências e relatórios históricos de validação.')} |")
    lines += ['', '## Concentração do código próprio', '',
              'Maiores arquivos próprios, incluindo os binários entregues (terceiros e anexos desta auditoria excluídos):', '',
              '| Arquivo | Bytes | Tipo |', '|---|---:|---|']
    for entry in report['largest_own_files'][:8]:
        lines.append(f"| `{entry['path']}` | {entry['bytes']} | `{entry['extension']}` |")
    lines += ['', 'Maiores fontes próprias de execução, separadas de binários, testes e documentação:', '',
              '| Arquivo | Bytes | Linhas físicas |', '|---|---:|---:|']
    for entry in report['largest_own_runtime_sources'][:15]:
        lines.append(f"| `{entry['path']}` | {entry['bytes']} | {entry['lines']} |")
    lines += ['', 'Linhas físicas não medem complexidade de forma isolada: arquivos compactados ou com muitas instruções por linha distorcem essa comparação. `app.py` concentra o transporte e a orquestração de várias gravações; `static/app.js` concentra estado, composição de páginas e eventos. Essa concentração recomenda extrações graduais com contratos e regressões, sem remover funcionalidades.', '',
              '## Percurso da execução e limites entre camadas', '',
              '```mermaid', 'flowchart TD', '  A["Iniciadores locais / Windows"] --> B["app.main / servidor HTTP"]', '  B --> C["static_delivery: index → boot → app.js"]', '  C --> D["Módulos de tela e ações"]', '  D --> E["/api/*: sessão, permissões e escopo"]', '  E --> F["Domínios de planejamento e operação"]', '  F --> G["Store.db / SQLite"]', '  G --> H["Auditoria, revisões e projeções"]', '  H --> D', '```', '',
              '| Ponto | Fonte e relação observada |', '|---|---|',
              '| Entrada de homologação local | `INICIAR_PCM_LOCAL.cmd` procura Python 3.11+ e chama `iniciar_local.py`; `start()` prepara a cópia isolada, desabilita e-mail/sincronização nesta execução e chama `app.main(["serve", ...])`. |',
              '| Servidor | `codigo/app.py:main`, `http_transport.BoundedServer` e `API.route`. A rota `/healthz` verifica uma conexão; demais recursos públicos passam por `static_delivery.serve`. |',
              '| Navegador | `static/index.html` carrega `/boot.js` como módulo; o bootstrap faz `import("/app.js")`. `static_delivery.rewrite` adiciona versão aos assets; o front organiza a navegação em `page-registry.js` e módulos de domínio. |',
              '| API | `access.ROUTES` registra método, caminho e permissões; `access.authorize` acrescenta papel/telas; `scope` restringe frotas. `API.route` despacha consultas, autenticação e fronteiras específicas. |',
              '| Gravação geral | `API.write_record` abre a transação, revalida sessão e autorização, e escolhe os métodos de `API.WRITE_ROUTES`. As verificações de versão/presença pertencem aos respectivos domínios. |',
              '| Rotina e agenda | `/api/routine` → `routine_api.handle/_execute` → `routine_maintenance`, `routine_lifecycle`, `routine_presence` e `operational_agenda`; várias operações são ações do mesmo endpoint, não rotas HTTP separadas. |',
              '| Persistência | `storage.Store.db` usa `BEGIN IMMEDIATE` para gravação, chaves estrangeiras e rollback; `Store.hold`/`TransportMixin.send_data` diferem a entrega da resposta até o commit. Não há ORM ou serviço de banco separado na árvore. |',
              '| Projeções e cache | `operational_state.ProjectionCache`, `state_read_cache.StateCache` e `state_delta.DeltaCache` se apoiam em identidade/revisão, escopo e contexto de consulta; cache não substitui validação no caminho de escrita. |',
              '| Backup e restauração | `backup_engine`/`backup_worker` coordenam cópias; `storage.copy_database` usa a API de backup SQLite; `recovery_check` valida cópia de ensaio; `project_migration` coordena restauração sob exclusão. |', '',
              '### Mapa dos domínios', '', '| Domínio | Módulos representativos | Dados/contrato principal |', '|---|---|---|',
              '| Cadastro e calendário | `catalog`, `config_sections`, `shift_catalog`, `workhours`, `motor` | `settings`, `maintenance_structure`, `activity`; turnos e equipes alimentam capacidade. |',
              '| Plano aprovado e simulação | `motor`, `planning`, `replan`; `app.API.simulation` | `baseline`, pedidos/revisões e cenários; plano aprovado protegido por triggers. |',
              '| Reforma e presença | `execution_fields`, `execution_log`, `start_confirmation`, `reform_physical`, `physical_registry`, `physical_occupancy` | `actual`, `location`, reservas de entrada e registro físico; execução e presença têm contratos distintos. |',
              '| Agenda independente | `operational_agenda`, `agenda_storage`, `agenda_lifecycle`, `live_agenda`, `operational_calendar` | Reservas normalizadas `agenda_*`; projeção operacional separada da baseline. |',
              '| Rotina/centro de custo | `routine_maintenance`, `routine_lifecycle`, `routine_presence`, `routine_projection`, `cost_center` | `routine_order` e dados do centro de custo; compatibilidade física e executores compartilhados. |',
              '| Dependências e paralelismo | `precedence_exception`, `operational_dependencies`, `executor_exclusivity`, `admission_staff` | Autorizações excepcionais não substituem capacidade física, disponibilidade de equipe ou segurança. |',
              '| Custos | `costs`, `financial_sources`, `finance_integrity`; `static/financial-model.js` | `finance`, `cost_batch`, `cost_line`, `cost_plan`; importação e conciliação. |',
              '| Confiabilidade | `reliability`, `excel_preview`, `static/reliability.js` | `work_order*`; indicadores calculados a partir de O.S. importadas e configurações. |',
              '| Contas e segurança | `access`, `scope`, `account_lifecycle`, `network_security`, `http_transport` | `users`, `session`, políticas, escopo e auditoria. |', '',
              'O JSON lista declarações SQL encontradas como texto de fonte. Essa lista não substitui o esquema efetivo de um banco: existem migrações, extensões e tabelas criadas por módulos auxiliares, e os testes também contêm SQL de fixtures. Nenhum banco operacional foi aberto para produzir este mapa.', '',
              '### Iniciadores Windows', '', '| Artefato | Fonte/encaminhamento |', '|---|---|',
              '| `PCM_Server.exe` / `PCM_Diagnostico.exe` | `corporate_source/main.go` chama `corporate_server.py`; o nome do executável seleciona diagnóstico. `corporate_source/build.py` compila o servidor e copia o mesmo binário para diagnóstico. |',
              '| `PCM_Parar.exe` | `corporate_source/parar/main.go`; procura Python e chama `pcm_parar.py`, que valida a configuração e solicita encerramento autorizado. |',
              '| `Iniciar_Homologacao_PCM.exe` | `corporate_source/homologacao/main.go`; prepara e serve a homologação por `pcm_homologacao.py`, com escolha de rede/certificado. |',
              '| CMDs e IIS | `Servidor_Oficina.cmd` e `PCM_Gerenciador_Instalacao.cmd` abrem o gerenciador; `iis/provisionar.ps1` atende implantação IIS. `Rodar_Testes.cmd` aciona a verificação. |',
              '| Compilação/verificação | `corporate_source/build.py`, `go.mod` e `SHA256SUMS`. Presença e código-fonte não comprovam execução em Windows, assinatura ou validade operacional dos binários. |', '',
              '## Imports e superfície HTTP', '',
              f"Python: **{py['files_parsed']} arquivos analisados por AST**, {len(py['imports'])} registros de importação e {len(py['local_edges'])} arestas locais únicas (arquivo → arquivo). JavaScript: **{len(js['files'])} arquivos analisados**, {len(js['imports'])} importações AST, incluindo imports dinâmicos literais e reexports; {len(js['boot_reachable_including_lazy'])} módulos alcançáveis desde `boot.js`, incluindo carregamento sob demanda.", '',
              'Estar fora desse fechamento de imports não prova código sem uso: `mobile-check.js`/`mobile-module.js` entram por outra página HTML e `pptxgen-bundle.js` é inserido como script por `agenda-page-export.loadPptx`. Os demais caminhos fora do fechamento constam no JSON para rastreio, sem indicação automática de remoção. Há também imports de teste construídos por expressões; eles são listados separadamente e não resolvidos por adivinhação.', '',
              f"Referências locais ausentes: Python **{len(py['missing_local_candidates'])} candidatos**, JavaScript **{len(js['missing_local'])} imports literais**. Erros de parsing: Python **{len(py['parse_errors'])}**, JavaScript **{sum('parse_error' in f for f in js['files'])}**. Dependências Python externas sem classificação: **{len(py['external_unclassified'])}**. Esses números cobrem caminhos declarados estaticamente; expressões construídas em runtime são registradas como limite da análise.", '',
              f"O parser identificou {len(js['regex_only_candidates'])} correspondências textuais `import(...)` que não são importações executáveis no AST (por exemplo, dados de teste). Elas aparecem separadas no JSON e não contam como arquivos faltantes. Importações com `/nome.js` são resolvidas contra `codigo/static/`, pois são URLs servidas pelo PCM.", '',
              f"O registro `access.ROUTES` contém **{len(api['routes'])} pares método/caminho** ({api['counts_by_method'].get('GET', 0)} GET e {api['counts_by_method'].get('POST', 0)} POST), **{api['unique_paths']} caminhos distintos**. `API.WRITE_ROUTES` cobre {len(api['write_handlers'])} handlers; outras rotas têm despachos específicos. A tabela completa e as chamadas literais `api(...)`/`fetch('/api/...')` estão no JSON; chamadas indiretas e ações de `/api/routine` não devem ser tratadas como endpoints ausentes.", '',
              '### Dependências externas e opcionais', '', '| Dependência | Classificação observada |', '|---|---|',
              '| `qrcode`, Three.js, PptxGenJS/JSZip | Fontes/bundle e licenças entregues na árvore. O bundle PPTX não implica que exista um arquivo JSZip separado. |',
              '| `openpyxl`, `defusedxml`, `et_xmlfile` | Três wheels em `vendor/`; `excel_preview.use_bundled_reader` adiciona os arquivos ao `sys.path`. Não são imports locais quebrados. |',
              '| `cryptography` | Dependência externa de certificados/assinaturas. Os imports estão nesses caminhos funcionais; disponibilidade deve ser validada na implantação que usar tais funções. |',
              '| `PIL`, `lxml`, `png`, `colorama` | Backends/CLI opcionais do pacote QR ou QA de interface nativa; fallback/contexto consta no grafo. Não foram confundidos com módulos próprios faltantes. |',
              '| `freezegun`, `ruff`, `puppeteer-core`, Playwright | Ferramentas de teste; `requirements-dev.txt` e `package.json` separam esses requisitos do runtime. Node não é requisito do servidor PCM. |',
              '| `markdown` | Somente geração do manual HTML por `tools/gerar_manual_html.py`. |',
              '| `msvcrt`, `winreg`, `node:*` | Bibliotecas de plataforma/stdlib; não são dependências Python locais ausentes no Linux. |', '',
              '### Módulos próprios com maior número de importadores no runtime', '', '| Módulo | Arquivos próprios que o importam |', '|---|---:|']
    for item in py['runtime_top_fan_in'][:12]:
        lines.append(f"| `{item['path']}` | {item['importers']} |")
    lines += ['', 'Os números incluem imports dentro de funções e condicionais; não são contagens de execução, nem prova de ciclo carregado simultaneamente. Testes e terceiros são separados da medida de dependência do runtime.', '',
              '## CSS: ordem e sobreposição', '',
              'A ordem é a declarada em `static/index.html`. O navegador ainda considera media queries, container queries, especificidade, herança e `!important`; uma folha posterior não vence todas as regras anteriores automaticamente.', '',
              '| Ordem | Folha | Media no link | Ocorrências de seletores |', '|---:|---|---|---:|']
    for item in css['stylesheets_in_order']:
        lines.append(f"| {item['order']} | `{Path(item['path']).name}` | `{item['media']}` | {item['rules']} |")
    lines += ['', f"Nas folhas carregadas pelo índice foram encontrados **{css['unique_exact_selectors']} seletores exatos distintos**; **{css['selectors_in_multiple_files']} aparecem em mais de uma folha**; **{css['selectors_with_differing_literal_values']} possuem alguma propriedade comum com valor literal diferente**. O JSON conserva arquivo, linha, contexto e propriedades. A folha `mobile-check.css` pertence ao diagnóstico independente e não entra nessa cascata.", '',
              '| Seletor exato | Número de folhas | Propriedades comuns com valores diferentes |', '|---|---:|---|']
    for item in css['overlap'][:12]:
        props = ', '.join(item['properties_with_differing_literal_values'][:10]) or 'nenhuma'
        lines.append(f"| `{item['selector'].replace('|', '&#124;')}` | {item['file_count']} | {props} |")
    lines += ['', '**Interpretação:** há risco de manutenção por múltiplas camadas e repetição, especialmente ao padronizar botões, diálogos, responsividade e impressão. Não foi demonstrado defeito visual por esse levantamento. Regras para mídia/TV/densidade/print podem ser intencionais; unificação ou remoção exige verificação visual e funcional específica. O scanner não procura seletores diferentes que atinjam o mesmo elemento e não calcula o estilo final.', '',
              '## Comparação estrutural com o original', '',
              f"Na base comparável: **{diff['counts']['added']} arquivos adicionados**, **{diff['counts']['changed']} alterados**, **{diff['counts']['removed']} removidos**, **{diff['counts']['unchanged']} idênticos** por SHA-256. Entre fontes Python/JS/CSS/HTML/Go/CMD/PowerShell: {diff['source_counts']['added']} adicionadas, {diff['source_counts']['changed']} alteradas e {diff['source_counts']['removed']} removidas. Lista nominal completa no JSON.", '',
              f"Registro HTTP: **{len(diff['api_added'])} pares método/caminho adicionados** e **{len(diff['api_removed'])} removidos**. Preservar caminhos ou nomes de arquivo não comprova equivalência de comportamento; essas evidências são de continuidade estrutural. Regressões e mudanças contratuais devem ser lidas nos relatórios de teste e na auditoria funcional.", '',
              '| Família funcional | Situação estrutural dos arquivos representativos |', '|---|---|']
    for group in diff['features']:
        items = '; '.join(f"`{Path(item['path']).name}`: {item['status']}" for item in group['files'])
        lines.append(f"| {group['feature']} | {items} |")
    lines += ['', 'Essa comparação localiza as áreas preservadas e alteradas; não repete o parecer funcional da auditoria. Não houve proposta automática de excluir módulos, páginas, testes ou bibliotecas.', '',
              '## Limites e uso do mapa', '',
              'O inventário cobre arquivos elegíveis, não o comportamento de toda entrada possível. Imports dinâmicos não literais, carregamento por `sys.path`, dados produzidos em execução e dependências de plataforma exigem contexto; a análise registra o que consegue resolver e não transforma ausência no ambiente de auditoria em bug do produto. Artefatos de validação históricos são documentos, não evidência de execução nesta rodada.', '',
              'Use este mapa para escolher extrações pequenas de `app.py`/`static/app.js`, localizar consumidores de um módulo e identificar folhas CSS a conferir em conjunto. Preserve os contratos de autorização, concorrência, transação e separação entre plano, execução, reserva e presença física. Reavalie os números executando o script após qualquer alteração na árvore.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current', type=Path, default=HERE.parents[2])
    parser.add_argument('--original', type=Path, default=HERE.parents[3] / 'audit_input_v1632')
    args = parser.parse_args()
    current_root, original_root = args.current.resolve(), args.original.resolve()
    current, original = inventory(current_root), inventory(original_root)
    py = python_analysis(current_root, current['files'])
    js = js_analysis(current_root, current['files'])
    css = css_analysis(current_root)
    api, original_api = api_analysis(current_root), api_analysis(original_root)
    own = [f for f in current['files'] if f['extension'] in SOURCE_EXT and not any(r in f['roles'] for r in ('third_party', 'tests_and_test_tools', 'audit_annex', 'documentation_and_validation_evidence'))]
    all_own = [f for f in current['files'] if 'third_party' not in f['roles'] and 'audit_annex' not in f['roles']]
    report = dict(format_version=1, generated_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                  release=json.loads(text(current_root / 'codigo/release.json')),
                  tools=dict(python=sys.version.split()[0]), current=current, original=original,
                  largest_own_files=sorted(all_own, key=lambda f: (-f['bytes'], f['path']))[:30],
                  largest_own_runtime_sources=sorted(own, key=lambda f: (-f['bytes'], f['path'])),
                  python=py, javascript=js, css=css, api=api,
                  comparison=compare(original, current, original_api, api))
    report['third_party_wheels'] = []
    for path in sorted((current_root / 'codigo/vendor').glob('*.whl')):
        with ZipFile(path) as wheel:
            report['third_party_wheels'].append(dict(path=path.relative_to(current_root).as_posix(),
                modules=sorted({p.split('/')[0] for p in wheel.namelist() if '/' in p and '.dist-info/' not in p})))
    (HERE / 'METRICAS_E_DEPENDENCIAS.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'MAPA_ARQUITETURA.md').write_text(render(report), encoding='utf-8')
    print(json.dumps(dict(current_files=current['comparable_counts']['files'], original_files=original['comparable_counts']['files'],
                          python_files=py['files_parsed'], javascript_files=len(js['files']),
                          python_missing=len(py['missing_local_candidates']), javascript_missing=len(js['missing_local']),
                          python_unknown=len(py['external_unclassified']), css_overlap=css['selectors_in_multiple_files'],
                          diff=report['comparison']['counts']), ensure_ascii=False))


if __name__ == '__main__':
    main()
