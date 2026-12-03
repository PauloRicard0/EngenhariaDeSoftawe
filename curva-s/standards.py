"""Padrões de informação dos cadastros.

Formulários, importação por Excel e o console passam pelas mesmas regras. Cada valor
cadastrado é gravado com uma única grafia. Assim "Eletrica", "ELÉTRICA " e "Elétrica"
deixam de ser três setores diferentes. As etapas, as equipes e os boxes dependem de
comparações exatas para se encontrarem, então uma grafia divergente apareceria no
planejamento como "sem equipe compatível".

Regras:
* Espaços repetidos, quebras de linha e caracteres invisíveis são removidos.
* Uma chave (frota, etapa, box, equipe, matrícula) não usa os delimitadores `| , ; [ ]`,
  que separam predecessoras e regras de dependência.
* Um valor que difere de um cadastro existente só em maiúsculas, acentos ou espaços
  assume a grafia já cadastrada.
* Datas aceitam DD/MM/AAAA e AAAA-MM-DD e são gravadas como AAAA-MM-DD.
* Turnos aceitam 07:30-11:30, 7h30 às 11h30 e variações, e são gravados como HH:MM.
* Escalas de revezamento são gravadas como `5x1`: dias trabalhados, `x`, dias de folga.
  Cada escala tem o primeiro dia de trabalho do ciclo, que fixa em que dia ela começa.
* Ausências (férias, atestado, licença) têm executante, tipo e período fechado.
* Nomes de setor, grupo, classe, tipo de recurso, equipe e box usam Title Case: "CALDEIRARIA" e
  "caldeiraria" viram "Caldeiraria". Equipamento, sistema e atividade só mudam quando estão
  inteiros em maiúsculas ou em minúsculas. Siglas de até três letras e códigos com número
  (TR-204, 6110J) ficam como foram digitados.
"""
from collections import Counter, defaultdict
from datetime import date
from difflib import get_close_matches
import re
import unicodedata

MAX_ID = 40       # frota, etapa, box, equipe e matrícula
MAX_NAME = 80     # classe, grupo, setor, nome de pessoa e de box
MAX_TEXT = 160    # equipamento, sistema e atividade

ABSENCE_KINDS = ('Férias', 'Atestado médico', 'Licença', 'Folga compensatória', 'Treinamento', 'Outro')
MAX_SCALE_DAYS = 30     # dias trabalhados e dias de folga de cada escala

SECTORS = ('Lubrificação', 'Mecânica', 'Estrutural/Caldeiraria', 'Rodante/Borracharia',
           'Elétrica', 'Ar-condicionado', 'Pintura')

_INVISIBLE = re.compile('[\u0000-\u0008\u000b-\u001f\u007f-\u009f​-‏ -‮⁠﻿]')
_SPACES = re.compile(r'\s+')
_SEPARATORS = re.compile(r'\s*([/\-–—])\s*')
_DELIMITERS = re.compile(r'[|\[\];,]')
_ISO_DAY = re.compile(r'(\d{4})-(\d{1,2})-(\d{1,2})')
_BR_DAY = re.compile(r'(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})')
_CLOCK = r'(\d{1,2})\s*(?:[:hH]\s*(\d{2})?)?'
_SHIFT = re.compile(rf'{_CLOCK}\s*(?:-|–|—|a|às|as|até|ate)\s*{_CLOCK}', re.IGNORECASE)


def squash(value):
    """Texto em NFC, sem caracteres invisíveis e com espaços únicos."""
    text = unicodedata.normalize('NFC', '' if value is None else str(value))
    return _SPACES.sub(' ', _INVISIBLE.sub('', text.replace(' ', ' '))).strip()


def fold(value):
    """Chave para comparar sem diferenciar maiúsculas, acentos e espaços ao redor de / e -."""
    text = unicodedata.normalize('NFKD', squash(value))
    text = ''.join(char for char in text if not unicodedata.combining(char)).casefold()
    return _SEPARATORS.sub(r'\1', text)


SPECIALTY_ALIASES = {
    'borracharia': 'Rodante/Borracharia',
    'rodante/borracharia': 'Rodante/Borracharia',
    'caldeiraria': 'Estrutural/Caldeiraria',
    'estrutural/caldeiraria': 'Estrutural/Caldeiraria',
}


