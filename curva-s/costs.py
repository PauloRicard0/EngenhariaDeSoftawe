"""Custos por frota e O.S.; realizados por lançamento ou saldo observado, nunca pela baseline."""
import json
import math
import re
from collections import defaultdict
from fractions import Fraction
from decimal import Decimal, ROUND_HALF_UP

from excel_preview import MAX_SHEET_ROWS, clean, normalized
from storage import encode
import balance_links
import cost_order_review
import finance_integrity

FIELDS = {
    'code': ('Código(EQP/AGD/C.CUSTO)', 'Código do equipamento', 'Código', 'Equipamento'),
    'os': ('O.S.', 'OS', 'Ordem de serviço', 'Nº O.S.'),
    'item_code': ('Cod.Peça/Cod.Fornec./Cod.Func.', 'Código do item', 'Cód. peça'),
    'item': ('Desc.Peça/Dsc.Fornec./Dsc.Func', 'Descrição do item', 'Descrição'),
    'system': ('Dsc.Sistema', 'Sistema', 'Descrição do sistema'),
    'qty': ('Qtde. Peça Estoq.', 'Quantidade', 'Qtde'),
    'total': ('Total Peça Estoq. (R$)', 'Total Geral (R$)', 'Total (R$)', 'Valor total', 'Total'),
    'posting_day': ('Data do lançamento', 'Data de lançamento', 'Data lançamento', 'Data movimento', 'Data contábil'),
    'external_id': ('ID do lançamento', 'ID lançamento', 'Identificador do lançamento', 'ID movimento'),
}
REQUIRED = ('code', 'os', 'total')
HEADER_ROWS = 15
MAX_ISSUES = 15
MAX_AMOUNT = 1_000_000_000.0
MAX_PLAN_VALUES = 5000
UNKNOWN_SYSTEM = 'Sem sistema'
BY_ORDER, BY_WINDOW = 0, 1  # como a linha foi datada

ALIASES = {field: {normalized(name) for name in names} for field, names in FIELDS.items()}
LABELS = {field: names[0] for field, names in FIELDS.items()}


