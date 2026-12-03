"""PDF do relatório semanal, escrito só com a biblioteca padrão (a instalação Windows não tem pacotes extras).

Usa as fontes Helvetica e Helvetica-Bold que todo leitor de PDF já traz, em WinAnsi (cp1252), o que cobre os acentos do
português. As larguras vêm da tabela padrão da Helvetica; letras acentuadas têm a largura da letra sem acento.
"""
import unicodedata
import zlib
from datetime import date

import report
import targets

WIDTH, HEIGHT, MARGIN = 595.28, 841.89, 40.0
INK, MUTED, LINE, PANEL = (0.11, 0.13, 0.17), (0.42, 0.46, 0.52), (0.85, 0.87, 0.90), (0.96, 0.97, 0.98)
BLUE, GREEN, AMBER, RED, GREY = (0.12, 0.37, 0.80), (0.09, 0.55, 0.32), (0.76, 0.48, 0.03), (0.78, 0.16, 0.16), (0.55, 0.58, 0.63)
TONE = dict(ok=GREEN, attention=AMBER, critical=RED, stale=GREY)

_REGULAR = (278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556,
            278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667,
            611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833,
            556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584)
_BOLD = (278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556,
         333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667,
         611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889,
         611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584)
_REPLACE = {'−': '-', '→': '->', '≥': '>=', '≤': '<=', '“': '"', '”': '"', '’': "'", '‘': "'", ' ': ' '}


def clean(text):
    return ''.join(_REPLACE.get(char, char) for char in str(text))


def text_width(text, size, bold=False):
    table = _BOLD if bold else _REGULAR
    total = 0
    for char in clean(text):
        base = unicodedata.normalize('NFD', char)[0]
        code = ord(base)
        total += table[code - 32] if 32 <= code <= 126 else 556
    return total * size / 1000


def fit(text, size, width, bold=False):
    text = clean(text)
    if text_width(text, size, bold) <= width:
        return text
    while text and text_width(text + '…', size, bold) > width:
        text = text[:-1]
    return text.rstrip() + '…'


def wrap(text, size, width, bold=False):
    lines, current = [], ''
    for word in clean(text).split():
        trial = (current + ' ' + word).strip()
        if current and text_width(trial, size, bold) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    return lines + [current] if current else lines


def _string(text):
    raw = clean(text).encode('cp1252', 'replace')
    return b'(' + raw.replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)') + b')'


def _color(rgb):
    return ('%.3f %.3f %.3f' % rgb).encode()