def specialty_name(value):
    """Une os nomes curtos de duas especialidades aos rótulos padrão do PCM."""
    return SPECIALTY_ALIASES.get(fold(value), value)


_CONNECTIVES = frozenset({'a', 'as', 'ao', 'aos', 'com', 'da', 'das', 'de', 'do', 'dos', 'e', 'em', 'na', 'nas',
                          'no', 'nos', 'o', 'os', 'para', 'por', 'sem'})
_SHORT_WORDS = frozenset({'ar', 'box', 'gas', 'kit', 'mao', 'nao', 'pa', 'pe', 'sao', 'uso', 'via'})   # palavras, não siglas


def _letters(part):
    return [char for char in part if char.isalpha()]


def _capitalize_first(part):
    for index, char in enumerate(part):
        if char.isalpha():
            return part[:index] + char.upper() + part[index + 1:]
    return part


def _capitalize(part):
    """Primeira letra em maiúscula e o resto em minúscula, ignorando aspas e parênteses iniciais."""
    return _capitalize_first(part.lower())


def _is_acronym(part, letters):
    """Até três letras, sem acento, e que não seja uma palavra comum, é sigla: MB, TI, CKD."""
    return len(letters) <= 3 and part.isascii() and fold(part) not in _SHORT_WORDS and fold(part) not in _CONNECTIVES


def _title_piece(piece, starts):
    letters = _letters(piece)
    if not letters or any(char.isdigit() for char in piece):
        return piece
    if not starts and fold(piece) in _CONNECTIVES:
        return piece.lower()
    if piece.isupper():
        return piece if _is_acronym(piece, letters) else _capitalize(piece)
    if piece.islower():
        return _capitalize_first(piece)
    return piece


def _title_word(word, first):
    """Uma palavra sem espaços. Cada trecho depois de `/` começa uma palavra nova."""
    pieces = []
    for slash_index, piece in enumerate(word.split('/')):
        head, *tail = piece.split('-')
        # Depois do hífen o nome continua em minúsculas: "Ar-condicionado", "Pós-venda".
        rest = [part.lower() if part.isupper() and len(_letters(part)) > 3 and not any(c.isdigit() for c in part)
                else part for part in tail]
        pieces.append('-'.join([_title_piece(head, first and slash_index == 0 or slash_index > 0), *rest]))
    return '/'.join(pieces)


def _uniform_case(text):
    letters = _letters(text)
    return bool(letters) and (all(char.isupper() for char in letters) or all(char.islower() for char in letters))


def _sentence(text):
    shout = all(char.isupper() for char in _letters(text))
    words = []
    for word in text.split(' '):
        letters = _letters(word)
        if not letters or any(char.isdigit() for char in word):
            words.append(word)
        elif shout and word.isupper() and _is_acronym(word, letters):
            words.append(word)
        else:
            words.append(word.lower())
    result = ' '.join(words)
    return _capitalize_first(result)


def display_name(value, style='category'):
    """Nome no padrão de caixa do sistema.

    * `category`: setor, grupo, classe, tipo de recurso, equipe e box. Title Case, com conectivos
      em minúsculas, como em "Equipe de Caldeiraria" e "Estrutural/Caldeiraria".
    * `title`: igual a `category`, mas só quando o texto está inteiro em maiúsculas ou em minúsculas.
      Usado em equipamentos, onde marcas como "John Deere" já vêm certas.
    * `sentence`: primeira letra maiúscula e o resto minúsculo, também só em texto uniforme.
      Usado em sistema e atividade.
    A função é idempotente e nunca altera números, códigos nem siglas de até três letras.
    """
    text = squash(value)
    if not text:
        return ''
    if style != 'category':
        if not _uniform_case(text):
            return text
        if style == 'sentence':
            return _sentence(text)
    text = re.sub(r'\s*/\s*', '/', text)
    return ' '.join(_title_word(word, index == 0) for index, word in enumerate(text.split(' ')))


