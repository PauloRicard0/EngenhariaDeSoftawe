"""Validação do efetivo, dos impedimentos e do histórico de pausas."""
import standards


BUILTIN_CAUSE_CODES = ('material', 'box_capacity', 'crew_capacity', 'absence', 'tools',
                       'third_party', 'approval', 'rework', 'other')


def seed_impediment_catalog(config):
    """Materialize immutable IDs once; labels remain editable without changing IDs."""
    if isinstance(config.get('impediment_causes'), list) and config['impediment_causes']:
        return False
    config['impediment_causes'] = impediment_catalog(config)
    if not any(c['code'] == 'other' for c in config['impediment_causes']):
        config['impediment_causes'].append(dict(code='other', label='Outro', active=True))
    return True


def migrate_impediment_causes(db):
    import json
    row = db.execute('SELECT data FROM settings WHERE id=1').fetchone()
    if row:
        config = json.loads(row[0])
        if seed_impediment_catalog(config):
            db.execute('UPDATE settings SET data=? WHERE id=1', (json.dumps(config, ensure_ascii=False),))


def impediment_catalog(config):
    """Return the persisted public catalogue. The fallback supports old read-only files."""
    import targets
    saved = config.get('impediment_causes')
    if isinstance(saved, list) and saved:
        return [dict(code=c['code'], label=c['label'], active=c.get('active', True)) for c in saved]
    standard = {standards.fold(label): code for label, code in zip(targets.DEFAULT_BLOCK_REASONS, BUILTIN_CAUSE_CODES)}
    rows = [dict(code=standard.get(standards.fold(label)) or 'legacy_'+str(i), label=label, active=True)
            for i, label in enumerate(targets.current(config)['block_reasons'])]
    if not any(c['code']=='other' for c in rows):
        rows.append(dict(code='other', label='Outro', active=True))
    return rows


def normalize_impediment_catalog(raw, previous=()):
    """Catalogue edit by identity; omission retires a cause, never rewrites its history."""
    from uuid import uuid4
    import re
    if not isinstance(raw, list) or not 2 <= len(raw) <= 50:
        raise ValueError('Informe de 2 a 50 causas de impedimento.')
    old = {c['code']: c for c in previous}
    result, codes, labels = [], set(), set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError('Causa de impedimento inválida.')
        code = item.get('code') or 'cause_'+uuid4().hex
        label = standards.text(item.get('label'), 'a causa de impedimento', limit=80)
        active = item.get('active', True)
        if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_\-]{1,80}', code) or code in codes:
            raise ValueError('Identificador de causa inválido ou repetido.')
        if type(active) is not bool or (active and standards.fold(label) in labels):
            raise ValueError('Causa ativa repetida ou situação inválida.')
        if code not in old and item.get('code') and code not in BUILTIN_CAUSE_CODES:
            raise ValueError('Para adicionar uma causa, deixe o identificador vazio.')
        codes.add(code)
        if active: labels.add(standards.fold(label))
        result.append(dict(code=code, label=label, active=active))
    result.extend({**item, 'active':False} for code, item in old.items() if code not in codes)
    if not any(c['code']=='other' and c['active'] for c in result):
        raise ValueError('Mantenha ativa a causa Outro para classificar registros legados.')
    return result


def cause_data(payload, previous, config, *, field='impediment'):
    """Code, display label and detail shared by every modality; keep legacy wording."""
    previous = previous or {}
    catalog = impediment_catalog(config)
    by_code = {c['code']:c for c in catalog}
    raw = standards.squash(payload.get(field))
    explicit = 'impediment_code' in payload
    if explicit:
        code = payload.get('impediment_code')
        if code in ('', None):
            return dict(impediment='', impediment_code='', impediment_label='', impediment_note='')
        cause = by_code.get(code)
        if not cause or (not cause['active'] and code != previous.get('impediment_code')):
            raise ValueError('Selecione uma causa de impedimento ativa.')
        note = standards.squash(payload.get('impediment_note'))
        if len(note) > 500:
            raise ValueError('Use até 500 caracteres no detalhe do impedimento.')
        if code == 'other' and not note:
            raise ValueError('Descreva o impedimento classificado como Outro.')
        return dict(impediment=cause['label']+(': '+note if note else ''), impediment_code=code,
                    impediment_label=cause['label'], impediment_note=note)
    if field not in payload:
        return {key:previous.get(key, '') for key in ('impediment', 'impediment_code', 'impediment_label', 'impediment_note')}
    if len(raw) > 500:
        raise ValueError('Use até 500 caracteres no impedimento.')
    if not raw:
        return dict(impediment='', impediment_code='', impediment_label='', impediment_note='')
    if raw == previous.get('impediment') and previous.get('impediment_code'):
        return {key:previous.get(key, '') for key in ('impediment', 'impediment_code', 'impediment_label', 'impediment_note')}
    cause = next((c for c in catalog if c['active'] and standards.fold(c['label'])==standards.fold(raw)), None)
    if cause:
        return dict(impediment=raw, impediment_code=cause['code'], impediment_label=cause['label'], impediment_note='')
    # Legacy clients keep the exact text while becoming groupable under Outro.
    other = by_code.get('other', {'label':'Outro'})
    return dict(impediment=raw, impediment_code='other', impediment_label=other['label'], impediment_note=raw)


def cause_changed(previous, current):
    """A catalogue rename changes presentation, not the identity or start of a stop."""
    if previous.get('impediment_code') and current.get('impediment_code'):
        return (previous['impediment_code'] != current['impediment_code'] or
                previous.get('impediment_note', '') != current.get('impediment_note', ''))
    return previous.get('impediment', '') != current.get('impediment', '')


