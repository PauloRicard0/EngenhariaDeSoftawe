"""Política comum para apontamento produtivo; independe de integração externa."""
import re
import unicodedata
from operational_errors import OrderRequired

def require_order(value):
    if not isinstance(value,(str,int)) or isinstance(value,bool): raise OrderRequired('Informe a O.S. antes de apontar a atividade.')
    raw=str(value).strip(); key=re.sub(r'[^0-9A-Za-z]','',unicodedata.normalize('NFKD',raw)).upper()
    if not key or key in {'ADEFINIR','NA','SEMOS','NAOINFORMADA','PENDENTE'} or not key.strip('0') or len(raw)>120:
        raise OrderRequired('Informe uma O.S. válida antes de apontar a atividade.')
    return raw