def money(value, places=2):
    """Número de uma célula; aceita texto brasileiro (1.234,56). Levanta ValueError quando não há número."""
    if isinstance(value, bool) or value is None:
        raise ValueError('valor ausente')
    if isinstance(value, (int, float)):
        found = float(value)
    else:
        text = re.sub(r'(?i)r\$|\s', '', clean(value))
        if not text:
            raise ValueError('valor ausente')
        if ',' in text:
            text = text.replace('.', '').replace(',', '.')
        found = float(text)
    if not math.isfinite(found) or abs(found) > MAX_AMOUNT:
        raise ValueError('valor fora do limite')
    return float(Decimal(str(found)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def fleet_key(value):
    """Forma comparável de um código de equipamento: sem espaços e separadores, em maiúsculas."""
    return re.sub(r'[\s.\-_/]', '', clean(value)).upper()


def order_key(value):
    """Forma comparável de uma O.S.: sem pontuação, em maiúsculas e sem zeros à esquerda quando só tem números."""
    key = re.sub(r'[^0-9A-Za-z]', '', clean(value)).upper()
    return key.lstrip('0') or key[:1] if key.isdigit() else key


NO_ORDER = {'', '0', 'ADEFINIR'}


def cost_key(code, service):
    normalized_order=order_key(service)
    # Rótulos sem O.S. real mantêm a distinção original para a substituição.
    return fleet_key(code), normalized_order if normalized_order not in NO_ORDER else '#'+clean(service)


def read_workbook(workbook):
    """Lê a primeira aba que tenha as colunas de custo. Devolve linhas válidas e os problemas encontrados."""
    first_problem = None
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        header, columns = None, {}
        for number, row in enumerate(rows, 1):
            names = [normalized(cell) for cell in row]
            found = {field: names.index(name) for field, aliases in ALIASES.items()
                     for name in aliases if name in names}
            if all(field in found for field in REQUIRED):
                header, columns = number, found
                break
            if number >= HEADER_ROWS:
                break
        if header is None:
            first_problem = first_problem or (sheet.title, [LABELS[field] for field in REQUIRED])
            continue
        return read_rows(rows, columns, header, sheet.title)
    if not first_problem:
        raise ValueError('A planilha não tem abas para ler.')
    title, labels = first_problem
    raise ValueError('Não encontrei as colunas de custo na planilha. Confira o cabeçalho: ' + ', '.join(labels)
                     + ' (aba ' + title + ').')


def read_rows(rows, columns, header, title):
    lines, issues, skipped = [], [], 0
    for number, row in enumerate(rows, header + 1):
        if number - header > MAX_SHEET_ROWS:
            raise ValueError('A planilha tem mais de ' + f'{MAX_SHEET_ROWS:,}'.replace(',', '.') + ' linhas de custo. Divida o arquivo por período.')
        cells = {field: (row[index] if index < len(row) else None) for field, index in columns.items()}
        if not any(clean(value) for value in cells.values()):
            continue
        problem = None
        code = fleet_key(cells['code'])
        if not code:
            problem = 'sem código de equipamento'
        elif len(code) > 40:
            problem = 'código de equipamento longo demais'
        try:
            total = money(cells['total'])
        except ValueError:
            total = None
            problem = problem or 'valor total inválido'
        qty = 0.0
        if 'qty' in cells and clean(cells['qty']):
            try:
                qty = money(cells['qty'], 3)
            except ValueError:
                problem = problem or 'quantidade inválida'
        if problem:
            skipped += 1
            if len(issues) < MAX_ISSUES:
                issues.append(f'Linha {number}: {problem}; ignorada.')
            continue
        try:
            posting_day=finance_integrity.posting_day(cells.get('posting_day'))
        except ValueError:
            posting_day=''
            if len(issues)<MAX_ISSUES: issues.append(f'Linha {number}: data inválida; custo sem apropriação temporal.')
        external_id=clean(cells.get('external_id'))
        if len(external_id)>160: raise ValueError(f'Linha {number}: identificador de lançamento longo demais.')
        lines.append(dict(row=number, code=code, os=clean(cells['os'])[:120], total=total, qty=qty, posting_day=posting_day, external_id=external_id,
                          **{field: clean(cells.get(field))[:limit] for field, limit in
                             (('item_code', 60), ('item', 160), ('system', 60))}))
    if not lines:
        raise ValueError('A planilha não tem linhas de custo válidas.')
    identifiers=[line['external_id'] for line in lines]
    if any(identifiers) and not all(identifiers): raise ValueError('Todos os lançamentos precisam de ID para atualização incremental.')
    if any(identifiers) and len(set(identifiers))!=len(identifiers): raise ValueError('IDs de lançamento duplicados no arquivo. Corrija a fonte.')
    mode='balance' if set(columns)==set(REQUIRED) else 'incremental' if all(identifiers) else 'snapshot'
    if mode=='balance':
        keys=set()
        for line in lines:
            key=cost_key(line['code'],line['os'])
            if order_key(line['os']) in NO_ORDER: raise ValueError('Saldo sem O.S. válida na linha '+str(line['row']))
            if key in keys: raise ValueError('Par frota/O.S. duplicado na base de saldos: '+str(key))
            keys.add(key)
    return dict(lines=lines, issues=issues, skipped=skipped, sheet=title, mode=mode)


# ---------------------------------------------------------------- associação com os equipamentos do PCM

def fleet_index(fleets):
    exact, digits = {}, defaultdict(set)
    for fleet in sorted(fleets):
        k=fleet_key(fleet)
        exact[k]=fleet if k not in exact else None
        number = re.sub(r'\D', '', fleet).lstrip('0')
        if number:
            digits[number].add(fleet)
    return exact, digits


def match_fleet(code, index):
    """Equipamento do PCM para o código da planilha: igual ao código ou, só com números, a única frota com esse número."""
    exact, digits = index
    key = fleet_key(code)
    if key in exact:
        return exact[key] or '', False
    if key.isdigit():
        found = digits.get(key.lstrip('0') or '0', ())
        if len(found) == 1:
            return next(iter(found)), True
    return '', False


def match_all(codes, fleets):
    index = fleet_index(fleets)
    return {code: match_fleet(code, index) for code in set(codes)}


# ---------------------------------------------------------------- datas

def to_day(value):
    return str(value)[:10]


def baseline_orders(tasks, plan_rows):
    current={(task['fleet'],task['id']):task.get('os') for task in tasks}
    orders=defaultdict(list)
    for row in plan_rows:
        # A O.S. pode ser cadastrada depois que a programação é aprovada.
        fleet, ident = row['fleet'],row['id']
        order=order_key(current.get((fleet,ident),row.get('os')))
        if order not in NO_ORDER:
            orders[(fleet,order)].append(row)
    result={}
    for key, stages in orders.items():
        shares=defaultdict(Fraction)
        for stage in stages:
            slots=stage.get('slots') or ()
            hours=defaultdict(Fraction)
            for slot in slots:
                amount=slot.get('minutes',0)
                if amount>0 and slot.get('start'):
                    hours[to_day(slot['start'])]+=Fraction(str(amount))
            total=sum(hours.values())
            if not total:
                break
            for day,minutes in hours.items():
                shares[day]+=minutes/(total*len(stages))
        else:
            result[key]=dict(shares)
    return result


def allocate_cents(cents, shares):
    """Conserva o valor da O.S., com arredondamento determinístico, inclusive em estornos."""
    exact={day:abs(cents)*share for day,share in shares.items()}
    allocated={day:int(value) for day,value in exact.items()}
    remainder=abs(cents)-sum(allocated.values())
    for day in sorted(exact,key=lambda day:(allocated[day]-exact[day],day))[:remainder]:
        allocated[day]+=1
    return {day:(-value if cents<0 else value) for day,value in allocated.items()}


def planned_days(amount, rows):
    """Custo planejado do equipamento distribuído pelos dias do cronograma, na proporção das horas planejadas."""
    weights = defaultdict(float)
    for row in rows:
        for slot in row.get('slots') or ():
            weights[to_day(slot['start'])] += slot['weight']
    total = sum(weights.values())
    if total <= 0:
        return {}
    return {day: amount * weight / total for day, weight in sorted(weights.items())}


# ---------------------------------------------------------------- gravação

def stored_costs(db):
    totals={}
    for row in db.execute('SELECT code,os,COUNT(*) n,SUM(total) total,MAX(batch) batch FROM cost_line GROUP BY code,os'):
        key=cost_key(row['code'],row['os']); old=totals.get(key,(0,0,0))
        totals[key]=(max(old[0],row['batch']),old[1]+row['n'],old[2]+row['total'])
    return totals,set()


def review_token(db, digest, revision=None):
    last = db.execute("SELECT COALESCE(MAX(id),0) FROM cost_batch WHERE kind IN ('import','clear')").fetchone()[0]
    return f'{last}.{revision}.{digest}'


def linked_orders(tasks,plan_rows):
    current={(t['fleet'],t['id']):t.get('os') for t in tasks}
    result=defaultdict(set)
    for r in plan_rows:
        order=order_key(current.get((r['fleet'],r['id']),r.get('os')))
        if order not in NO_ORDER: result[(r['fleet'],order)].add(r['id'])
    return result


def active_balance_keys(db):
    return {cost_key(r['code'],r['os']) for r in db.execute("SELECT c.code,c.os FROM cost_line c JOIN cost_balance_observation b ON b.batch=c.batch AND b.code=c.code AND b.os=c.os")}


def replacement_rows(db,data):
    mode=data.get('mode','snapshot')
    keys_in={cost_key(l['code'],l['os']) for l in data['lines']}
    active=active_balance_keys(db)
    if mode!='balance' and keys_in.intersection(active):
        raise ValueError('O.S. já controlada por saldo acumulado. Não misture com lançamentos detalhados.')
    if mode=='balance' and len(keys_in)!=len(data['lines']):
        raise ValueError('A base de saldos deve conter um único valor por frota/O.S.')
    if mode=='incremental':
        keys={l['external_id']:cost_key(l['code'],l['os']) for l in data['lines']}
        result=[]
        for r in db.execute('SELECT c.*,m.posting_day,m.external_id FROM cost_line c JOIN cost_line_meta m ON c.id=m.line_id'):
            if r['external_id'] in keys:
                if keys[r['external_id']]!=cost_key(r['code'],r['os']): raise ValueError('ID de lançamento já associado a outra frota/O.S. Concilie na origem.')
                result.append(dict(r))
        # Do not silently mix legacy snapshots and incremental IDs for the same pair.
        legacy={cost_key(r['code'],r['os']) for r in db.execute("SELECT c.code,c.os FROM cost_line c LEFT JOIN cost_line_meta m ON c.id=m.line_id WHERE COALESCE(m.external_id,'')='' ")}
        if legacy.intersection(keys.values()): raise ValueError('O.S. contém lançamentos históricos sem ID. Importe um retrato completo após conciliar a origem.')
        return result
    keys={cost_key(l['code'],l['os']) for l in data['lines']}
    result=[dict(r) for r in db.execute('SELECT c.*,m.posting_day,m.external_id FROM cost_line c LEFT JOIN cost_line_meta m ON c.id=m.line_id') if cost_key(r['code'],r['os']) in keys]
    if mode!='balance' and any(r['external_id'] for r in result) and not all(l.get('external_id') for l in data['lines']): raise ValueError('Não substitua lançamentos identificados por uma planilha sem IDs.')
    if mode=='balance' and any(r['posting_day'] or r['external_id'] for r in result):
        raise ValueError('Há lançamentos detalhados nesta O.S. Concilie a mudança de fonte antes de substituir por saldo.')
    return result


def review(db,data,fleets,tasks,plan_rows=()):
    lines=data['lines']; matches=match_all((l['code'] for l in lines),fleets); orders=linked_orders(tasks,plan_rows)
    from routine_maintenance import listing
    ambiguous={(o['fleet'],order_key(o.get('os'))) for o in listing(db)}
    spellings={}
    for l in lines:
        key=cost_key(l['code'],l['os']); previous=spellings.setdefault(key,l['os'])
        if previous!=l['os']: raise ValueError('Grafias diferentes da mesma O.S. no arquivo. Padronize a fonte antes de importar.')
    keys=set(spellings); old=replacement_rows(db,data)
    balance=data.get('mode')=='balance'
    missing=[]; opening=changed=0; variation=0
    if balance:
        data['_observation_links'] = {(line['code'], line['os']): balance_links.classify(
            matches, orders, ambiguous, line['code'], line['os']) for line in lines}
        active=active_balance_keys(db)
        known=stored_costs(db)[0]
        # Reject aliases that would otherwise count the same canonical PCM pair twice.
        aliases={}; index=fleet_index(fleets)
        for code,order in sorted(set(known)|keys):
            fleet=match_fleet(code,index)[0]
            if fleet:
                pair=(fleet,order)
                prior=aliases.setdefault(pair,code)
                if prior!=code: raise ValueError('Códigos diferentes para a mesma frota/O.S. Padronize a fonte: '+prior+' / '+code)
        missing=sorted(active-keys)
        for line in lines:
            key=cost_key(line['code'],line['os'])
            if key not in active: opening+=1
            else:
                delta=round(line['total']*100)-round(known[key][2]*100)
                variation+=delta; changed+=bool(delta)
    total=sum(l['total'] for l in lines); replaced=sum(r['total'] for r in old)
    unmatched=defaultdict(lambda:[0,0.0]); linked=dated=0
    for l in lines:
        fleet=matches[l['code']][0]
        if (fleet,order_key(l['os'])) not in orders or (not balance and (fleet,order_key(l['os'])) in ambiguous):
            label=l['code']; unmatched[label][0]+=1; unmatched[label][1]+=l['total']
        else:
            linked+=l['total']; dated+=l['total'] if balance or l.get('posting_day') else 0
    oldkeys={cost_key(r['code'],r['os']) for r in old}; negatives=[l['total'] for l in lines if l['total']<0]
    current=db.execute('SELECT COALESCE(SUM(total),0) FROM cost_line').fetchone()[0]
    return dict(sheet=data['sheet'],lines=len(lines),orders=len(keys),codes=len(matches),total=round(total,2),mode=data.get('mode','snapshot'),
        negative_lines=len(negatives),negative_total=round(sum(negatives),2),matched_codes=sum(bool(v[0]) for v in matches.values()),matched_total=round(linked,2),
        dated_total=round(dated,2),estimated_total=round(linked-dated,2),unmatched=[dict(code=k,lines=v[0],total=round(v[1],2)) for k,v in sorted(unmatched.items())[:10]],
        unmatched_codes=len(unmatched),unmatched_total=round(sum(v[1] for v in unmatched.values()),2),by_number=[],new_orders=len(keys-oldkeys),replaced_orders=len(oldkeys),
        balance_opening=opening,balance_changed=changed,balance_variation=variation/100,balance_missing=len(missing),balance_missing_total=round(sum(known[k][2] for k in missing),2) if balance else 0,replaced_lines=len(old),replaced_total=round(replaced,2),total_after=round(current-replaced+total,2),legacy_alias_orders=0,issues=data['issues'],skipped=data['skipped'])


def import_lines(db,data,author,stamp,digest,summary):
    # All replacements are archived before writing; rollback on any failure.
    if data.get('skipped'): raise ValueError('A importação possui linhas inválidas. Corrija a fonte antes de gravar.')
    old=replacement_rows(db,data)
    if data.get('mode')=='balance': finance_integrity.posting_day(str(stamp)[:10])
    batch=db.execute('INSERT INTO cost_batch(stamp,author,kind,data) VALUES(?,?,?,?)',(stamp,author,'import',encode(dict(summary,arquivo=digest)))).lastrowid
    for row in old:
        db.execute('INSERT INTO cost_line_history(batch,data) VALUES(?,?)',(batch,encode(row)))
        db.execute('DELETE FROM cost_line WHERE id=?',(row['id'],))
    for line in data['lines']:
        ident=db.execute('INSERT INTO cost_line(batch,code,os,item_code,item,system,qty,total) VALUES(?,?,?,?,?,?,?,?)',(batch,line['code'],line['os'],line['item_code'],line['item'],line['system'],line['qty'],line['total'])).lastrowid
        db.execute('INSERT INTO cost_line_meta(line_id,posting_day,external_id) VALUES(?,?,?)',(ident,line.get('posting_day',''),line.get('external_id','')))
        if data.get('mode')=='balance':
            db.execute('INSERT INTO cost_balance_observation(batch,code,os,cents) VALUES(?,?,?,?)',(batch,line['code'],line['os'],round(line['total']*100)))
            balance_links.write(db, batch, line['code'], line['os'],
                                data['_observation_links'][line['code'], line['os']], 'observado_na_coleta')
    return batch


def clear_lines(db, author, stamp):
    count, total = db.execute('SELECT COUNT(*),COALESCE(SUM(total),0) FROM cost_line').fetchone()
    if not count:
        raise ValueError('Não há custos importados para excluir.')
    batch=db.execute('INSERT INTO cost_batch(stamp,author,kind,data) VALUES(?,?,?,?)',
               (stamp, author, 'clear', encode(dict(lines=count, total=round(total, 2))))).lastrowid
    for row in db.execute('SELECT c.*,m.posting_day,m.external_id FROM cost_line c LEFT JOIN cost_line_meta m ON c.id=m.line_id').fetchall():
        db.execute('INSERT INTO cost_line_history(batch,data) VALUES(?,?)',(batch,encode(dict(row))))
    db.execute('DELETE FROM cost_line')
    return count


def save_plans(db, values, fleets, author, stamp):
    """Grava (ou remove, com null) o custo planejado dos equipamentos informados."""
    if not isinstance(values, dict) or not values or len(values) > MAX_PLAN_VALUES:
        raise ValueError('Informe o custo planejado de pelo menos um equipamento.')
    for fleet, amount in values.items():
        if fleet not in fleets:
            raise ValueError(f'A frota {fleet} não está cadastrada.')
        if amount is None:
            db.execute('DELETE FROM cost_plan WHERE fleet=?', (fleet,))
            continue
        try:
            value = money(amount)
        except ValueError:
            raise ValueError(f'Confira o custo planejado da frota {fleet}.') from None
        if value < 0:
            raise ValueError(f'O custo planejado da frota {fleet} não pode ser negativo.')
        db.execute('INSERT INTO cost_plan(fleet,amount,author,stamp) VALUES(?,?,?,?) ON CONFLICT(fleet) DO UPDATE SET '
                   'amount=excluded.amount,author=excluded.author,stamp=excluded.stamp', (fleet, value, author, stamp))
    return len(values)


# ---------------------------------------------------------------- leitura para a tela

def latest_batch(db):
    row = db.execute("SELECT id,stamp,author,data FROM cost_batch WHERE kind='import' ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    details = json.loads(row['data'])
    return dict(id=row['id'], stamp=row['stamp'], author=row['author'], lines=details.get('lines'),
                orders=details.get('orders'), total=details.get('total'))


def comparison_at_cut(data, fleets):
    """Sum the current cut used by the dashboard for the fleets in a report's scope."""
    selected = set(fleets)
    undated = defaultdict(list)
    for line in data['lines']:
        if line[0] in selected and not line[8]:
            undated[line[0]].append(line[6])
    source = data['cut_totals']
    rows = {fleet: {**source.get(fleet, dict(budget=None, planned=0, real=0)),
                    'undated': math.fsum(undated.get(fleet, ()))}
            for fleet in sorted(selected & (source.keys() | undated.keys()))}
    approved = [row for row in rows.values() if row['budget'] is not None]
    planned = math.fsum(row['planned'] for row in approved)
    comparable = math.fsum(row['real'] for row in approved)
    pending = [row['cents'] for row in data['source_summary']['records']
               if row['fleet'] in selected and row['disposition'] == 'pending'
               and (not row['day'] or row['day'] <= data['today'])]
    return dict(rows=rows, budget=math.fsum(row['budget'] for row in approved) if approved else None,
                planned=planned if approved else None, comparable=comparable if approved else None,
                deviation=comparable-planned if approved else None,
                real=math.fsum(row['real'] for row in rows.values()),
                unplanned=math.fsum(row['real'] for row in rows.values() if row['budget'] is None),
                undated=math.fsum(row['undated'] for row in rows.values()),
                pending=sum(pending)/100, pending_count=len(pending))


def build(db, *, fleets, tasks, plan_rows, today, allowed=None, everyone=True, physical_id=None,
          review_equipment=None, review_identity=None):
    """Only costs with a known reform O.S.; unallocated days stay separate."""
    allowed=allowed or (lambda fleet: True)
    orders=linked_orders(tasks,plan_rows)
    # If a pair also belongs to a routine order, it is ambiguous, not duplicated.
    from routine_maintenance import listing
    routines=listing(db)
    routine_keys={(o['fleet'],order_key(o.get('os'))) for o in routines}
    stored=db.execute('SELECT c.*,m.posting_day,m.external_id FROM cost_line c LEFT JOIN cost_line_meta m ON c.id=m.line_id ORDER BY c.id').fetchall()
    matches=match_all((r['code'] for r in stored),fleets)
    legacy_batches=defaultdict(set)
    for r in stored:
        if not r['posting_day'] and not r['external_id']:
            legacy_batches[cost_key(r['code'],r['os'])].add(r['batch'])
    aliases_seen=set()
    cut = str(today)
    history, last_observation = balance_links.at_cut(db, cut)
    active = active_balance_keys(db)
    postings = []
    for r in stored:
        pair = cost_key(r['code'], r['os'])
        if pair in active:
            continue
        fleet = matches[r['code']][0]
        if fleet and not allowed(fleet):
            continue
        if not r['posting_day'] and not r['external_id']:
            batches = legacy_batches[pair]
            if len(batches) > 1 and (fleet or everyone):
                aliases_seen.add(pair)
            if r['batch'] != max(batches):
                continue
        key = (fleet, order_key(r['os']))
        postings.append((r, fleet, key, bool(fleet and key in orders and key not in routine_keys)))
    reset, saved = cost_order_review.decisions(db, cut)
    excluded, order_review = set(), None
    if saved or review_equipment is not None:
        excluded, order_review = cost_order_review.evaluate(
            db, postings, history, tasks=tasks, routines=routines, equipment=review_equipment,
            identity=review_identity, cut=cut, allowed=allowed, reset=reset, saved=saved)
    lines=[]; balance_history=[]; observed_fleets=set(); observed_first={}; observed_last={}; real_days=defaultdict(lambda:defaultdict(int)); unmatched={}; stage_costs=defaultdict(int); stage_unassigned=defaultdict(int)

    def add_unmatched(code, service, fleet, cents, reason):
        label=(fleet or code)+' / '+(service or 'sem O.S.')
        item=unmatched.setdefault(label, dict(code=label, fleet=fleet or '', os=service or '', lines=0, total=0, reasons=set()))
        item['lines']+=1
        item['total']+=cents
        item['reasons'].add(reason)
    for observations in sorted(history.values(), key=lambda seq: (seq[-1]['batch'],seq[-1]['code'],seq[-1]['os'])):
        # Reconcile each published balance with the association attached to THAT batch.
        previous_fleet, previous = None, 0
        visible_observations = []
        for h in observations:
            fleet = h['fleet']
            day = h['stamp'][:10]
            stages = json.loads(h['stages'])
            linked = bool(fleet and stages)
            excluded_observation = (fleet, order_key(h['os'])) in excluded
            assigned = fleet if linked and allowed(fleet) and not excluded_observation else None
            if previous_fleet and previous_fleet != assigned:
                real_days[previous_fleet][day] -= previous
            if assigned:
                real_days[assigned][day] += h['cents'] - (previous if previous_fleet == assigned else 0)
                observed_fleets.add(assigned)
                observed_first.setdefault(assigned, day)
                observed_first[assigned] = min(observed_first[assigned], day)
                observed_last[assigned] = max(observed_last.get(assigned, day), day)
            previous_fleet, previous = assigned, h['cents']
            if not excluded_observation and (fleet and allowed(fleet) or not fleet and everyone):
                visible_observations.append(dict(batch=h['batch'],stamp=h['stamp'],fleet=fleet,
                    stages=stages,shared_routine=bool(h['shared_routine']),origin=h['origin'],cents=h['cents']))
        if not visible_observations:
            continue
        h = observations[-1]
        if not (h['fleet'] and allowed(h['fleet']) or not h['fleet'] and everyone):
            continue
        if (h['fleet'], order_key(h['os'])) in excluded:
            continue
        balance_history.append(dict(fleet=h['fleet'] or h['code'],os=h['os'],missing=h['batch']!=last_observation,
            first=visible_observations[0]['stamp'],last=h['stamp'],
            values=[[v['stamp'],v['cents']/100] for v in visible_observations],links=visible_observations))
        if not previous_fleet:
            reason='Vínculo da coleta sem comprovação' if h['origin']=='legado_sem_vinculo_comprovado' else (
                'O.S. sem etapa de reforma vinculada na coleta' if h['fleet'] else 'Código sem associação confirmada a uma frota')
            add_unmatched(h['code'], h['os'], h['fleet'], h['cents'], reason)
            continue
        stages=json.loads(h['stages'])
        if len(stages)==1 and not h['shared_routine']:
            stage_costs[stages[0]]+=previous
        else:
            stage_unassigned[previous_fleet]+=previous
        lines.append([previous_fleet,h['os'],UNKNOWN_SYSTEM,'','',1,previous/100,BY_ORDER,h['stamp'][:10],'balance'])
    for r, fleet, key, linked in postings:
        cents=round(r['total']*100)
        day=r['posting_day'] or ''
        if day and day>cut: continue
        if not linked:
            if fleet or everyone:
                reason=('Código sem associação confirmada a uma frota' if not fleet else
                        'O.S. também vinculada a uma ordem de rotina' if key in routine_keys else
                        'O.S. sem etapa de reforma vinculada')
                add_unmatched(r['code'], r['os'], fleet, cents, reason)
            continue
        if key in excluded:
            continue
        if day: real_days[fleet][day]+=cents
        stages=orders[key]
        if len(stages)==1: stage_costs[next(iter(stages))]+=cents
        else: stage_unassigned[fleet]+=cents
        lines.append([fleet,r['os'],r['system'] or UNKNOWN_SYSTEM,r['item_code'],r['item'],r['qty'],cents/100,BY_ORDER if day else BY_WINDOW,day,'posting'])
    import financial_sources
    source_summary=financial_sources.consolidate(db,tasks,fleets,allowed,today,lines,real_days,stage_costs)
    draft={r['fleet']:r['amount'] for r in db.execute('SELECT fleet,amount FROM cost_plan') if allowed(r['fleet'])}
    ref=finance_integrity.latest(db,physical_id)
    plans={f:v/100 for f,v in ref['budgets'].items() if allowed(f)} if ref else {}
    curve={f:{day:v/100 for day,v in days.items()} for f,days in ref['days'].items() if allowed(f)} if ref else {}
    stages=[dict(id=k,fleet=v['fleet'],planned=v['cents']/100,real=stage_costs[k]/100 if k in stage_costs else None) for k,v in (ref['stages'].items() if ref else []) if allowed(v['fleet'])]
    cut_totals={fleet:dict(
        budget=plans.get(fleet),
        planned=sum(value for day,value in ref['days'].get(fleet,{}).items() if day<=cut)/100 if fleet in plans else 0,
        real=sum(value for day,value in real_days.get(fleet,{}).items() if day<=cut)/100)
        for fleet in sorted(plans.keys() | real_days.keys())}
    result = dict(today=cut,imported=latest_batch(db) if everyone else None,plan=plans,draft_plan=draft,lines=lines,source_summary=source_summary,cut_totals=cut_totals,
        physical_id=physical_id,financial_baseline={k:ref.get(k) for k in ('id','physical_id','stamp','method','scope','reason','window','cost_basis','payment_forecast')} if ref else None,stages=stages,
        stage_unassigned={f:v/100 for f,v in stage_unassigned.items()},planned_days=curve,
        real_days={f:{day:[v/100,0] for day,v in sorted(days.items())} for f,days in real_days.items()},
        windows={f:[min(days),max(days),'balance' if f in observed_fleets else 'posting'] for f,days in real_days.items()},observed_first=observed_first,observed_last=observed_last,balance_mode=bool(observed_fleets),balance_history=balance_history,legacy_alias_orders=len(aliases_seen),
        unmatched=[{**item, 'total': item['total']/100, 'reasons': sorted(item['reasons'])} for _,item in sorted(unmatched.items())])
    if review_equipment is not None:
        result['order_review'] = order_review
    return result
