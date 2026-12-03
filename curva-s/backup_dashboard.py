"""Read and present the backup evidence for the configured database."""
from dataclasses import dataclass
import datetime as dt
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import sqlite3
import threading

import backup_engine
import corporate_setup
import runtime_health
import server_policy
import storage


UTC = dt.timezone.utc


@dataclass(frozen=True)
class Signal:
    title: str
    status: str
    detail: str
    tone: str = 'neutral'


def stamp_text(value, now):
    stamp = runtime_health.parse_stamp(value)
    if stamp is None or stamp > now:
        return ''
    local = stamp.astimezone(now.tzinfo)
    return local.strftime('%d/%m/%Y às %H:%M')


def destination_path(value, folder):
    """Compare configured destinations to recorded paths without probing remote I/O."""
    return Path(os.path.normcase(os.path.abspath(folder / Path(value).expanduser())))


def is_onedrive(path):
    if any(part.casefold().startswith('onedrive') for part in path.parts):
        return True
    return any(os.environ.get(name) and path.is_relative_to(destination_path(os.environ[name], Path.cwd()))
               for name in ('OneDrive', 'OneDriveCommercial', 'OneDriveConsumer'))


def replica_signals(destinations, record, identity, now):
    current = record if backup_engine.status_matches(record, identity) else {}
    entries = current.get('destinations')
    entries = entries if isinstance(entries, list) else []
    outcomes = {destination_path(row['destination'], Path.cwd()): row for row in entries
                if isinstance(row, dict) and isinstance(row.get('destination'), str) and row['destination']}
    # Earlier records may only identify one successful file and the primary destination.
    if not outcomes and current.get('ok') is True and isinstance(current.get('replica'), str) and current['replica']:
        outcomes[destination_path(current['replica'], Path.cwd())] = current

    results = []
    for role, path in destinations:
        cloud = is_onedrive(path)
        title = role + (' · OneDrive' if cloud else '')
        outcome = outcomes.get(path, {})
        filename = outcome.get('file')
        if outcome.get('ok') is False:
            results.append(Signal(title, 'Falha registrada', 'Detalhes em Conferir última cópia.', 'bad'))
            continue
        if (outcome.get('ok') is not True or not isinstance(filename, str) or not filename
                or not destination_path(filename, Path.cwd()).is_relative_to(path)):
            results.append(Signal(title, 'Sem confirmação', 'Aguardando uma cópia da base atual neste destino.'))
            continue
        # A failure can preserve older outcomes and last_success. Only a full
        # success carries a reliable common timestamp for all current outcomes.
        when = stamp_text(current.get('last_success'), now) if current.get('ok') is True else ''
        detail = f'Arquivo gravado em {when}.' if when else 'Gravação registrada.'
        if cloud:
            results.append(Signal(title, 'Sincronização a conferir', detail, 'warn'))
        else:
            results.append(Signal(title, 'Arquivo gravado', detail if when else '', 'ok'))

    note = ('Confira o envio à nuvem no OneDrive.'
            if any(is_onedrive(path) for _, path in destinations) else '')
    failure = stamp_text(current.get('last_attempt'), now)
    if current.get('ok') is False and failure:
        note = 'Falha da rotina em ' + failure + '.' + ('\n' + note if note else '')
    return results, note


def next_backup_window(config, state, identity, now):
    if not identity or state.get('database_id') != identity:
        return 'Agendamento sem sinal da base configurada.'
    status = state.get('status')
    if status == 'Parado':
        return 'Servidor parado. A rotina volta a operar quando o servidor iniciar.'
    age = state.get('heartbeat')
    if type(age) not in (int, float) or not 0 <= now.timestamp() - age < runtime_health.HEALTH_MAX_AGE:
        return 'Agendamento sem sinal recente do servidor.'
    job = state.get('backup_job')
    if isinstance(job, dict) and job.get('running') is True:
        kinds = {'intervalo': 'periódica', 'diario': 'diária', 'encerramento': 'de encerramento', 'manual': 'manual'}
        kind = kinds.get(job.get('kind')) if isinstance(job.get('kind'), str) else None
        return f'Cópia {kind} em andamento.' if kind else 'Cópia em andamento.'
    if status not in ('Online', 'Verificar'):
        return 'Acompanhando o estado do servidor.' if status != 'Backup final' else 'Preparando a cópia de encerramento.'
    result = state.get('backup_result')
    if isinstance(result, dict) and result.get('ok') is False:
        return 'Última rotina com falha. Uma nova tentativa depende da disponibilidade do supervisor.'
    interval = config['backup_interval_minutes']
    utc = now.astimezone(UTC)
    minutes = utc.hour * 60 + utc.minute
    window = utc.replace(second=0, microsecond=0) + dt.timedelta(minutes=interval - minutes % interval)
    at = window.astimezone(now.tzinfo).strftime('%d/%m às %H:%M')
    return f'Próxima janela periódica estimada para {at}. A verificação pode reaproveitar a cópia anterior.'


