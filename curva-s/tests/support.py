"""Apoio comum dos testes: relógio fixo e dados exigidos pelas regras operacionais.

Por que fixar o relógio
-----------------------
O servidor decide muita coisa pela hora "agora": o expediente da oficina (segunda a sexta, 07:30–11:30 e 12:30–16:30),
quem está disponível, quais entradas de box estão liberadas e quanto da Curva S já passou. Vários testes também trazem
datas escritas no código (18/11/2026). Sem relógio fixo, o mesmo teste passa ou falha conforme o dia e a hora em que a
suíte roda (à noite, no fim de semana ou semanas depois).

O instante abaixo é uma quinta-feira, 14:00 em São Paulo: dentro do turno da tarde e depois de todas as datas fixas
usadas pelos testes (a quarta-feira 18/11/2026 até as 22:10 e o sábado 21/11/2026). O relógio fica parado durante o módulo; só `time.monotonic()` e `time.perf_counter()` continuam
reais, para que esperas com limite de tempo (testes que aguardam uma simulação, por exemplo) não travem.

Uso, no começo de um módulo de teste:

    from support import freeze_module
    setUpModule, tearDownModule = freeze_module()

Requer `freezegun` (veja requirements-dev.txt).
"""
import os
import sys
import time
import unittest

try:
    import freezegun.api as _freezegun
    from freezegun import freeze_time
except ImportError as error:  # pragma: no cover - mensagem útil em vez de um erro críptico
    raise ImportError('Os testes precisam do pacote "freezegun". Instale com: '
                      'python -m pip install -r requirements-dev.txt') from error

# Quinta-feira, 26/11/2026, 14:00 em São Paulo (UTC-03). Sem `tz_offset`: o freezegun o soma também às chamadas com fuso
# (`datetime.now(tz)`), o que deslocaria o horário da oficina. O código do PCM sempre pede a hora com fuso.
FROZEN_UTC = '2026-11-26 17:00:00'


def _restore_real_timers():
    """Devolve o `monotonic` e o `perf_counter` reais, inclusive nos módulos que os importaram por nome."""
    swaps = {id(_freezegun.fake_monotonic): _freezegun.real_monotonic,
             id(_freezegun.fake_perf_counter): _freezegun.real_perf_counter}
    time.monotonic, time.perf_counter = _freezegun.real_monotonic, _freezegun.real_perf_counter
    for module in list(sys.modules.values()):
        try:
            names = vars(module)
        except TypeError:
            continue
        for name, value in list(names.items()):
            real = swaps.get(id(value))
            if real is not None:
                try:
                    setattr(module, name, real)
                except (AttributeError, TypeError):
                    pass


def start_clock(when=FROZEN_UTC, tick=False):
    """Põe o relógio civil em `when` (UTC) e devolve o objeto que o desfaz (`.stop()`).

    Parado por padrão; com `tick=True` ele corre normalmente a partir desse instante. O `monotonic` e o `perf_counter`
    seguem reais nos dois casos.
    """
    freezer = freeze_time(when, tick=tick)
    freezer.start()
    _restore_real_timers()
    return freezer


def start_server_clock():
    """Relógio dos servidores de demonstração usados pelos testes em navegador (qa_*_server.py).

    O servidor parte do mesmo instante fixo (quinta-feira, 14:00 em São Paulo) e o relógio corre a partir dele; as páginas
    abertas pelos testes alinham o próprio relógio ao mesmo instante (tests/browser_clock.mjs). Assim "pode entrar agora",
    expediente e atrasos não dependem da hora em que a suíte roda. Com PCM_QA_REAL_CLOCK=1 o servidor usa a hora real
    (para ver a demonstração no horário de agora).
    """
    if os.environ.get('PCM_QA_REAL_CLOCK') == '1':
        return None
    return start_clock(FROZEN_UTC, tick=True)


def freeze_module(when=FROZEN_UTC):
    """Par `(setUpModule, tearDownModule)` que mantém o relógio parado durante todo o módulo."""
    held = []

    def set_up_module():
        held.append(start_clock(when))

    def tear_down_module():
        while held:
            held.pop().stop()

    return set_up_module, tear_down_module


def real_clock_only(reason='lê o relógio real (TLS ou processo filho)'):
    """Pula o teste quando `run_all.py --at` simula outro instante.

    O OpenSSL e os processos filhos (o supervisor, por exemplo) continuam com a hora real e não enxergam o relógio simulado.
    """
    return unittest.skipIf(bool(os.environ.get('PCM_TEST_AT')), reason)
