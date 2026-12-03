"""Padronização dos nomes já cadastrados e leitura padronizada dos planejamentos aprovados.

Um nome descritivo (setor, grupo, classe, tipo de recurso, equipamento, sistema, atividade, nome de box, nome de
equipe e nome de colaborador) segue o padrão de caixa de `standards.display_name`, com os acentos das palavras
conhecidas (`standards.accentuate`). Identificadores (frota, matrícula, ID de equipe, ID de box e ID de etapa) nunca
mudam, porque planejamentos aprovados, apontamentos e histórico os referenciam; a equipe ganha um nome de exibição
(`name`) separado do código (OFC_CAMINHOES → Caminhões).

Exceções: trocas que o administrador desmarcou na revisão ficam em `names_standard.keep` e não são repetidas.

* `Rules.settings`, `Rules.task` e `Rules.stage` convertem os cadastros, que são editáveis.
* `Rules.plan` converte um planejamento aprovado na leitura. O que está guardado não é alterado.

Cada conversão é idempotente: aplicar duas vezes dá o mesmo resultado que aplicar uma.
"""
import agenda_storage
from collections import Counter
import json

import standards
from standards import display_name, fold, squash

VERSION = 1
KINDS = ('sector', 'group', 'class', 'kind')
LABELS = {'sector': 'Setor', 'group': 'Grupo', 'class': 'Classe', 'kind': 'Tipo de recurso',
          'equipment': 'Equipamento', 'system': 'Sistema', 'activity': 'Atividade', 'box': 'Nome do box',
          'absence': 'Tipo de ausência', 'team': 'Nome da equipe', 'person': 'Nome de colaborador'}
STYLES = {'equipment': 'title', 'box': 'title', 'system': 'sentence', 'activity': 'sentence', 'absence': 'category',
          'team': 'category'}
RECORD_FIELDS = {'sector': 'sector', 'origin': 'sector', 'group': 'group', 'class': 'class', 'resource': 'kind',
                 'equipment': 'equipment', 'system': 'system', 'activity': 'activity'}


def rank(counts):
    """Grafia que representa um nome: a mais acentuada e, no empate, a mais usada."""
    return min(counts, key=lambda text: (-standards.accent_count(text), -counts[text], text))


def vocabularies(config, tasks, stages):
    """Grafias encontradas em todos os cadastros, por tipo de nome."""
    return {'sector': standards.sector_names(config, stages, tasks), 'group': standards.group_names(config, tasks),
            'class': standards.class_names(config, stages, tasks), 'kind': standards.kind_names(config, tasks)}


def keep_set(rows):
    """Trocas recusadas na revisão: pares (tipo, grafia original)."""
    result = set()
    for row in rows or ():
        if isinstance(row, (list, tuple)) and len(row) == 2 and all(isinstance(item, str) for item in row):
            result.add((row[0], squash(row[1])))
    return result