# Padronização geral: palavras do dia a dia da oficina que costumam chegar sem acento de sistemas e planilhas.
# A chave é a palavra sem acento e em minúsculas; o valor é a grafia correta. Só palavras sem ambiguidade entram aqui
# (nada de "e"/"é", "esta"/"está"). Vale para nomes descritivos e nomes de pessoas; códigos e siglas não mudam.
ACCENTED_WORDS = {word: correct for correct in (
    'agrícola', 'agrícolas', 'hidráulica', 'hidráulicas', 'hidráulico', 'hidráulicos', 'elétrica', 'elétricas',
    'elétrico', 'elétricos', 'mecânica', 'mecânicas', 'mecânico', 'mecânicos', 'máquina', 'máquinas', 'caminhão',
    'caminhões', 'irrigação', 'lubrificação', 'rodoviário', 'rodoviários', 'rodoviária', 'rodoviárias', 'veículo',
    'veículos', 'inspeção', 'inspeções', 'manutenção', 'manutenções', 'serviço', 'serviços', 'climatização',
    'transmissão', 'suspensão', 'direção', 'peça', 'peças', 'pneumático', 'pneumáticos', 'automação', 'operação',
    'produção', 'aplicação', 'vinhaça', 'calcário', 'logística', 'mecanização', 'colheita', 'pulverização',
    'adubação', 'fertirrigação', 'motocicleta', 'motocicletas', 'automóvel', 'automóveis', 'reboque', 'implementos',
    'borracharia', 'caldeiraria', 'pintura', 'soldagem', 'usinagem', 'tornearia', 'elétrica/mecânica', 'área',
    'áreas', 'indústria', 'indústrias', 'prédio', 'prédios', 'balança', 'balanças', 'fábrica', 'pátio', 'galpão', 'galpões', 'escritório', 'almoxarifado', 'preparação', 'revisão', 'reparação',
    'reforma', 'corretiva', 'preventiva', 'preditiva', 'emergência', 'estrutural', 'estruturais', 'diesel',
    'câmbio', 'freio', 'freios', 'cabine', 'chassi', 'pneu', 'pneus', 'esteira', 'esteiras', 'bomba', 'bombas',
    'ônibus', 'micro-ônibus', 'trator', 'tratores', 'pá', 'carregadeira', 'colhedora', 'colhedoras',
    'transbordo', 'transbordos', 'caminhonete', 'caminhonetes', 'utilitário', 'utilitários', 'apoio', 'técnico',
    'técnicos', 'técnica', 'técnicas', 'ar-condicionado', 'eletrônica', 'eletrônico', 'instrumentação',
    # Nomes próprios frequentes que perdem o acento em sistemas de RH.
    'joão', 'josé', 'antônio', 'sebastião', 'márcio', 'fábio', 'flávio', 'cláudio', 'cláudia', 'vinícius',
    'lúcio', 'túlio', 'otávio', 'sérgio', 'rogério', 'aurélio', 'mário', 'júlio', 'júlia', 'lúcia', 'luís',
    'inácio', 'ângelo', 'ângela', 'mônica', 'patrícia', 'fátima', 'conceição', 'simões', 'magalhães',
    'guimarães', 'gonçalves', 'brandão', 'falcão', 'leão', 'romão', 'adão', 'estêvão', 'tomás', 'nicolás',
    'césar', 'vitória', 'aparecida', 'conceição', 'damião', 'cícero', 'hélio', 'élio', 'emílio', 'cecília',
    'vivência', 'convivência', 'cássio', 'márcia', 'lázaro', 'própria', 'próprias', 'próprio', 'próprios', 'número', 'código', 'letícia', 'jéssica', 'mércia', 'glória', 'irmão', 'assunção', 'ribeirão', 'são', 'não', 'mão',
) for word in [''.join(c for c in __import__('unicodedata').normalize('NFKD', correct)
                       if not __import__('unicodedata').combining(c))]}


def _match_case(model, word):
    """Aplica à grafia correta a caixa da palavra original (MAIÚSCULAS, Iniciais ou minúsculas)."""
    letters = _letters(model)
    if letters and all(char.isupper() for char in letters):
        return word.upper()
    if letters and letters[0].isupper():
        return _capitalize_first(word)
    return word


def accentuate(value):
    """Acentua as palavras conhecidas sem mudar a caixa do texto. Idempotente; números, códigos e siglas ficam iguais."""
    text = squash(value)
    if not text:
        return text

    def fix(match):
        word = match.group(0)
        plain = ''.join(c for c in unicodedata.normalize('NFKD', word) if not unicodedata.combining(c)).casefold()
        correct = ACCENTED_WORDS.get(plain)
        if not correct or correct == word.casefold():
            return word
        return _match_case(word, correct)
    return re.sub(r"[^\W\d_]+", fix, text)


