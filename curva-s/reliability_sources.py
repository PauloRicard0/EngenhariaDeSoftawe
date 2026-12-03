"""Read-only comparison between imported workshop orders and recorded PCM completions.

An execution completion is evidence to reconcile, not an automatically inferred failure
or a work-order closure. This module never writes or feeds the reliability denominators.
"""
from collections import defaultdict
from hashlib import sha256
import json

from costs import NO_ORDER, order_key


PAGE_SIZE = 100
DISPOSITIONS = ('source_missing', 'source_open', 'source_closed')


def page_options(value):
    if value is None:
        return 0, ''
    if (not isinstance(value, dict) or set(value) - {'page', 'disposition'}
            or type(value.get('page', 0)) is not int or not 0 <= value.get('page', 0) <= 100_000
            or value.get('disposition', '') not in ('', *DISPOSITIONS)):
        raise ValueError('Escolha uma página e uma situação válidas de conciliação.')
    return value.get('page', 0), value.get('disposition', '')


def context(db, tasks, imported, allowed, observed, *, query=None):
    page, disposition = page_options(query)
    task_by_id = {task['id']:task for task in tasks if allowed(task['fleet'])}
    imports = defaultdict(list)
    for order in imported:
        if allowed(order['equipment']):
            imports[(order['equipment'],order_key(order['os']))].append(order)
    completions = defaultdict(lambda: dict(count=0,last='',modalities=set()))
    missing_identifier = 0
    for row in db.execute('SELECT id,data FROM actual'):
        task = task_by_id.get(row['id'])
        if not task:
            continue
        record=json.loads(row['data'])
        if record.get('status')!='Encerrada' or not record.get('actual_end'):
            continue
        end=record['actual_end']
        if end[:16]>observed.isoformat(timespec='minutes'):
            continue
        identifier=order_key(task.get('os'))
        if identifier in NO_ORDER:
            missing_identifier+=1
            continue
        item=completions[(task['fleet'],identifier)]
        item['count']+=1; item['last']=max(item['last'],end); item['modalities'].add('reform')
    for row in db.execute('SELECT fleet,data FROM routine_order'):
        if not allowed(row['fleet']):
            continue
        order=json.loads(row['data'])
        for stage in order.get('stages') or []:
            end=stage.get('actual_end')
            if stage.get('status')!='Encerrada' or not end or end[:16]>observed.isoformat(timespec='minutes'):
                continue
            identifier=order_key(order.get('os'))
            if identifier in NO_ORDER:
                missing_identifier+=1
                continue
            item=completions[(row['fleet'],identifier)]
            item['count']+=1; item['last']=max(item['last'],end); item['modalities'].add('routine')
    items=[]
    for (fleet,identifier),completion in sorted(completions.items()):
        matches=imports.get((fleet,identifier),[])
        status='source_missing' if not matches else 'source_open' if any(not item.get('closed') for item in matches) else 'source_closed'
        items.append(dict(fleet=fleet,os=identifier,completed_stages=completion['count'],last_completion=completion['last'],
                          modalities=sorted(completion['modalities']),source_orders=len(matches),disposition=status))
    source_ids={order.get('batch') for order in imported if allowed(order['equipment']) and order.get('batch') is not None}
    latest=None
    for row in db.execute('SELECT id,stamp FROM work_order_batch ORDER BY id DESC'):
        if row['id'] in source_ids:
            latest=dict(id=row['id'],stamp=row['stamp'])
            break
    visible = [item for item in items if not disposition or item['disposition'] == disposition]
    pages = max(1, (len(visible) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, pages - 1)
    start = page * PAGE_SIZE
    key = sha256(json.dumps(visible, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return dict(source='imported_work_orders',latest_import=latest,pcm_is_indicator_source=False,
                reconciliation=dict(total=len(items),without_order=missing_identifier,
                    source_missing=sum(item['disposition']=='source_missing' for item in items),
                    source_open=sum(item['disposition']=='source_open' for item in items),
                    items=visible[start:start + PAGE_SIZE],truncated=len(visible)>PAGE_SIZE,
                    page=page,pages=pages,matched=len(visible),disposition=disposition,snapshot=key,
                    method='Etapas encerradas no PCM servem à conferência da fonte; não criam falhas nem encerram O.S. importadas automaticamente.'))