class Rules:
    def __init__(self, maps=None, tally=None, keep=None):
        self.maps = {kind: dict((maps or {}).get(kind, {})) for kind in KINDS}
        self.tally = tally
        self.keep = set(keep or ())
        self.conflicts = []

    @classmethod
    def build(cls, config, tasks, stages, tally=None, keep=None):
        vocabulary = vocabularies(config, tasks, stages)
        maps = {kind: {key: standards.accentuate(display_name(rank(counts)))
                       for key, counts in vocabulary[kind].spellings.items()}
                for kind in KINDS}
        return cls(maps, tally, keep)

    def name(self, kind, value):
        text = squash(value)
        if not text:
            return value
        if (kind, text) in self.keep:
            return value
        if kind in KINDS:
            mapped = self.maps[kind].get(fold(text))
            if mapped and (kind, mapped) in self.keep:
                return value
            return mapped or standards.accentuate(display_name(text))
        if kind == 'person':
            return standards.person_name(text)
        return standards.accentuate(display_name(text, STYLES[kind]))

    def note(self, kind, before, after):
        if self.tally is not None:
            self.tally[(kind, before, after)] += 1

    def field(self, record, field, kind):
        value = record.get(field)
        if isinstance(value, str) and value.strip():
            result = self.name(kind, value)
            if result != value:
                record[field] = result
                self.note(kind, value, result)

    def names(self, values, kind):
        """Lista de nomes sem repetições, na ordem original."""
        result = {}
        for value in values:
            if not isinstance(value, str) or not squash(value):
                continue
            item = self.name(kind, value)
            if item != value:
                self.note(kind, value, item)
            result.setdefault(fold(item), item)
        return list(result.values())

    def task(self, record):
        """Atividade, linha de planejamento ou pendência: converte só os campos de nome presentes."""
        result = dict(record)
        for field, kind in RECORD_FIELDS.items():
            self.field(result, field, kind)
        return result

    def stage(self, record):
        result = dict(record)
        for field, kind in (('cls', 'class'), ('sector', 'sector'), ('system', 'system'), ('activity', 'activity')):
            self.field(result, field, kind)
        return result

    def period(self, period):
        result = dict(period)
        self.field(result, 'origin', 'sector')
        if result.get('group'):
            result['group'] = '; '.join(self.names(standards.team_groups(result), 'group'))
        return result

    def team(self, team):
        result = self.period(team)
        # Nome de exibição da equipe: o informado pelo administrador, padronizado, ou um derivado do código.
        current = team.get('name') if isinstance(team.get('name'), str) and team.get('name').strip() else ''
        suggested = self.name('team', current) if current else standards.team_name_from_id(team.get('id', ''))
        if ('team', squash(current or team.get('id', ''))) in self.keep:
            suggested = current
        if suggested and suggested != current:
            result['name'] = suggested
            self.note('team', current or team.get('id', ''), suggested)
        if isinstance(team.get('skills'), list):
            result['skills'] = self.names(team['skills'], 'sector')
        if isinstance(team.get('classes'), list):
            result['classes'] = self.names(team['classes'], 'class')
        if 'class_capacity' in team:
            limits = {}
            for classification, limit in team['class_capacity'].items():
                name = self.name('class', classification)
                limits[name] = min(limit, limits.get(name, limit))
            result['class_capacity'] = limits
        if isinstance(team.get('periods'), list):
            result['periods'] = [self.period(period) for period in team['periods']]
        return result

    def box(self, box):
        result = dict(box)
        self.field(result, 'name', 'box')
        self.field(result, 'kind', 'kind')
        if isinstance(box.get('classes'), list):
            result['classes'] = self.names(box['classes'], 'class')
        return result

    def resources(self, resources):
        result = dict(resources)
        if isinstance(resources.get('teams'), list):
            result['teams'] = [self.team(team) for team in resources['teams']]
        if isinstance(resources.get('people'), list):
            fields = {'classes': 'class', 'secondary_classes': 'class', 'skills': 'sector'}
            people = []
            for person in resources['people']:
                row = {**person, **{field: self.names(person[field], kind) for field, kind in fields.items()
                                    if field in person}}
                self.field(row, 'name', 'person')
                people.append(row)
            result['people'] = people
        if isinstance(resources.get('boxes'), list):
            result['boxes'] = [self.box(box) for box in resources['boxes']]
        if isinstance(resources.get('absences'), list):
            result['absences'] = [self.absence(row) for row in resources['absences']]
        return result

    def absence(self, row):
        result = dict(row)
        self.field(result, 'kind', 'absence')
        return result

    def class_rules(self, rules):
        result = {}
        for cls, rule in rules.items():
            name = self.name('class', cls)
            if name != cls:
                self.note('class', cls, name)
            rule = dict(rule)
            self.field(rule, 'group', 'group')
            if name not in result:
                result[name] = rule
                continue
            merged = dict(result[name])
            for key, value in rule.items():
                if merged.get(key) in ('', None):
                    merged[key] = value
                elif value not in ('', None) and value != merged[key]:
                    self.conflicts.append(f'A classe {name} tem janelas, prioridade ou grupo diferentes em '
                                          'Classes. Deixe os valores iguais e repita a padronização.')
            result[name] = merged
        return result

    def settings(self, config):
        result = dict(config)
        result['equipment'] = [self.equipment(row) for row in config.get('equipment', [])]
        result['class_rules'] = self.class_rules(config.get('class_rules', {}))
        result['resources'] = self.resources(config['resources'])
        if 'group_sequences' in config:
            sequences = {}
            for group, order in config['group_sequences'].items():
                name = self.name('group', group)
                if name in sequences and sequences[name] != order:
                    self.conflicts.append(f'A unificação do grupo {name} encontra prioridades salvas diferentes. '
                                          'Revise as sequências dos grupos antes de padronizar.')
                else:
                    sequences[name] = order
                if name != group:
                    self.note('group', group, name)
            result['group_sequences'] = sequences
        return result

    def equipment(self, row):
        result = dict(row)
        self.field(result, 'class', 'class')
        self.field(result, 'group', 'group')
        self.field(result, 'equipment', 'equipment')
        return result

    def plan(self, plan):
        """Planejamento aprovado no padrão atual, para leitura. O original continua intacto."""
        result = dict(plan)
        for key in ('rows', 'errors'):
            if isinstance(plan.get(key), list):
                result[key] = [self.task(row) for row in plan[key]]
        if isinstance(plan.get('resources'), dict):
            result['resources'] = self.resources(plan['resources'])
        if isinstance(plan.get('preparation'), list):
            result['preparation'] = [[self.name('class', pair[0]), *pair[1:]]
                                     if isinstance(pair, list) and pair and isinstance(pair[0], str) else pair
                                     for pair in plan['preparation']]
        return result


