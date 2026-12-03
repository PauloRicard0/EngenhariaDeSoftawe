"""Referência financeira imutável e metadados de lançamentos (SQLite)."""
from datetime import date, datetime, timedelta
from fractions import Fraction
from collections import defaultdict
import json

SCHEMA = '''
CREATE TABLE IF NOT EXISTS cost_line_meta(line_id INTEGER PRIMARY KEY REFERENCES cost_line(id) ON DELETE CASCADE, posting_day TEXT NOT NULL DEFAULT '', external_id TEXT NOT NULL DEFAULT '');
CREATE UNIQUE INDEX IF NOT EXISTS cost_external_id ON cost_line_meta(external_id) WHERE external_id<>'';
CREATE TABLE IF NOT EXISTS cost_line_history(id INTEGER PRIMARY KEY, batch INTEGER NOT NULL REFERENCES cost_batch(id), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cost_balance_observation(
 batch INTEGER NOT NULL REFERENCES cost_batch(id), code TEXT NOT NULL, os TEXT NOT NULL,
 cents INTEGER NOT NULL, PRIMARY KEY(batch,code,os));
CREATE INDEX IF NOT EXISTS cost_balance_pair ON cost_balance_observation(code,os,batch);
CREATE TABLE IF NOT EXISTS financial_baseline(id INTEGER PRIMARY KEY, physical_id INTEGER REFERENCES baseline(id), stamp TEXT NOT NULL, author TEXT NOT NULL, data TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS financial_baseline_no_update BEFORE UPDATE ON financial_baseline BEGIN SELECT RAISE(ABORT,'Baseline financeira protegida'); END;
CREATE TRIGGER IF NOT EXISTS financial_baseline_no_delete BEFORE DELETE ON financial_baseline BEGIN SELECT RAISE(ABORT,'Baseline financeira protegida'); END;
'''


def migrate(db):
    """Schema 22: preserve references and their IDs while allowing an independent budget.

    The caller owns the migration transaction and backup. No approved reference is modified;
    only the optional link to the physical baseline changes its SQL constraint.
    """
    columns = {row[1]: row for row in db.execute('PRAGMA table_info(financial_baseline)')}
    if not columns or not columns['physical_id'][3]:
        return
    db.execute('CREATE TABLE financial_baseline_v22(id INTEGER PRIMARY KEY, physical_id INTEGER REFERENCES baseline(id), stamp TEXT NOT NULL, author TEXT NOT NULL, data TEXT NOT NULL)')
    db.execute('INSERT INTO financial_baseline_v22(id,physical_id,stamp,author,data) SELECT id,physical_id,stamp,author,data FROM financial_baseline')
    db.execute('DROP TRIGGER IF EXISTS financial_baseline_no_update')
    db.execute('DROP TRIGGER IF EXISTS financial_baseline_no_delete')
    db.execute('DROP TABLE financial_baseline')
    db.execute('ALTER TABLE financial_baseline_v22 RENAME TO financial_baseline')
    db.execute("CREATE TRIGGER financial_baseline_no_update BEFORE UPDATE ON financial_baseline BEGIN SELECT RAISE(ABORT,'Baseline financeira protegida'); END")
    db.execute("CREATE TRIGGER financial_baseline_no_delete BEFORE DELETE ON financial_baseline BEGIN SELECT RAISE(ABORT,'Baseline financeira protegida'); END")

def posting_day(value):
    if isinstance(value, datetime): return value.date().isoformat()
    if isinstance(value, date): return value.isoformat()
    text=str(value or '').strip()
    if not text: return ''
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d/%m/%Y %H:%M:%S','%Y-%m-%d %H:%M:%S'):
        try: return datetime.strptime(text,fmt).date().isoformat()
        except ValueError: pass
    raise ValueError('Data de lançamento inválida')

def latest(db, physical_id):
    # A new physical revision does not silently discard an approved financial commitment.
    # physical_id remains provenance, not the validity of the current financial reference.
    row=db.execute('SELECT * FROM financial_baseline ORDER BY id DESC LIMIT 1').fetchone()
    return dict(id=row['id'],physical_id=row['physical_id'],stamp=row['stamp'],author=row['author'],**json.loads(row['data'])) if row else None