_TEAM_PREFIX = re.compile(r'^(?:ofc|ofic|oficina|eq|equipe|team)[_\-.]+', re.IGNORECASE)


def team_name_from_id(team_id):
    """Nome de exibição sugerido a partir do código da equipe: OFC_IMPLEMENTOS_RODOVIARIOS → Implementos Rodoviários.

    O código continua sendo o identificador (pessoas, planos e apontamentos o referenciam); este é só o nome mostrado.
    """
    text = squash(team_id)
    stripped = _TEAM_PREFIX.sub('', text) or text
    words = re.sub(r'[_]+', ' ', stripped)
    return accentuate(display_name(words))


def person_name(value):
    """Nome de pessoa: Iniciais Maiúsculas, conectivos (da, de, dos, e) em minúsculas e acentos dos nomes comuns.

    Só mexe em nomes escritos inteiros em maiúsculas ou em minúsculas; um nome já digitado com caixa mista fica.
    """
    text = squash(value)
    if not text or any(char.isdigit() for char in text):
        return text
    if _uniform_case(text):
        words = []
        for index, word in enumerate(text.split(' ')):
            lower = word.lower()
            words.append(lower if index and fold(lower) in {'da', 'das', 'de', 'do', 'dos', 'e'} else
                         '-'.join(_capitalize(part) for part in lower.split('-')))
        text = ' '.join(words)
    return accentuate(text)


def accent_count(text):
    return sum(char != unicodedata.normalize('NFKD', char)[0] for char in text)


class Vocabulary:
    """Grafias já cadastradas. Quando há variações, vale a mais usada e, no empate, a acentuada."""

    def __init__(self, values=()):
        self.spellings = defaultdict(Counter)
        self.words = {}
        self.add(*values)

    def add(self, *values):
        for value in values:
            text = squash(value)
            if text:
                self.spellings[fold(text)][text] += 1
        for key, counts in self.spellings.items():
            self.words[key] = min(counts, key=lambda text: (-counts[text], -accent_count(text), text))

    def canonical(self, value):
        text = squash(value)
        return self.words.get(fold(text), text)

    def knows(self, value):
        return fold(value) in self.words

    def suggest(self, value):
        """Grafia cadastrada mais parecida, para orientar quem digitou algo diferente."""
        close = get_close_matches(fold(value), list(self.words), n=1, cutoff=.78)
        return self.words[close[0]] if close else None

    def __iter__(self):
        return iter(sorted(self.words.values(), key=fold))

    def __len__(self):
        return len(self.words)


def text(value, label, *, limit=MAX_NAME, required=True, vocabulary=None, style=None):
    """Texto de exibição com limite de tamanho. Um nome já cadastrado mantém a grafia guardada.

    `style` (`category`, `title` ou `sentence`) aplica o padrão de caixa a um nome novo.
    """
    result = squash(value)
    if not result:
        if required:
            raise ValueError(f'Informe {label}.')
        return ''
    if len(result) > limit:
        raise ValueError(f'Use até {limit} caracteres em {label}.')
    if vocabulary is not None and vocabulary.knows(result):
        return vocabulary.canonical(result)
    return display_name(result, style) if style else result


def key(value, label, *, limit=MAX_ID, upper=False, vocabulary=None, check_delimiters=True):
    """Chave de cadastro. Sem delimitadores, até `limit` caracteres, uma grafia por frota ou box."""
    result = text(value, label, limit=limit)
    if check_delimiters and _DELIMITERS.search(result):
        raise ValueError(f'Não use | , ; [ ] em {label}. Esses símbolos separam predecessoras.')
    if vocabulary is not None and vocabulary.knows(result):
        return vocabulary.canonical(result)
    return result.upper() if upper else result


def day(value, label='a data'):
    """Converte DD/MM/AAAA ou AAAA-MM-DD para AAAA-MM-DD. Vazio permanece vazio."""
    result = squash(value)
    if not result:
        return ''
    iso = _ISO_DAY.fullmatch(result)
    br = _BR_DAY.fullmatch(result)
    try:
        if iso:
            year, month, number = map(int, iso.groups())
        elif br:
            number, month, year = map(int, br.groups())
        else:
            raise ValueError()
        return date(year, month, number).isoformat()
    except ValueError:
        raise ValueError(f'Informe {label} no formato DD/MM/AAAA.') from None