def reader(config):
    """Regras de leitura dos planejamentos aprovados, ou None enquanto a padronização não foi aplicada."""
    applied = config.get('names_standard')
    return Rules(applied.get('maps'), keep=keep_set(applied.get('keep'))) if applied else None


def survey(db, store):
    config, revision = store.config(db)
    tasks = store.tasks(db, include_archived=True)
    stages = [(row['class_name'], row['stage'], json.loads(row['data']))
              for row in db.execute('SELECT class_name,stage,data FROM maintenance_structure ORDER BY class_name,stage')]
    scenarios = [(row['owner'], json.loads(row['data']))
                 for row in db.execute('SELECT owner,data FROM planning_scenario ORDER BY owner')]
    return dict(config=config, revision=revision, tasks=tasks, stages=stages, scenarios=scenarios)


def standardize(state, current=None, keep=None):
    """Calcula os cadastros padronizados sem gravar nada. `current` é o planejamento aprovado em uso.

    `keep` acrescenta trocas recusadas nesta revisão às já gravadas em `names_standard.keep`.
    """
    tally = Counter()
    stages = [data for _, _, data in state['stages']]
    kept = keep_set(state['config'].get('names_standard', {}).get('keep')) | set(keep or ())
    rules = Rules.build(state['config'], state['tasks'], stages, tally, kept)
    config = rules.settings(state['config'])
    tasks = {row['id']: new for row in state['tasks'] if (new := rules.task(row)) != row}
    changed, keys = [], Counter()
    for old_class, stage, data in state['stages']:
        new = rules.stage(data)
        keys[(fold(new['cls']), stage)] += 1
        if new != data:
            changed.append((old_class, stage, new))
    scenarios, quiet = {}, Rules(rules.maps, keep=kept)
    for owner, job in state['scenarios']:
        if isinstance(job.get('result'), dict):
            new = {**job, 'result': quiet.plan(job['result'])}
            if new != job:
                scenarios[owner] = new
    for (cls, stage), count in keys.items():
        if count > 1:
            rules.conflicts.append(f'A estrutura tem a etapa {stage} duplicada na classe {cls}, escrita com grafias '
                                   'diferentes. Exclua a duplicada em Estrutura e repita a padronização.')
    outcome = dict(rules=rules, keep=kept, config=config, tasks=tasks, stages=changed, scenarios=scenarios,
                   tally=tally, conflicts=sorted(set(rules.conflicts)), settings_changed=config != state['config'])
    if current is not None:
        counter = Counter()
        Rules(rules.maps, counter).plan(current)
        outcome['plan_changes'] = counter
    return outcome