class Document:
    """Páginas A4 em retrato; as coordenadas usam a origem no canto superior esquerdo e crescem para baixo."""

    def __init__(self, title):
        self.title = title
        self.pages = []
        self.ops = None
        self.y = 0.0

    def new_page(self):
        self.ops = []
        self.pages.append(self.ops)
        self.y = MARGIN + 14
        return self.ops

    def ensure(self, height):
        if self.ops is None or self.y + height > HEIGHT - MARGIN - 18:
            self.new_page()

    def text(self, x, y, value, size=9, bold=False, color=INK, align='left', width=None):
        value = fit(value, size, width, bold) if width else clean(value)
        if align == 'right':
            x -= text_width(value, size, bold)
        elif align == 'center':
            x -= text_width(value, size, bold) / 2
        self.ops.append(b'BT /F%d %.2f Tf %s rg %.2f %.2f Td ' % (2 if bold else 1, size, _color(color), x, HEIGHT - y)
                        + _string(value) + b' Tj ET')

    def rect(self, x, y, w, h, fill=None, stroke=None, line=0.6):
        parts = []
        if fill:
            parts.append(_color(fill) + b' rg')
        if stroke:
            parts.append(_color(stroke) + b' RG %.2f w' % line)
        parts.append(b'%.2f %.2f %.2f %.2f re' % (x, HEIGHT - y - h, w, h))
        parts.append(b'B' if fill and stroke else b'f' if fill else b'S')
        self.ops.append(b' '.join(parts))

    def line(self, x1, y1, x2, y2, color=LINE, width=0.6, dash=None):
        pattern = b'[%d %d] 0 d' % dash if dash else b'[] 0 d'
        self.ops.append(b'%s %s RG %.2f w %.2f %.2f m %.2f %.2f l S [] 0 d' % (pattern, _color(color), width, x1, HEIGHT - y1, x2, HEIGHT - y2))

    def polyline(self, points, color, width=1.4):
        if len(points) < 2:
            return
        path = b' '.join(b'%.2f %.2f %s' % (x, HEIGHT - y, b'm' if index == 0 else b'l') for index, (x, y) in enumerate(points))
        self.ops.append(b'1 J 1 j %s RG %.2f w %s S' % (_color(color), width, path))

    def heading(self, value, note=''):
        self.ensure(46)
        self.y += 10
        self.text(MARGIN, self.y + 9, value, 12, True)
        if note:
            self.text(WIDTH - MARGIN, self.y + 9, note, 8, False, MUTED, 'right')
        self.y += 20
        self.line(MARGIN, self.y, WIDTH - MARGIN, self.y)
        self.y += 6

    def paragraph(self, value, size=9, color=INK, bold=False, gap=2):
        for part in wrap(value, size, WIDTH - 2 * MARGIN, bold):
            self.ensure(size + gap + 2)
            self.text(MARGIN, self.y + size, part, size, bold, color)
            self.y += size + gap + 1

    def finish(self):
        objects = []                      # corpo de cada objeto, na ordem dos números (1 = catálogo)
        count = len(self.pages)
        first = 6                         # 1 catálogo, 2 páginas, 3 e 4 fontes, 5 informações; depois, página e conteúdo por página
        kids = ' '.join(f'{first + 2 * index} 0 R' for index in range(count)).encode()
        objects.append(b'<< /Type /Catalog /Pages 2 0 R >>')
        objects.append(b'<< /Type /Pages /Kids [' + kids + b'] /Count %d >>' % count)
        for name in (b'Helvetica', b'Helvetica-Bold'):
            objects.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /' + name + b' /Encoding /WinAnsiEncoding >>')
        objects.append(b'<< /Title ' + _string(self.title) + b' /Producer (PCM Maity) >>')
        info = len(objects)
        for index, ops in enumerate(self.pages):
            self.ops = ops
            self.text(MARGIN, HEIGHT - 22, self.title, 7.5, False, MUTED)
            self.text(WIDTH - MARGIN, HEIGHT - 22, f'Página {index + 1} de {count}', 7.5, False, MUTED, 'right')
            content = zlib.compress(b'\n'.join(ops))
            page = first + 2 * index
            objects.append(b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> '
                           b'/Contents %d 0 R >>' % (WIDTH, HEIGHT, page + 1))
            objects.append(b'<< /Length %d /Filter /FlateDecode >>\nstream\n' % len(content) + content + b'\nendstream')
        return self._assemble(objects, info)

    @staticmethod
    def _assemble(objects, info):
        out = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
        offsets = []
        for number, body in enumerate(objects, 1):
            offsets.append(len(out))
            out += b'%d 0 obj\n' % number + body + b'\nendobj\n'
        start = len(out)
        out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1)
        for offset in offsets:
            out += b'%010d 00000 n \n' % offset
        out += b'trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objects) + 1, info, start)
        return bytes(out)


def tile(doc, x, w, label, value, sub, color):
    doc.rect(x, doc.y, w, 58, PANEL, LINE)
    doc.text(x + 8, doc.y + 14, label, 7.5, False, MUTED, width=w - 16)
    doc.text(x + 8, doc.y + 35, value, 17, True, color, width=w - 16)
    for index, part in enumerate(wrap(sub, 7, w - 16)[:2]):
        doc.text(x + 8, doc.y + 47 + index * 8, part, 7, False, MUTED)


def draw_curve(doc, series, today):
    height, left, right = 150, MARGIN + 28, WIDTH - MARGIN - 6
    doc.ensure(height + 34)
    top = doc.y + 6
    for pct in (0, 25, 50, 75, 100):
        y = top + height - height * pct / 100
        doc.line(left, y, right, y, LINE)
        doc.text(left - 5, y + 2.5, f'{pct}%', 7, False, MUTED, 'right')
    days = [date.fromisoformat(point[0]) for point in series]
    first, last = days[0], max(days[-1], today)
    span = max(1, (last - first).days)
    at = lambda day: left + (right - left) * (day - first).days / span
    level = lambda pct: top + height - height * min(100, max(0, pct)) / 100
    doc.polyline([(at(day), level(point[1])) for day, point in zip(days, series)], BLUE, 1.5)
    doc.polyline([(at(day), level(point[2])) for day, point in zip(days, series) if point[2] is not None], GREEN, 2)
    if first <= today <= last:
        doc.line(at(today), top, at(today), top + height, INK, 0.7, (3, 3))
        doc.text(at(today), top - 2, 'Hoje', 7, True, INK, 'center')
    for index in range(5):
        day = first.fromordinal(first.toordinal() + round(span * index / 4))
        doc.text(left + (right - left) * index / 4, top + height + 11, report.br_date(day.isoformat()), 7, False, MUTED,
                 'left' if index == 0 else 'right' if index == 4 else 'center')
    legend = top + height + 24
    doc.line(left, legend - 3, left + 16, legend - 3, BLUE, 1.5)
    doc.text(left + 21, legend, 'Planejado', 7.5)
    doc.line(left + 80, legend - 3, left + 96, legend - 3, GREEN, 2)
    doc.text(left + 101, legend, 'Realizado', 7.5)
    doc.y = legend + 10


