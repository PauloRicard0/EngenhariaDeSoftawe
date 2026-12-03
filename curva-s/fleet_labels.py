"""Etiquetas QR por frota (12.6): o encarregado aponta a câmera para a máquina e cai direto na frota, sem buscar.

O QR leva a `<origem>/mobile#frota=<FROTA>`. A origem vem do navegador de quem imprime (o endereço que os celulares já
usam) e é validada aqui; o QR não carrega senha, token nem dado da frota além do número.
"""
import re
from urllib.parse import quote

import qrcode

ORIGIN = re.compile(r'https?://[A-Za-z0-9.\-]+(?::\d{1,5})?')
MAX_LABELS = 400


def target(origin, fleet):
    if not isinstance(origin, str) or not ORIGIN.fullmatch(origin):
        raise ValueError('Endereço do PCM inválido para a etiqueta.')
    return f'{origin}/mobile#frota={quote(str(fleet), safe="")}'


def svg_path(text):
    """Caminho SVG (módulos 1×1, borda de 4) e tamanho do lado; desenhado pelo navegador, sem imagem gerada."""
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4, box_size=1)
    code.add_data(text)
    code.make(fit=True)
    matrix = code.get_matrix()
    parts = []
    for y, row in enumerate(matrix):
        x = 0
        while x < len(row):
            if row[x]:
                start = x
                while x < len(row) and row[x]:
                    x += 1
                parts.append(f'M{start} {y}h{x - start}v1h-{x - start}z')
            else:
                x += 1
    return ''.join(parts), len(matrix)


def labels(origin, fleets, allowed=lambda fleet: True):
    if not isinstance(fleets, list) or not fleets or len(fleets) > MAX_LABELS:
        raise ValueError(f'Selecione de 1 a {MAX_LABELS} frotas.')
    result = []
    for fleet in fleets:
        if not isinstance(fleet, str) or not fleet.strip() or len(fleet) > 40 or not allowed(fleet):
            raise ValueError('Frota inválida ou fora do seu escopo.')
        link = target(origin, fleet)
        path, size = svg_path(link)
        result.append(dict(fleet=fleet, link=link, path=path, size=size))
    return result