def merges(state):
    """Nomes cadastrados com mais de uma grafia, que passam a ser um só."""
    stages = [data for _, _, data in state['stages']]
    vocabulary = vocabularies(state['config'], state['tasks'], stages)
    found = []
    for kind in KINDS:
        for key, counts in vocabulary[kind].spellings.items():
            if len(counts) > 1:
                found.append(dict(label=LABELS[kind], after=display_name(rank(counts)), before=sorted(counts)))
    return sorted(found, key=lambda row: (row['label'], fold(row['after'])))


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def pending(outcome, applied):
    """Há o que padronizar? Os planejamentos aprovados só contam enquanto a leitura padronizada não foi ligada."""
    return bool(outcome['tasks'] or outcome['stages'] or outcome['scenarios'] or outcome['settings_changed'] or
                (not applied and outcome.get('plan_changes')))


def summary(state, outcome, *, limit=400):
    """Prévia para conferência: cada troca com a quantidade de ocorrências, no mesmo formato da tela."""
    order = list(LABELS)
    changes = sorted(((kind, before, after, count) for (kind, before, after), count in outcome['tally'].items()),
                     key=lambda row: (order.index(row[0]), fold(row[1]), row[1]))
    plan = outcome.get('plan_changes') or Counter()
    return dict(
        changes=[dict(kind=kind, label=LABELS[kind], before=before, after=after, count=count)
                 for kind, before, after, count in changes[:limit]],
        hidden=max(0, len(changes) - limit),
        occurrences=sum(outcome['tally'].values()),
        records=dict(activities=len(outcome['tasks']), structure=len(outcome['stages']),
                     settings=outcome['settings_changed'], scenarios=len(outcome['scenarios'])),
        approved_plan=sum(plan.values()),
        merges=merges(state)[:limit],
        conflicts=outcome['conflicts'],
        applied=state['config'].get('names_standard', {}).get('applied', ''))


def identifiers(state):
    """Tudo o que a padronização jamais pode alterar."""
    resources = state['config'].get('resources', {})
    return dict(
        activities=sorted(row['id'] for row in state['tasks']),
        stages=sorted((fold(old), stage) for old, stage, _ in state['stages']),
        fleets=sorted(row['fleet'] for row in state['config'].get('equipment', [])),
        teams=sorted(row['id'] for row in resources.get('teams', [])),
        boxes=sorted(row['id'] for row in resources.get('boxes', [])),
        people=sorted(row['id'] for row in resources.get('people', [])),
        counts=[len(state['stages']), len(state['config'].get('equipment', [])), len(resources.get('absences', [])),
                len(resources.get('loans', [])), len(state['scenarios'])])


def apply(db, state, outcome, stamp):
    """Grava os cadastros padronizados e liga a leitura padronizada dos planejamentos aprovados."""
    config = dict(outcome['config'])
    previous = state['config'].get('names_standard', {}).get('maps', {})
    maps = {kind: {**previous.get(kind, {}), **outcome['rules'].maps[kind]} for kind in KINDS}
    config['names_standard'] = dict(version=VERSION, applied=stamp, maps=maps,
                                    keep=sorted([kind, before] for kind, before in outcome.get('keep', ())))
    agenda_storage.write_settings(db, (encode(config),))
    db.executemany('UPDATE activity SET data=? WHERE id=?', [(encode(row), key) for key, row in outcome['tasks'].items()])
    for old_class, stage, data in outcome['stages']:
        db.execute('UPDATE maintenance_structure SET class_name=?,data=? WHERE class_name=? AND stage=?',
                   (data['cls'], encode(data), old_class, stage))
    db.executemany('UPDATE planning_scenario SET data=? WHERE owner=?',
                   [(encode(job), owner) for owner, job in outcome['scenarios'].items()])


def verify(db, store, before):
    """Confere, ainda dentro da transação, que nada além de nomes mudou e que o resultado é estável."""
    after = survey(db, store)
    if identifiers(after) != identifiers(before):
        raise ValueError('A padronização alteraria identificadores ou quantidades de registros. Nada foi gravado.')
    again = standardize(after)
    if again['tasks'] or again['stages'] or again['scenarios'] or again['settings_changed'] or again['conflicts']:
        raise ValueError('O resultado da padronização não ficou estável. Nada foi gravado.')
    if db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
        raise ValueError('O banco falhou na verificação de integridade. Nada foi gravado.')
    return after