def table(doc, columns, rows, row_height=15.5):
    """`columns` traz (título, largura, alinhamento); cada linha é uma lista de valores ou (valor, cor, negrito)."""
    def header():
        doc.ensure(row_height * 2)
        doc.rect(MARGIN, doc.y, sum(width for _, width, _ in columns), row_height, PANEL)
        x = MARGIN
        for title, width, align in columns:
            doc.text(x + (width - 5 if align == 'right' else 5), doc.y + 10.5, title, 7.5, True, MUTED, align, width - 10)
            x += width
        doc.y += row_height
    header()
    for number, row in enumerate(rows):
        if doc.y + row_height > HEIGHT - MARGIN - 18:
            doc.new_page()
            header()
        x = MARGIN
        for (_, width, align), cell in zip(columns, row):
            value, color, bold = cell if isinstance(cell, tuple) else (cell, INK, False)
            doc.text(x + (width - 5 if align == 'right' else 5), doc.y + 10.5, value, 8, bold, color, align, width - 10)
            x += width
        doc.y += row_height
        doc.line(MARGIN, doc.y, WIDTH - MARGIN, doc.y, LINE, 0.4)
    doc.y += 4


def render(data, link=''):
    """PDF do relatório (bytes). `data` vem de `report.build`."""
    doc = Document('Relatório semanal da manutenção · ' + report.br_date(data['date']))
    doc.new_page()
    doc.text(MARGIN, doc.y + 14, 'Relatório semanal da manutenção', 18, True)
    doc.y += 24
    doc.paragraph(f'Corte {report.br_date(data["date"])} · Emitido em {report.br_date(data["generated"][:10])} {data["generated"][11:16]}', 8.5, MUTED)
    doc.paragraph(report.scope_text(data), 8.5, MUTED)
    if data['empty']:
        for row in report.outside_text(data).splitlines():
            doc.paragraph(row)
        return doc.finish()
    goals = data['targets']
    doc.paragraph(f'Compromisso aprovado v{data["baseline_id"]} · denominador {report.pt(data["denominator"])} h', 8.5, MUTED)
    gap = 8
    width = (WIDTH - 2 * MARGIN - 2 * gap) / 3
    deviation = targets.level(data['deviation_pp'], goals)
    tiles = [('Planejado até hoje', f'{report.pt(data["planned_pct"])}%', 'do escopo aprovado', BLUE),
             ('Realizado', f'{report.pt(data["real_pct"])}%', 'avanço físico apontado', GREEN),
             ('Desvio', f'{report.pt(data["deviation_pp"])} pp', f'atenção a partir de {report.pt(goals["tolerance"]["attention_pp"])} pp, '
              f'crítico acima de {report.pt(goals["tolerance"]["critical_pp"])} pp', TONE[deviation])]
    for index, args in enumerate(tiles):
        tile(doc, MARGIN + index * (width + gap), width, *args)
    doc.y += 66
    doc.heading('Curva S física', 'percentual acumulado do escopo')
    if data['series']:
        draw_curve(doc, data['series'], date.fromisoformat(data['date']))
    if data['extraordinary']:
        doc.heading('Execução adicional')
        doc.paragraph(report.extras_summary(data), 8.5)
    doc.heading('Grupos por impacto na Curva S', 'do maior atraso para o menor')
    rows = []
    for item in data['ranking']:
        rows.append([(item['group'], INK, True), f'{report.pt(item["planned_pct"])}%', f'{report.pt(item["real_pct"])}%',
                     (f'{report.pt(item["deviation_pp"])} pp', TONE[item['verdict']], True),
                     f'{report.pt(item["stale_pp"])} pp' if item['stale_pp'] >= 0.05 else '—',
                     (report.VERDICT_LABEL[item['verdict']], TONE[item['verdict']], False)])
    table(doc, [('Grupo', 100, 'left'), ('Planejado', 52, 'right'), ('Realizado', 52, 'right'), ('Desvio', 56, 'right'),
                ('Sem apontamento', 82, 'right'), ('Situação', 105, 'left')], rows)
    doc.paragraph('"Sem apontamento" é a parte do desvio que vem de etapas que ninguém atualiza há '
                  f'{goals["stale_hours"]} horas úteis ou mais: pode ser atraso real ou apontamento esquecido.', 7.5, MUTED)
    doc.heading('Causas do atraso', f'{data["delays"]} etapa(s) atrasada(s), por horas pendentes')
    if data['causes']:
        peak = max(item['hours'] for item in data['causes']) or 1
        rows = [[(item['cause'], INK, False), str(item['stages']), f'{report.pt(item["hours"], 0)} h', f'{report.pt(item["share"], 0)}%',
                 f'{report.pt(item["cumulative"], 0)}%', ('', INK, False)] for item in data['causes']]
        start, pages = doc.y + 15.5, len(doc.pages)
        table(doc, [('Causa', 190, 'left'), ('Etapas', 45, 'right'), ('Horas', 55, 'right'), ('Parte', 40, 'right'),
                    ('Acumulado', 60, 'right'), ('', 125, 'left')], rows)
        # Barras proporcionais às horas, sobre a última coluna; só quando a tabela coube inteira na mesma página.
        if len(doc.pages) == pages:
            for index, item in enumerate(data['causes']):
                doc.rect(MARGIN + 395, start + index * 15.5 + 4, 115 * item['hours'] / peak, 7, BLUE)
    else:
        doc.paragraph('Nenhuma etapa atrasada.', 8.5, MUTED)
    commitments = data['commitments']
    doc.heading('Datas prometidas e cobrança')
    doc.paragraph(f'Atrasos com data prometida em vigor: {commitments["active"]} · vencida e ainda aberta: {commitments["missed"]} · '
                  f'sem data prometida: {commitments["none"]}. Cumpridas: {commitments["met"]} · com atraso: {commitments["met_late"]} · '
                  f'renegociadas: {commitments["renegotiated"]}.', 8.5)
    name = lambda item: f'Frota {item["fleet"]} · etapa {item["stage"]}'
    for title, items, columns, build in (
            ('Atrasos sem nova data prometida', data['uncommitted'], [('Etapa', 150, 'left'), ('Grupo', 100, 'left'), ('Atraso', 55, 'right'),
                                                                     ('Pendente', 60, 'right'), ('Responsável do grupo', 150, 'left')],
             lambda item: [name(item), item['group'] or '—', f'{item["days_late"]} d', f'{report.pt(item["hours"], 0)} h', item['owner'] or '—']),
            ('Datas prometidas que venceram', data['broken'], [('Etapa', 150, 'left'), ('Grupo', 100, 'left'), ('Prometida para', 85, 'right'),
                                                              ('Pendente', 60, 'right'), ('Responsável do grupo', 120, 'left')],
             lambda item: [name(item), item['group'] or '—', report.br_date(item['promised']), f'{report.pt(item["hours"], 0)} h', item['owner'] or '—']),
            (f'Sem apontamento há {goals["stale_hours"]} horas úteis ou mais', data['stale'],
             [('Etapa', 150, 'left'), ('Grupo', 100, 'left'), ('Situação', 80, 'left'), ('Horas úteis', 65, 'right'), ('Responsável do grupo', 125, 'left')],
             lambda item: [name(item), item['group'] or '—', 'Em andamento' if item['kind'] == 'running' else 'Não iniciada', str(item['hours']),
                           item['owner_group'] or '—'])):
        if items:
            doc.ensure(80)
            doc.y += 4
            doc.text(MARGIN, doc.y + 9, f'{title} ({len(items)})', 9, True)
            doc.y += 14
            table(doc, columns, [build(item) for item in items[:report.LIST_LIMIT]])
            if len(items) > report.LIST_LIMIT:
                doc.paragraph(f'… e mais {len(items) - report.LIST_LIMIT} etapa(s) na tela Curva S.', 7.5, MUTED)
    if link:
        doc.y += 6
        doc.paragraph('Abrir o sistema: ' + link, 8, BLUE)
    return doc.finish()
