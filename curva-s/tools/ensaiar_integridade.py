"""Audita o backup escolhido e concilia a amostra em cópia temporária, sem iniciar o servidor."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import costs
import recovery_check
import release_fingerprint
import storage
from catalog_validation import known_fleets
from excel_preview import review_excel


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def cents(value):
    return int(Decimal(str(value))*100)


def inspect(source, sample):
    before=digest(source)
    report={'source_sha256':before,'fingerprint':release_fingerprint.fingerprint(Path(__file__).resolve().parents[1])}
    with tempfile.TemporaryDirectory(prefix='pcm-integridade-') as folder:
        path=Path(folder)/'ensaio.sqlite3'
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(path)) as dst:
            if src.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                raise ValueError('O SQLite de origem requer revisão.')
            src.backup(dst)
        result=recovery_check.check(path)
        report['restore']={k:v for k,v in result.items() if k not in ('source','source_date')}
        if sample:
            payload=sample.read_bytes()
            parsed=review_excel(payload,costs.read_workbook)
            if parsed['mode']!='balance':
                raise ValueError('Selecione a amostra de saldo por código e O.S.')
            store=storage.Store(path)
            stamp=datetime.now(timezone.utc).isoformat()
            with store.db(True,actor='Ensaio isolado') as db:
                conf,_=store.config(db)
                base,_=store.baselines(db)
                tasks=store.tasks(db,include_archived=True)
                rows=base['plan']['rows'] if base else []
                fleets=known_fleets(conf,tasks,rows)
                review=costs.review(db,parsed,fleets,tasks,rows)
                costs.import_lines(db,parsed,'Ensaio isolado',stamp,digest(sample),review)
                linked=cents(review['matched_total'])
                unmatched=cents(review['unmatched_total'])
                total=sum(cents(v['total']) for v in parsed['lines'])
                if linked+unmatched!=total:
                    raise ValueError('Prévia divergente em centavos.')
                batch=db.execute('SELECT MAX(id) FROM cost_batch').fetchone()[0]
                saved=db.execute('SELECT COUNT(*),SUM(cents) FROM cost_balance_observation WHERE batch=?',(batch,)).fetchone()
                if (saved[0],saved[1])!=(len(parsed['lines']),total):
                    raise ValueError('O lote gravado diverge da fonte.')
                report['sample']={'sha256':digest(sample),'pairs':saved[0],'centavos':total,
                                  'linked_cents':linked,'unmatched_cents':unmatched,'mode':parsed['mode']}
    report['source_unchanged']=digest(source)==before
    if not report['source_unchanged']:
        raise ValueError('O arquivo de origem mudou durante o ensaio.')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup_sqlite',type=Path)
    parser.add_argument('--amostra',type=Path)
    args=parser.parse_args()
    print(json.dumps(inspect(args.backup_sqlite,args.amostra),ensure_ascii=False,indent=2))