def independent_days(budgets, *, budget_days, budget_window, reason):
    """Explicit cost appropriation calendar; never inferred from execution or cash payments."""
    from costs import allocate_cents, money
    reason = str(reason or '').strip()
    if not 5 <= len(reason) <= 500:
        raise ValueError('Informe a justificativa da referência financeira independente (5 a 500 caracteres).')
    if budget_days is not None and budget_window is not None:
        raise ValueError('Escolha uma janela de apropriação ou marcos de custo, sem combinar os dois métodos.')
    if budget_window is not None:
        if not isinstance(budget_window, dict):
            raise ValueError('Informe a janela de apropriação do orçamento.')
        try:
            start = date.fromisoformat(budget_window.get('start', ''))
            end = date.fromisoformat(budget_window.get('end', ''))
        except (TypeError, ValueError):
            raise ValueError('Informe início e fim válidos para a apropriação do orçamento.') from None
        count = (end-start).days+1
        if not 1 <= count <= 1100:
            raise ValueError('A janela financeira deve ter de 1 a 1.100 dias.')
        weights = {(start+timedelta(days=n)).isoformat(): Fraction(1, count) for n in range(count)}
        days = {fleet: allocate_cents(cents, weights) for fleet,cents in budgets.items()}
        return dict(days=days, stages={}, method='apropriacao_linear_calendario', reason=reason,
                    scope='financial_independent', window=dict(start=start.isoformat(), end=end.isoformat()),
                    cost_basis='appropriation', payment_forecast=False)
    if not isinstance(budget_days, dict) or set(budget_days) != set(budgets):
        raise ValueError('Informe marcos de custo para todas as frotas orçadas, sem frotas externas.')
    days = {}
    for fleet,cents in budgets.items():
        entries = budget_days[fleet]
        if not isinstance(entries, dict) or not 1 <= len(entries) <= 1100:
            raise ValueError('Informe de 1 a 1.100 marcos de custo por frota.')
        dated = {}
        for stamp,amount in entries.items():
            day = posting_day(stamp)
            if not day or day in dated:
                raise ValueError('Use datas distintas e válidas nos marcos financeiros.')
            dated[day] = round(money(amount)*100)
        if any(value<0 for value in dated.values()) or sum(dated.values())!=cents:
            raise ValueError('Os marcos de custo não fecham com o orçamento da frota '+fleet)
        days[fleet] = dated
    return dict(days=days, stages={}, method='marcos_financeiros_explicitos', reason=reason,
                scope='financial_independent', cost_basis='appropriation', payment_forecast=False)


def approve(db, physical, author, stamp, *, stage_values=None, expected=None,
            budget_days=None, budget_window=None, budget_reason=''):
    from costs import allocate_cents, money
    independent = budget_days is not None or budget_window is not None
    if not physical and not independent:
        raise ValueError('Escolha uma janela financeira independente ou aprove um planejamento físico para distribuir por horas.')
    prior=latest(db,physical['id'] if physical else None)
    if (prior['id'] if prior else None)!=expected: raise ValueError('A referência financeira mudou. Atualize a página.')
    budgets={r['fleet']:round(r['amount']*100) for r in db.execute('SELECT fleet,amount FROM cost_plan')}
    if not budgets: raise ValueError('Cadastre o orçamento antes de aprovar.')
    if independent:
        if stage_values is not None:
            raise ValueError('Valores por etapa pertencem à distribuição pela baseline física.')
        data = dict(budgets=budgets, **independent_days(budgets, budget_days=budget_days,
                    budget_window=budget_window, reason=budget_reason))
        return db.execute('INSERT INTO financial_baseline(physical_id,stamp,author,data) VALUES(NULL,?,?,?)',
                          (stamp,author,json.dumps(data,allow_nan=False))).lastrowid
    rows=physical['plan']['rows']; by_fleet=defaultdict(list)
    for r in rows: by_fleet[r['fleet']].append(r)
    if set(budgets)-set(by_fleet): raise ValueError('Há orçamento de frota fora da baseline física. Regularize antes de aprovar.')
    stages={}; days={}
    if stage_values is not None and (not isinstance(stage_values,dict) or set(stage_values)!={r['id'] for f in budgets for r in by_fleet[f]}):
        raise ValueError('Informe todas as etapas das frotas orçadas, sem etapas externas.')
    for fleet,cents in budgets.items():
        weights={}; daily={}
        for r in by_fleet[fleet]:
            w=defaultdict(Fraction)
            for s in r.get('slots') or []:
                amount=Fraction(str(s.get('weight',s.get('minutes',0))))
                if amount>0: w[posting_day(str(s['start'])[:10])]+=amount
            if not w: raise ValueError('Etapa sem carga diária na baseline: '+r['id'])
            daily[r['id']]=w; weights[r['id']]=sum(w.values())
        shares={k:v/sum(weights.values()) for k,v in weights.items()}
        split=allocate_cents(cents,shares) if stage_values is None else {k:round(money(stage_values[k])*100) for k in weights}
        if any(v<0 for v in split.values()) or sum(split.values())!=cents: raise ValueError('Orçamento das etapas não fecha com a frota '+fleet)
        for ident,value in split.items():
            w=daily[ident]; dated=allocate_cents(value,{k:v/sum(w.values()) for k,v in w.items()})
            stages[ident]={'fleet':fleet,'cents':value,'days':dated}
            for day,amount in dated.items(): days.setdefault(fleet,{}).setdefault(day,0); days[fleet][day]+=amount
    data={'budgets':budgets,'stages':stages,'days':days,'method':'manual_por_etapa' if stage_values is not None else 'proporcional_horas_aprovadas',
          'scope':'physical_baseline', 'cost_basis':'appropriation', 'payment_forecast':False}
    return db.execute('INSERT INTO financial_baseline(physical_id,stamp,author,data) VALUES(?,?,?,?)',(physical['id'],stamp,author,json.dumps(data,allow_nan=False))).lastrowid