def read_overview(config_path, now=None):
    """Read local evidence; never open a replica or contact a sync service."""
    config_path = Path(config_path)
    raw = runtime_health.read_status(config_path)
    if not raw:
        return None, 'Selecione o banco em Gerenciar banco e instalação.'
    if raw.get('approved_by_it') is not True or not raw.get('db'):
        return None, 'Revise a configuração do banco e dos destinos.'
    folder = config_path.parent
    try:
        config = server_policy.normalize({**corporate_setup.defaults(folder), **raw})
        for key in ('hourly_retention', 'backup_retention'):
            if type(config[key]) not in (int, str) or not 1 <= int(config[key]) <= 1000:
                raise ValueError('Retenção inválida.')
            config[key] = int(config[key])
        destinations = [(role, destination_path(config[key], folder))
                        for role, key in [('Primária', 'replica'), ('Secundária', 'replica_secondary')] if config.get(key)]
        database = corporate_setup.resolve_path(config['db'], folder)
        with storage.readonly(database) as db:
            identity = db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()
            identity = identity[0] if identity else ''
            schema = db.execute('PRAGMA user_version').fetchone()[0]
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        return None, 'Banco ou política indisponível. Confira a instalação configurada.'

    now = now or dt.datetime.now().astimezone()
    evidence = runtime_health.backup_status(database, identity, now)
    local, drill = evidence['local_backup'], evidence['recovery']
    local_stamp = stamp_text(local.get('checked_at'), now)
    local_signal = (Signal('Backup local', 'Verificado', local_stamp + '\nIntegridade conferida na criação.', 'ok')
                    if local_stamp else Signal('Backup local', 'Sem cópia confirmada', 'Base atual sem cópia local verificada no catálogo.'))
    drill_stamp = stamp_text(drill.get('checked_at'), now)
    if drill_stamp and drill['state'] == 'verified':
        drill_signal = Signal('Ensaio de restauração', 'Concluído', drill_stamp + '\nEnsaio em arquivo separado.', 'ok')
    elif drill_stamp and drill['state'] == 'unavailable':
        drill_signal = Signal('Ensaio de restauração', 'Falhou', drill_stamp + '\nUse Testar recuperação para conferir uma cópia.', 'bad')
    else:
        drill_signal = Signal('Ensaio de restauração', 'Sem registro', 'Aguardando ensaio da base atual.')
    runtime = database.parent / 'corporate'
    replicas, replica_note = replica_signals(destinations, runtime_health.read_status(runtime / 'onedrive_backup.json'), identity, now)
    state = runtime_health.read_status(runtime / 'state.json')
    interval = config['backup_interval_minutes']
    limit = server_policy.periodic_limit(config)
    daily = config['backup_daily_time']
    when_daily = f'{daily} · horário do servidor' if daily else 'Primeira cópia replicada do dia UTC'
    retention = f"{config['backup_retention']} recentes · {backup_engine.WEEKS} semanais · {backup_engine.MONTHS} mensais"
    start = 'Ativa' if config['backup_on_start'] else 'Desativada'
    stop = 'Ativa' if config['backup_on_stop'] else 'Desativada'
    return dict(database=f'{database.name} · Esquema {schema}', local=local_signal, drill=drill_signal,
                replicas=replicas, replica_note=replica_note, schedule=next_backup_window(config, state, identity, now),
                policy=[
                    ('Intervalo', f'A cada {interval} min · até {limit} arquivos por destino'),
                    ('Cópia diária', when_daily),
                    ('Retenção das cópias diárias', retention),
                    ('Partida e encerramento', f'Partida: {start} · Encerramento: {stop}'),
                    ('Destino principal', str(destinations[0][1]) if config.get('replica') else 'A selecionar'),
                    *[('Destino secundário', str(path)) for role, path in destinations if role == 'Secundária'],
                ]), ''