def days(values, label='os feriados'):
    """Lista de datas únicas e ordenadas em AAAA-MM-DD."""
    return sorted({day(value, label) for value in values if squash(value)})


def shift(value):
    """Turno `[início, fim]` em HH:MM a partir de textos como 07:30-11:30 ou 7h30 às 11h30."""
    match = _SHIFT.fullmatch(squash(value))
    if not match:
        raise ValueError('Informe cada turno como 07:30-11:30, um por linha.')
    first_hour, first_minute, last_hour, last_minute = match.groups()
    clock = []
    for index, (hour, minute) in enumerate(((first_hour, first_minute), (last_hour, last_minute))):
        hour, minute = int(hour), int(minute or 0)
        if hour > 23 or minute > 59:
            if index != 1 or (hour, minute) != (24, 0):
                raise ValueError('Informe horários entre 00:00 e 23:59. Use 24:00 somente na saída.')
        clock.append(f'{hour:02d}:{minute:02d}')
    return clock


def shifts(rows):
    """Turnos em HH:MM a partir de um texto com um turno por linha ou de uma lista."""
    result = []
    for line in rows.splitlines() if isinstance(rows, str) else rows:
        line = '-'.join(line) if isinstance(line, (list, tuple)) else line
        if squash(line):
            result.append(shift(line))
    return result


