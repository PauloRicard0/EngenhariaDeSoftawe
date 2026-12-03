"""Local, read-only PCM Server diagnosis and isolated recovery rehearsal."""
import argparse
import json
import sqlite3
from pathlib import Path
import preflight
import recovery_check
import update_center


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    health=sub.add_parser('instalacao');health.add_argument('config',type=Path);health.add_argument('--online',action='store_true')
    backup=sub.add_parser('backup');backup.add_argument('arquivo',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.action=='instalacao':
            checks=preflight.run(args.config,running=args.online)
            result={'version':update_center.packaged_version(),'checks':checks}
            ok=not preflight.blocking(checks)
        else:
            result=recovery_check.check(args.arquivo);ok=result['foreign_key_violations']==0
        print(json.dumps({'ok':ok,**result},ensure_ascii=False,indent=2))
        return 0 if ok else 1
    except (OSError,ValueError,RuntimeError,sqlite3.DatabaseError) as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False));return 1

if __name__=='__main__':raise SystemExit(main())
