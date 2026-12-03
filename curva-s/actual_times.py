"""Exportação dos intervalos registrados na execução de cada etapa."""

from collections import defaultdict
from datetime import date, datetime
from io import BytesIO
from statistics import median

from excel_preview import use_bundled_reader
from motor import STATES, after_record_time, record_time


DETAIL_HEADERS = (
    'Frota', 'Equipamento', 'Grupo', 'Classe', 'ID da etapa', 'Atividade', 'Setor', 'O.S.',
    'Situação', 'Início real', 'Fim real', 'Duração corrida (h)', 'Qualidade do tempo',
    'Duração aprovada (h)', 'Avanço (%)', 'Executantes informados', 'Executantes planejados',
    'Cadastro', 'Versão do apontamento',
)
DETAIL_WIDTHS = (16, 33, 22, 24, 14, 44, 22, 16, 20, 22, 22, 22, 30, 22, 15, 34, 34, 16, 22)


def recorded_value(value):
    if not value:
        return None
    try:
        stamp = record_time(value)
    except (ValueError, TypeError):
        return None
    return date.fromisoformat(stamp) if len(stamp) == 10 else datetime.fromisoformat(stamp)


def elapsed(record, start, end, clock):
    if (start and after_record_time(record['actual_start'], clock) or
            end and after_record_time(record['actual_end'], clock)):
        return None, 'Data futura'
    if record.get('status') != STATES[2]:
        return None, 'Atividade em aberto'
    if not start or not end:
        return None, 'Data ausente ou inválida'
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        return None, 'Horário incompleto'
    if end < start:
        return None, 'Fim anterior ao início'
    return (end - start).total_seconds() / 3600, 'Intervalo calculado'


def render(tasks, actual, baseline, config, observed):
    use_bundled_reader()
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook(write_only=True)
    fill = PatternFill('solid', fgColor='103E30')
    heading = Font(color='FFFFFF', bold=True)

    def append(sheet, values, header=False):
        cells = []
        for value in values:
            cell = WriteOnlyCell(sheet, value)
            if isinstance(value, str):
                cell.data_type = 's'
            elif isinstance(value, datetime):
                cell.number_format = 'dd/mm/yyyy hh:mm'
            elif isinstance(value, date):
                cell.number_format = 'dd/mm/yyyy'
            elif isinstance(value, float):
                cell.number_format = '0.00'
            if header:
                cell.fill, cell.font = fill, heading
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            cells.append(cell)
        sheet.append(cells)

    def sheet(name, headers, widths):
        page = workbook.create_sheet(name)
        page.freeze_panes = 'A2'
        page.row_dimensions[1].height = 32
        for column, width in enumerate(widths, start=1):
            page.column_dimensions[get_column_letter(column)].width = width
        append(page, headers, header=True)
        return page

    detail = sheet('Apontamentos', DETAIL_HEADERS, DETAIL_WIDTHS)
    summary_headers = ('Grupo', 'Classe', 'ID da etapa', 'Atividade', 'Setor', 'Apontamentos',
                       'Com duração', 'Mediana (h)', 'Média (h)', 'Menor (h)', 'Maior (h)')
    summary = sheet('Resumo por etapa', summary_headers, (22, 24, 14, 44, 22, 18, 18, 17, 17, 17, 17))
    criteria = sheet('Como ler', ('Campo', 'Critério'), (26, 115))

    planned = {row['id']: row for row in baseline['plan']['rows']} if baseline else {}
    people = {row['id']: row.get('name') or row['id'] for row in config['resources']['people']}

    def names(ids):
        return ', '.join(people.get(person, person) for person in (ids or [])) or None

    clock = observed.isoformat(timespec='minutes')
    samples = defaultdict(list)
    totals = defaultdict(int)
    count = 0
    for task in sorted(tasks, key=lambda row: (row['group'], row['class'], row['fleet'], row['stage'])):
        record = actual.get(task['id'])
        if not record:
            continue
        approved = planned.get(task['id'], {})
        start, end = (recorded_value(record.get(field)) for field in ('actual_start', 'actual_end'))
        hours, quality = elapsed(record, start, end, clock)
        title = task.get('activity') or approved.get('activity') or 'Etapa ' + task['stage']
        key = task['group'], task['class'], task['stage'], title, task['sector']
        totals[key] += 1
        if hours is not None:
            samples[key].append(hours)
        status = 'Pausada' if record.get('paused') and record.get('status') == STATES[1] else record.get('status')
        append(detail, (
            task['fleet'], task['equipment'], *key, task.get('os'), status, start, end, hours, quality,
            approved.get('duration'), record.get('pct'), names(record.get('people')), names(approved.get('people')),
            'Arquivado' if task.get('archived') else 'Ativo', record.get('version'),
        ))
        count += 1

    for key, total in sorted(totals.items()):
        values = samples[key]
        stats = (median(values), sum(values) / len(values), min(values), max(values)) if values else (None,) * 4
        append(summary, (*key, total, len(values), *stats))
    detail.auto_filter.ref = f'A1:{get_column_letter(len(DETAIL_HEADERS))}{count + 1}'
    summary.auto_filter.ref = f'A1:{get_column_letter(len(summary_headers))}{len(totals) + 1}'

    for item in (
        ('Safra', config.get('season')),
        ('Exportado em (Brasília)', observed),
        ('Plano aprovado usado', baseline['id'] if baseline else 'Sem plano aprovado'),
        ('Abrangência', 'Último apontamento gravado de cada etapa cadastrada, incluindo arquivadas.'),
        ('Duração corrida', 'Fim real menos início real em horas. Inclui esperas, pausas, noites e dias sem expediente.'),
        ('Duração corrida e HH', 'Este arquivo exporta tempo decorrido. Consulte o histórico de executantes da etapa para HH úteis rastreadas e sua cobertura.'),
        ('Duração aprovada', 'Duração planejada da etapa, em horas produtivas do plano, em uma unidade diferente da duração corrida.'),
        ('Linhas sem duração', 'Atividades abertas, datas futuras ou registros sem início e fim completos ficam sem duração.'),
        ('Resumo', 'Média e mediana usam apenas durações calculadas. Confira o tamanho da amostra antes de revisar a próxima reforma.'),
        ('Execução', 'Executantes informados são os gravados no apontamento. Executantes planejados vêm do plano aprovado atual.'),
        ('Fila offline', 'Registros que aguardam envio no aparelho aparecem só depois da gravação no servidor.'),
    ):
        append(criteria, item)
    with BytesIO() as output:
        workbook.save(output)
        return output.getvalue()