def validate_shift_periods(periods):
    """Validate recurring periods in start order, including their next-day portions."""
    from work_periods import DAY_MINUTES, duration_minutes, minute
    civil = []
    previous = -1
    for entry in periods:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError('Informe entrada e saída de cada período em HH:MM.')
        first, last = entry
        if not isinstance(first, str) or not isinstance(last, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', first) or not re.fullmatch(r'(?:(?:[01]\d|2[0-3]):[0-5]\d|24:00)', last):
            raise ValueError('Informe entrada e saída em HH:MM. Use 24:00 somente na saída.')
        start = minute(first)
        if first == last:
            raise ValueError('Entrada e saída iguais. Para um dia completo, use 00:00–24:00.')
        if start <= previous:
            raise ValueError('Ordene os períodos pelo horário de entrada, sem repetir a entrada.')
        finish = start + duration_minutes(first, last)
        civil.append((start, min(DAY_MINUTES, finish)))
        if finish > DAY_MINUTES:
            civil.append((0, finish - DAY_MINUTES))
        previous = start
    ordered = sorted(civil)
    if any(end > next_start for (_, end), (next_start, _) in zip(ordered,ordered[1:])):
        raise ValueError('Os períodos de trabalho se sobrepõem. Confira também as horas após a meia-noite.')


_SCALE = re.compile(r'(\d{1,2})\s*[xX×]\s*(\d{1,2})')


def scale(value):
    """Escala `NxM` (N dias de trabalho e M de folga) como `5x1`. Vazio significa o calendário da oficina."""
    result = squash(value)
    if not result:
        return ''
    match = _SCALE.fullmatch(result)
    if match:
        work, rest = map(int, match.groups())
        if 1 <= work <= MAX_SCALE_DAYS and 1 <= rest <= MAX_SCALE_DAYS:
            return f'{work}x{rest}'
    raise ValueError(f'Informe a escala como dias trabalhados x dias de folga, de 1 a {MAX_SCALE_DAYS}. Ex.: 5x1 ou 4x2.')


def scale_days(value):
    """`(trabalho, folga)` de uma escala já padronizada."""
    work, rest = value.split('x')
    return int(work), int(rest)


def clock_text(period):
    """Turno `[início, fim]` no formato do formulário, 07:30-11:30."""
    return '-'.join(period)


def unique_list(values, vocabulary=None):
    """Lista sem repetições, na ordem original, com a grafia cadastrada."""
    result = {}
    for value in values:
        item = squash(value)
        if item:
            item = vocabulary.canonical(item) if vocabulary is not None else item
            result.setdefault(fold(item), item)
    return list(result.values())


def class_names(config, structure=(), tasks=()):
    """Classes operacionais já conhecidas, de equipamentos, estrutura, atividades e janelas."""
    boxes = config.get('resources', {}).get('boxes', [])
    return Vocabulary([*(row['class'] for row in config.get('equipment', [])),
                       *(row['class'] for row in tasks), *(row['cls'] for row in structure),
                       *config.get('class_rules', {}), *(name for box in boxes for name in box.get('classes', ()))])


def team_groups(team):
    return [name for part in squash(team.get('group')).split(';') if (name := part.strip())]


def group_names(config, tasks=()):
    teams = config.get('resources', {}).get('teams', [])
    return Vocabulary([*(row['group'] for row in config.get('equipment', [])), *(row['group'] for row in tasks),
                       *(rule['group'] for rule in config.get('class_rules', {}).values() if rule.get('group')),
                       *(name for team in teams for period in [team, *team.get('periods', ())]
                         for name in team_groups(period))])


def sector_names(config, structure=(), tasks=()):
    resources = config.get('resources', {})
    teams = resources.get('teams', [])
    return Vocabulary([*SECTORS, *(team.get('origin', '') for team in teams),
                       *(skill for team in teams for skill in team.get('skills', ())),
                       *(skill for person in resources.get('people', []) for skill in person.get('skills', ())),
                       *(row['sector'] for row in structure), *(row['sector'] for row in tasks)])


def kind_names(config, tasks=()):
    """Tipos de recurso já cadastrados, nos boxes e nas atividades."""
    return Vocabulary(['Principal', *(box.get('kind', '') for box in config.get('resources', {}).get('boxes', [])),
                       *(row.get('resource', '') for row in tasks)])


def registered(vocabulary, value, style='category', incoming=None):
    """Grafia já cadastrada. Se o nome é novo, usa a grafia mais frequente do envio e o padrão de caixa."""
    result = squash(value)
    if not result:
        return ''
    if vocabulary is not None and vocabulary.knows(result):
        return vocabulary.canonical(result)
    return display_name(incoming.canonical(result) if incoming is not None else result, style)


def normalize_resources(resources, classes=(), known=None):
    """Aplica os padrões a equipes, executantes, boxes, cessões e ausências antes da validação.

    `classes` e `known` trazem os nomes já cadastrados (setores, grupos, classes e tipos de recurso).
    Um nome já cadastrado mantém sua grafia, para a correspondência exata do motor continuar valendo.
    Um nome novo é gravado no padrão de caixa.
    """
    known = known or {}
    teams = [dict(row) for row in resources.get('teams', [])]
    people = [dict(row) for row in resources.get('people', [])]
    boxes = [dict(row) for row in resources.get('boxes', [])]
    loans = [dict(row) for row in resources.get('loans', [])]
    absences = [dict(row) for row in resources.get('absences', [])]
    sectors = Vocabulary([*SECTORS, *(team.get('origin', '') for team in teams),
                          *(skill for team in teams for skill in team.get('skills', ()))])
    kinds = Vocabulary(['Principal', *(box.get('kind', '') for box in boxes)])
    known_classes = Vocabulary([*classes, *(name for box in boxes for name in box.get('classes', ()))])
    team_classes = known.get('classes') or Vocabulary(classes)
    team_ids = Vocabulary(squash(team.get('id')) for team in teams)

    def sector(value):
        return registered(known.get('sectors'), value, 'category', sectors)

    def group(value):
        return registered(known.get('groups'), value, 'category')

    def coverage(record, field):
        values = record[field]
        if not isinstance(values, list) or any(not isinstance(name, str) or not squash(name) for name in values):
            raise ValueError('Selecione as classes atendidas no cadastro.')
        return unique_list(team_classes.canonical(name) for name in values)

    for team in teams:
        team['id'] = key(team.get('id'), 'a identificação da equipe')
        if team.get('name') is not None:
            team['name'] = text(team['name'], 'o nome de exibição da equipe', required=False)
            if not team['name']:
                del team['name']
        if 'origin' in team:
            team['origin'] = sector(text(team['origin'], 'o setor de origem', required=False))
        if isinstance(team.get('skills'), list):
            team['skills'] = unique_list(sector(skill) for skill in team['skills'])
        if team.get('group'):
            team['group'] = '; '.join(unique_list(group(name) for name in team_groups(team)))
        if 'classes' in team:
            team['classes'] = coverage(team, 'classes')
        if 'class_capacity' in team:
            limits = team['class_capacity']
            if not isinstance(limits, dict) or any(not squash(name) or type(limit) is not int or limit < 1
                                                  for name, limit in limits.items()):
                raise ValueError('Informe limites inteiros positivos para as classes da equipe.')
            normalized = {}
            for name, limit in limits.items():
                classification = team_classes.canonical(name)
                normalized[classification] = min(limit, normalized.get(classification, limit))
            team['class_capacity'] = normalized
        for period in team.get('periods', ()):
            if 'origin' in period:
                period['origin'] = sector(text(period['origin'], 'o setor de origem', required=False))
            if period.get('group'):
                period['group'] = '; '.join(unique_list(group(name) for name in team_groups(period)))
    for person in people:
        person['id'] = key(person.get('id'), 'a matrícula')
        if 'skills' in person:
            skills = person['skills']
            if not isinstance(skills, list) or any(not isinstance(skill, str) for skill in skills):
                raise ValueError('Informe as especialidades do executante como uma lista de nomes.')
            person['skills'] = unique_list(sector(text(skill, 'a especialidade do executante')) for skill in skills)
        for field in ('classes', 'secondary_classes'):
            if field in person:
                person[field] = coverage(person, field)
        if set(person.get('classes', ())) & set(person.get('secondary_classes', ())):
            raise ValueError('Uma classe só pode ser principal ou de apoio para o mesmo executante.')
        if person.get('name') is not None:
            person['name'] = text(person['name'], 'o nome', required=False)
        person['team'] = team_ids.canonical(person.get('team'))
        if 'assignments' in person:
            person['assignments'] = [{**row, 'team': team_ids.canonical(row.get('team'))}
                                     for row in person['assignments']]
        if 'shift_id' in person:
            from shift_catalog import identifier
            person['shift_id'] = identifier(person['shift_id'])
        raw_windows = person.pop('shifts', None)
        if raw_windows:
            if not isinstance(raw_windows, (str, list)) or isinstance(raw_windows,list) and any(not isinstance(w,str) and not (isinstance(w,list) and len(w)==2 and all(isinstance(t,str) for t in w)) for w in raw_windows):
                raise ValueError('Informe os períodos de trabalho, um por linha.')
            windows = shifts(raw_windows)
            if len(windows)>24:
                raise ValueError('Informe até 24 períodos de trabalho individuais.')
            validate_shift_periods(windows)
            if windows:
                person['shifts'] = windows
        pattern, first = scale(person.get('scale')), day(person.get('cycle_start'), 'o primeiro dia de trabalho do ciclo')
        person.pop('scale', None)
        person.pop('cycle_start', None)
        if pattern:
            if not first:
                raise ValueError(f"Informe o primeiro dia de trabalho do ciclo da escala {pattern} de {person['id']}.")
            person.update(scale=pattern, cycle_start=first)
    for box in boxes:
        box['id'] = key(box.get('id'), 'a identificação do box')
        if box.get('name') is not None:
            box['name'] = text(box['name'], 'o nome do box', required=False, style='title')
        box['kind'] = registered(known.get('kinds'), text(box.get('kind'), 'o tipo de recurso', required=False),
                                 'category', kinds)
        if isinstance(box.get('classes'), list):
            box['classes'] = unique_list(registered(Vocabulary(classes) if classes else None, name, 'category', known_classes)
                                         for name in box['classes'])
    for loan in loans:
        loan['team'] = team_ids.canonical(loan.get('team'))
        loan['person'] = squash(loan.get('person'))
    person_ids = Vocabulary(person['id'] for person in people)
    kinds_of_absence = Vocabulary([*ABSENCE_KINDS, *(row.get('kind', '') for row in absences)])
    for absence in absences:
        absence['person'] = person_ids.canonical(squash(absence.get('person')))
        absence['kind'] = text(absence.get('kind') or 'Férias', 'o tipo da ausência', vocabulary=kinds_of_absence)
        absence['start'] = day(absence.get('start'), 'o primeiro dia da ausência')
        absence['end'] = day(absence.get('end'), 'o último dia da ausência')
        if not absence['start'] or not absence['end']:
            raise ValueError('Informe o primeiro e o último dia da ausência.')
    absences.sort(key=lambda row: (row['start'], row['end'], fold(row['person'])))
    return dict(resources, teams=teams, people=people, boxes=boxes, loans=loans, absences=absences)


def normalize_calendar(calendar):
    """Datas de feriados em AAAA-MM-DD, únicas e ordenadas, e turnos em HH:MM."""
    result = dict(calendar)
    if result.get('open_24h') is False:
        del result['open_24h']
    result['holidays'] = days(calendar.get('holidays', ()))
    result['shifts'] = shifts(calendar.get('shifts', ()))
    return result