def executors_data(payload, previous, people):
    """Executantes reais da etapa, quando mudaram em relação ao programado.

    A lista fica no apontamento e vale no lugar da programada nas telas. Lista vazia volta ao programado. Só aceita
    matrículas do cadastro de executantes. Sem o campo no pedido, o que já estava gravado continua.
    """
    if 'people' not in payload:
        kept = (previous or {}).get('people')
        return {'people': kept} if kept is not None else {}
    chosen = payload['people']
    if not isinstance(chosen, list) or len(chosen) > 20 or any(not isinstance(item, str) for item in chosen):
        raise ValueError('Informe os executantes como uma lista de matrículas, até 20.')
    known = {person['id'] for person in people}
    unknown = [item for item in chosen if item not in known]
    if unknown:
        raise ValueError('Executante fora do cadastro: ' + ', '.join(unknown) + '.')
    ordered = list(dict.fromkeys(chosen))
    return {'people': ordered} if ordered or payload.get('actual_roster_explicit') is True else {}


def impediment_data(payload, previous, reasons, config=None):
    """Impedimento do apontamento: motivo escolhido na lista e detalhe opcional.

    `block` continua sendo o texto exibido nas telas (motivo e detalhe). Um motivo que saiu da lista só é aceito
    se já era o gravado nesta etapa, para que editar outra informação não obrigue a reclassificar o impedimento.
    """
    if config is not None and 'impediment_code' in payload:
        cause=cause_data(payload,previous,config)
        return dict(block=cause['impediment'],block_kind=cause['impediment_label'],block_note=cause['impediment_note'],
                    impediment_code=cause['impediment_code'],impediment_label=cause['impediment_label'],impediment_note=cause['impediment_note'])
    kind = standards.squash(payload.get('block_kind'))
    note = standards.squash(payload.get('block_note'))
    if standards.squash(payload.get('block')) and not kind and not note:
        raise ValueError('Escolha o motivo do impedimento na lista.')
    if not kind and not note:
        return {'block': '', 'block_kind': '', 'block_note': '', 'impediment_code':'', 'impediment_label':'', 'impediment_note':''}
    if not kind:
        raise ValueError('Escolha o motivo do impedimento na lista.')
    known = {standards.fold(reason): reason for reason in reasons}
    if config is not None:
        known = {standards.fold(c['label']):c['label'] for c in impediment_catalog(config) if c['active']}
    kept = (previous or {}).get('block_kind', '')
    if standards.fold(kind) in known:
        kind = known[standards.fold(kind)]
    elif kind != kept:
        raise ValueError('Escolha o motivo do impedimento na lista.')
    if len(note) > 200:
        raise ValueError('Use até 200 caracteres no detalhe do impedimento.')
    result={'block': kind + (': ' + note if note else ''), 'block_kind': kind, 'block_note': note}
    if config is not None:
        catalog=impediment_catalog(config)
        cause=next((c for c in catalog if standards.fold(c['label'])==standards.fold(kind)),None)
        result.update(impediment_code=cause['code'] if cause else (previous or {}).get('impediment_code') or 'other',
                      impediment_label=cause['label'] if cause else kind,impediment_note=note)
    return result


def pause_data(payload, previous, paused, reasons, clock, config=None):
    """Motivo da pausa: obrigatório ao pausar, da mesma lista do impedimento; histórico de cada pausa.

    Sem motivo, a pausa aparecia como "Sem causa" nas análises de atraso. Ao retomar ou concluir, a pausa aberta
    é encerrada no histórico; editar outra informação de uma etapa pausada mantém o motivo gravado.
    """
    previous = previous or {}
    history = [dict(item) for item in previous.get('pause_history', [])]
    was = bool(previous.get('paused'))
    if paused and not was:
        kind = standards.squash(payload.get('pause_reason'))
        note = standards.squash(payload.get('pause_note'))
        if config is not None:
            if 'impediment_code' in payload:
                cause=cause_data(payload,previous,config)
                kind,note,code=cause['impediment_label'],cause['impediment_note'],cause['impediment_code']
            else:
                found=next((c for c in impediment_catalog(config) if c['active'] and standards.fold(c['label'])==standards.fold(kind)),None)
                if not found:raise ValueError('Informe o motivo da pausa, escolhido no catálogo de causas.')
                kind,code=found['label'],found['code']
            if not kind or not code:raise ValueError('Informe a causa da pausa.')
            if len(note)>500:raise ValueError('Use até 500 caracteres no detalhe da pausa.')
            if code=='other' and not note:raise ValueError('Descreva o motivo da pausa quando escolher Outro.')
            history.append(dict(reason=kind,note=note,start=clock,code=code,label=kind))
            return dict(pause_code=code,pause_reason=kind,pause_note=note,pause_history=history)
        known = {standards.fold(reason): reason for reason in reasons}
        if standards.fold(kind) not in known:
            raise ValueError('Informe o motivo da pausa, escolhido na lista.')
        kind = known[standards.fold(kind)]
        if len(note) > 200:
            raise ValueError('Use até 200 caracteres no detalhe da pausa.')
        if standards.fold(kind) == standards.fold('Outro') and not note:
            raise ValueError('Descreva o motivo da pausa quando escolher Outro.')
        history.append({'reason': kind, 'note': note, 'start': clock})
        return {'pause_reason': kind, 'pause_note': note, 'pause_history': history}
    if paused:
        return {field: previous[field] for field in ('pause_code','pause_reason', 'pause_note', 'pause_history') if field in previous}
    if was and history and not history[-1].get('end'):
        history[-1]['end'] = clock
    return {'pause_history': history} if history else {}
