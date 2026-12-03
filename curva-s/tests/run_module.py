"""Roda um módulo de teste, sozinho e com a mesma saída em qualquer sistema.

Usado por tests/run_all.py. Também serve para rodar só um módulo:

    python tests/run_module.py test_curva
    python tests/run_module.py test_curva --at "2027-03-06 03:00"

Com --at o relógio do Python corre normalmente a partir desse instante, como se o teste rodasse naquele dia e hora. Serve para
conferir que nenhum teste depende do dia em que é executado (os módulos que simulam um instante fixo o fazem por conta própria).
Só o relógio do próprio Python é simulado: o SQLite, o OpenSSL e os processos filhos continuam com a hora real. Por isso os
testes marcados com @real_clock_only (TLS, supervisor em outro processo) são pulados quando se usa --at.
"""
import os
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent


def main(argv):
    at = None
    if '--at' in argv:
        position = argv.index('--at')
        if position + 1 >= len(argv):
            sys.exit('Use --at "AAAA-MM-DD HH:MM[:SS]" (horário UTC).')
        at = argv[position + 1]
        del argv[position:position + 2]
    if len(argv) != 1:
        sys.exit(__doc__)
    sys.path[:0] = [str(ROOT), str(TESTS)]
    if at:
        from support import start_clock  # sai com a mensagem de instalação se faltar o freezegun
        os.environ['PCM_TEST_AT'] = at  # herdado pelos processos filhos; ver support.real_clock_only
        start_clock(at, tick=True)
    name = argv[0].removesuffix('.py')
    suite = unittest.defaultTestLoader.discover(str(TESTS), pattern=name + '.py', top_level_dir=str(TESTS))
    if not suite.countTestCases():
        sys.exit(f'Nenhum teste encontrado em tests/{name}.py')
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
