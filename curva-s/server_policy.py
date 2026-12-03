"""Local supervisor settings; legacy configuration retains existing defaults."""
import datetime as dt
import re
import socket
from pathlib import Path

INTERVALS=(5,10,15,30,60,120,360,720,1440)
DEFAULTS=dict(backup_interval_minutes=30,backup_daily_time='',backup_on_start=True,
              backup_on_stop=True,replica_secondary='',restart_limit=3,
              log_retention=5,log_size_mib=1)

def normalize(raw):
    c={**DEFAULTS,**raw}
    for k,lo,hi in [('backup_interval_minutes',5,1440),('restart_limit',1,20),('log_retention',1,30),('log_size_mib',1,50)]:
        v=c[k]
        if type(v) not in (str,int): raise ValueError('Valor inteiro inválido: '+k)
        c[k]=int(v)
        if not lo<=c[k]<=hi: raise ValueError('Valor fora do limite: '+k)
    if c['backup_interval_minutes'] not in INTERVALS: raise ValueError('Intervalo de backup não suportado.')
    for k in ('backup_on_start','backup_on_stop'):
        if type(c[k]) is not bool: raise ValueError('Opção inválida: '+k)
    if not isinstance(c['backup_daily_time'],str) or (c['backup_daily_time'] and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',c['backup_daily_time'])):
        raise ValueError('Horário diário inválido. Use HH:MM ou deixe vazio.')
    return c

def port_available(bind,port):
    import os, ipaddress
    if not 1<=int(port)<=65535: raise ValueError('Porta deve estar entre 1 e 65535.')
    addr=ipaddress.IPv4Address(bind)
    if addr.is_unspecified or addr.is_multicast: raise ValueError('Selecione IPv4 específico.')
    with socket.socket() as s:
        if os.name=='nt': s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        else: s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        s.bind((bind,int(port)))
    return True

def daily_date(c, now):
    """Legacy daily copy uses UTC; explicit schedule follows server local clock."""
    time=c.get('backup_daily_time','')
    if not time: return now.astimezone(dt.timezone.utc).date()
    local=now.astimezone()
    return local.date() if local.strftime('%H:%M')>=time else None

def periodic_limit(c):
    import math
    return max(1,math.ceil(c['hourly_retention']*60/c.get('backup_interval_minutes',30)))

def destinations(c):
    primary=Path(c['replica']).resolve()
    secondary=c.get('replica_secondary')
    return [primary]+([Path(secondary).resolve()] if secondary else [])
