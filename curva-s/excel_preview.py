"""Leitura restrita de planilhas de cadastro."""
from io import BytesIO
from pathlib import Path
import re
import sys
import unicodedata
from zipfile import BadZipFile, ZipFile

from standards import squash

MAX_WORKBOOK_BYTES = 12 * 1024**2
MAX_UNCOMPRESSED_BYTES = 120 * 1024**2
MAX_SHEET_ROWS = 20_000
MAX_SHEET_COLS = 160
EXCEL_WHEELS = (
    'openpyxl-3.1.5-py2.py3-none-any.whl',
    'defusedxml-0.7.1-py2.py3-none-any.whl',
    'et_xmlfile-2.0.0-py3-none-any.whl',
)

def clean(value):
    if value is None:
        return ''
    if isinstance(value,float) and value.is_integer():
        return str(int(value))
    return squash(value)

def normalized(value):
    text=unicodedata.normalize('NFKD',clean(value))
    return re.sub(r'\W+',' ',''.join(c for c in text if not unicodedata.combining(c)),flags=re.UNICODE).strip().upper()

def use_bundled_reader():
    folder=Path(__file__).resolve().parent/'vendor'
    wheels=[folder/name for name in EXCEL_WHEELS]
    if all(wheel.is_file() for wheel in wheels):
        paths=[str(wheel) for wheel in wheels]
        sys.path[:0]=[path for path in paths if path not in sys.path]

def review_excel(data, reader):
    use_bundled_reader()
    try:
        from openpyxl import load_workbook
        from openpyxl.xml import DEFUSEDXML
        from openpyxl.utils.exceptions import InvalidFileException
        from defusedxml.common import DefusedXmlException
    except ImportError:
        raise ValueError('O leitor de Excel não foi carregado. Extraia todo o ZIP atualizado e reinicie pela pasta extraída.') from None
    if not DEFUSEDXML:
        raise ValueError('O leitor de Excel requer o pacote defusedxml.')
    if not 0<len(data)<=MAX_WORKBOOK_BYTES:
        raise ValueError('Selecione um arquivo Excel de até 12 MiB.')
    try:
        with ZipFile(BytesIO(data)) as archive:
            members=archive.infolist()
            if len(members)>1500 or sum(x.file_size for x in members)>MAX_UNCOMPRESSED_BYTES:
                raise ValueError('O conteúdo descompactado da planilha excede o limite de leitura.')
            if any(x.flag_bits&1 for x in members):
                raise ValueError('Salve uma cópia desbloqueada do arquivo para conferência.')
        workbook=load_workbook(BytesIO(data),read_only=True,data_only=True,keep_links=False,keep_vba=False)
        try:
            return reader(workbook)
        finally:
            workbook.close()
    except (BadZipFile, InvalidFileException, DefusedXmlException, KeyError, OSError, SyntaxError, TypeError) as error:
        raise ValueError('Não foi possível ler a estrutura do Excel. Confira se o arquivo é um .xlsx ou .xlsm válido.') from error

def sheet_records(workbook,sheet,row,fields,issue,*,optional=()):
    if sheet not in workbook.sheetnames:
        issue(sheet,'Aba de cadastro ausente.')
        return []
    ws=workbook[sheet]
    if ws.max_row is None or ws.max_column is None or ws.max_row>MAX_SHEET_ROWS or ws.max_column>MAX_SHEET_COLS:
        issue(sheet,'Dimensões ausentes ou acima do limite de conferência.')
        return []
    rows=ws.iter_rows(min_row=row,values_only=True)
    headers={normalized(value):i for i,value in enumerate(next(rows,())) if clean(value)}
    headings={label:(spec,) if isinstance(spec,str) else spec for label,spec in fields.items()}
    cols={label:next((headers[normalized(name)] for name in names if normalized(name) in headers),None)
          for label,names in headings.items()}
    missing=[headings[label][0] for label,index in cols.items() if index is None and label not in optional]
    if missing:
        issue(sheet,'Colunas obrigatórias ausentes · '+', '.join(missing)+'. Confira o cabeçalho ou use o modelo de cadastros.')
        return []
    return [{label:values[index] if index is not None else None for label,index in cols.items()} for values in rows
            if any(index is not None and clean(values[index]) for index in cols.values())]