def mount(parent, config_path, *, backup, recovery, configure, actions):
    """Place the backup dashboard in the existing scrollable PCM Server tab."""
    import tkinter as tk
    from tkinter import ttk

    white = '#ffffff'
    panel_bg = '#eaf0ec'
    panel_line = '#cbd9d0'
    text = '#193c30'
    muted = '#4d6558'
    badge = {'neutral': ('#e9efeb', '#445b51'), 'ok': ('#e5f3e9', '#206644'),
             'warn': ('#fff0d8', '#784811'), 'bad': ('#fae6e2', '#9c2820')}
    frame = ttk.Frame(parent)
    frame.pack(fill='x', pady=(10, 0))
    wrap = []

    def label(box, value='', *, color=text, bg=white, font=('Segoe UI', 10), width='section'):
        item = tk.Label(box, text=value, bg=bg, fg=color, font=font, justify='left', anchor='nw')
        wrap.append((item, width))
        return item

    def button(box, title, command, primary=False):
        return ttk.Button(box, text=title, command=command, style='Primary.TButton' if primary else 'TButton')

    def box(host):
        return tk.Frame(host, bg=white, highlightbackground=panel_line, highlightthickness=1, padx=10, pady=8)

    header = ttk.Frame(frame)
    header.pack(fill='x', pady=(0, 8))
    header.columnconfigure(0, weight=1)
    heading = ttk.Frame(header)
    heading.grid(row=0, column=0, sticky='w')
    label(heading, 'Proteção do banco', bg=panel_bg, font=('Segoe UI', 15, 'bold')).pack(anchor='w')
    database = label(heading, 'Consultando a instalação…', bg=panel_bg, color=muted)
    database.pack(anchor='w')
    quick = ttk.Frame(header)
    button(quick, 'Fazer backup agora', backup, True).pack(side='left', padx=(0, 6))
    button(quick, 'Testar recuperação', recovery).pack(side='left')

    cards = ttk.Frame(frame)
    cards.pack(fill='x')
    local, replicas, drill = (box(cards) for _ in range(3))
    for card, title in [(local, 'Backup local'), (replicas, 'Réplicas'), (drill, 'Ensaio de restauração')]:
        label(card, title, font=('Segoe UI', 10, 'bold'), width='card').pack(anchor='w')

    def signal_widgets(card, show_title=False):
        content = tk.Frame(card, bg=white)
        name = label(content, font=('Segoe UI', 9, 'bold'), width='card') if show_title else None
        if name is not None:
            name.pack(anchor='w')
        status = label(content, font=('Segoe UI', 9, 'bold'), width='card')
        status.configure(padx=6, pady=3)
        status.pack(anchor='w', pady=(3, 2))
        detail = label(content, color=muted, font=('Segoe UI', 9), width='card')
        detail.pack(fill='x')

        def paint(value):
            if name is not None: name.configure(text=value.title)
            background, ink = badge[value.tone]
            status.configure(text=value.status, bg=background, fg=ink)
            detail.configure(text=value.detail)
        return content, paint

    local_content, paint_local = signal_widgets(local)
    local_content.pack(fill='x', pady=(3, 0))
    drill_content, paint_drill = signal_widgets(drill)
    drill_content.pack(fill='x', pady=(3, 0))
    replica_widgets = [signal_widgets(replicas, show_title=True) for _ in range(2)]
    note = label(replicas, color=muted, font=('Segoe UI', 9), width='card')
    note.pack(fill='x')

    schedule = label(frame, bg='#edf3fa', color='#284b66', font=('Segoe UI', 10, 'bold'))
    schedule.configure(padx=10, pady=6)
    schedule.pack(fill='x', pady=(6, 0))

    policy = box(frame)
    policy.pack(fill='x', pady=(8, 0))
    policy_header = tk.Frame(policy, bg=white)
    policy_header.pack(fill='x', pady=(0, 6))
    label(policy_header, 'Política de cópias', font=('Segoe UI', 11, 'bold')).pack(side='left')
    button(policy_header, 'Frequência e retenção', configure).pack(side='right')
    fields = tk.Frame(policy, bg=white)
    fields.pack(fill='x')
    cells = []
    for index in range(6):
        cell = tk.Frame(fields, bg=white)
        name = label(cell, color=muted, font=('Segoe UI', 9), width='half')
        value = label(cell, font=('Segoe UI', 10, 'bold'), width='half')
        name.pack(fill='x')
        value.pack(fill='x')
        cells.append((cell, name, value))
        fields.columnconfigure(index % 2, weight=1, uniform='backup-field')
    manage = ttk.Frame(frame)
    manage.pack(fill='x', pady=(4, 0))
    for index, (title, command) in enumerate(actions):
        button(manage, title, command).grid(row=index // 2, column=index % 2,
                                          sticky='ew', padx=3, pady=2)
        manage.columnconfigure(index % 2, weight=1, uniform='backup-action')

    last_wide = None
    last_width = 0

    def reflow(event):
        nonlocal last_wide, last_width
        width = event.width
        if width == last_width:
            return
        last_width = width
        wide = width >= 590
        if last_wide != wide:
            last_wide = wide
            quick.grid(row=0 if wide else 1, column=1 if wide else 0, sticky='e' if wide else 'w', pady=(0 if wide else 5, 0))
            for column in range(3):
                cards.columnconfigure(column, weight=1 if wide or column == 0 else 0, uniform='backup-card' if wide else '')
            for i, card in enumerate((local, replicas, drill)):
                card.grid(row=0 if wide else i, column=i if wide else 0, sticky='nsew', padx=(0, 6 if wide and i < 2 else 0), pady=(0, 4))
        card_width = width // 3 - 34 if wide else width - 32
        sizes = {'section': width - 26, 'card': card_width, 'half': width // 2 - 32}
        for widget, kind in wrap:
            widget.configure(wraplength=max(60, sizes[kind]))

    frame.bind('<Configure>', reflow, add='+')

    def paint(result, message):
        rows = result['policy'] if result else []
        blank = Signal('', 'Sem confirmação', '')
        database.configure(text=result['database'] if result else 'Banco indisponível')
        paint_local(result['local'] if result else blank)
        paint_drill(result['drill'] if result else blank)
        targets = result['replicas'] if result else []
        targets = targets or [Signal('', 'Sem destino confirmado', '')]
        for index, (content, paint_signal) in enumerate(replica_widgets):
            if index < len(targets):
                content.pack(fill='x', before=note, pady=(4, 0))
                paint_signal(targets[index])
            else:
                content.pack_forget()
        note.configure(text=result['replica_note'] if result else '')
        for index, (cell, name, value) in enumerate(cells):
            if index < len(rows):
                key, caption = rows[index]
                name.configure(text=key)
                value.configure(text=caption)
                cell.grid(row=index // 2, column=index % 2, sticky='new', padx=4, pady=3)
            else:
                cell.grid_remove()
        schedule.configure(text=result['schedule'] if result else message)

    waiting = 'Consultando as evidências da base configurada…'
    paint(None, waiting)
    results = SimpleQueue()
    reading = False
    previous = None

    def load(path):
        try:
            results.put(read_overview(path))
        except Exception:
            results.put((None, 'Não foi possível consultar as evidências de backup.'))

    def refresh():
        nonlocal reading, previous
        if reading:
            try:
                value = results.get_nowait()
            except Empty:
                frame.after(200, refresh)
                return
            reading = False
            if value != previous:
                paint(*value)
                previous = value
            frame.after(2800, refresh)
            return
        if frame.winfo_ismapped():
            reading = True
            path = config_path() if callable(config_path) else config_path
            threading.Thread(target=load, args=(path,), daemon=True).start()
            frame.after(200, refresh)
        else:
            frame.after(1000, refresh)

    frame.after_idle(refresh)
    return frame
