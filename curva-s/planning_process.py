"""Cálculo do planejamento em um processo separado.

O motor (`motor.schedule`, `planning.replan_sequence`) é Python puro: ocupa um núcleo por segundos ou minutos e segura o GIL do
servidor, e enquanto ele roda as telas e os apontamentos ficam mais lentos. Aqui o cálculo roda em outro processo, com prioridade
mais baixa, e o servidor só recebe o progresso e o resultado. Cancelar é encerrar o processo.

Protocolo: o servidor inicia `python planning_process.py` e escreve a tarefa `(tipo, argumentos, parâmetros)` na entrada padrão,
que continua aberta (se o servidor morrer, a entrada fecha e o processo encerra sozinho). Cada mensagem é um pickle precedido de
8 bytes com o tamanho. O processo responde na saída padrão com ('ready',), vários ('progress', valor) e, por fim,
('result', plano) ou ('error', classe, texto, traceback). Os dois lados são o mesmo código do mesmo pacote.

Variável de ambiente `PCM_PLANNING_PROCESS=0` volta ao cálculo dentro do servidor (uma thread), como antes.
"""
import collections
import os
import pickle
import queue
import struct
import subprocess
import sys
import threading
import traceback
from pathlib import Path

HEADER = struct.Struct('>Q')
SCRIPT = Path(__file__).resolve()
PROGRESS_STEP = 0.002  # no máximo cerca de 500 mensagens de progresso por cálculo
STOP_WAIT = 3          # segundos para o processo sair antes de ser encerrado à força
DISABLED = ('0', 'off', 'false', 'no', 'nao', 'não')


class Unavailable(RuntimeError):
    """O processo não chegou a começar o cálculo: quem chamou pode calcular na própria thread."""


class Failed(RuntimeError):
    """O processo começou o cálculo e falhou ou morreu no meio."""


def enabled(environ=None):
    """O servidor usa o processo, salvo `PCM_PLANNING_PROCESS=0` (ou off, false, não) no ambiente."""
    value = (os.environ if environ is None else environ).get('PCM_PLANNING_PROCESS', '1')
    return str(value).strip().lower() not in DISABLED


def calculation(kind):
    """Função `(args, kwargs, cancelled, progress) -> plano` do motor para este tipo de tarefa.

    As chamadas são as de sempre: `schedule` recebe `cancelled` e `progress` por posição e `replan_sequence` por nome. A busca é
    em `planning` (importação tardia, porque `planning` importa este módulo) para que os testes continuem podendo trocar
    `planning.schedule`.
    """
    import planning
    if kind == 'schedule':
        return lambda args, kwargs, cancelled, progress: planning.schedule(*args, cancelled, progress, **kwargs)
    if kind == 'replan':
        return lambda args, kwargs, cancelled, progress: planning.replan_sequence(
            *args, cancelled=cancelled, progress=progress, **kwargs)
    raise ValueError(f'Tipo de cálculo desconhecido: {kind}')


def local(kind, args, kwargs, cancelled, progress):
    """O mesmo cálculo, dentro deste processo (a thread do servidor)."""
    return calculation(kind)(args, kwargs, cancelled, progress)


# ---------------------------------------------------------------- mensagens
def write_message(stream, message):
    data = pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL)
    stream.write(HEADER.pack(len(data)) + data)
    stream.flush()


def read_message(stream):
    """Próxima mensagem, ou None quando o outro lado fechou o canal."""
    header = read_exactly(stream, HEADER.size)
    if header is None:
        return None
    data = read_exactly(stream, HEADER.unpack(header)[0])
    return None if data is None else pickle.loads(data)


def read_exactly(stream, size):
    chunks = []
    while size:
        chunk = stream.read(size)
        if not chunk:
            return None
        chunks.append(chunk)
        size -= len(chunk)
    return b''.join(chunks)


# ---------------------------------------------------------------- lado do servidor
def run(kind, args, kwargs, cancelled, progress, *, poll=0.1, started=None):
    """Calcula em um processo filho e devolve o resultado do motor.

    Levanta o que o motor levantaria (InterruptedError ao cancelar, ValueError, RecursionError), `Unavailable` se o processo nem
    chegou a começar e `Failed` se morreu depois. `started`, se informado, recebe o `Popen` (diagnóstico e testes).
    """
    flags = 0
    if os.name == 'nt':
        flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
    try:
        child = subprocess.Popen([sys.executable, str(SCRIPT)], cwd=str(SCRIPT.parent), stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
    except OSError as error:
        raise Unavailable(f'não foi possível iniciar o processo de cálculo: {error}') from error
    if started:
        started(child)
    messages, tail = queue.Queue(), collections.deque(maxlen=30)
    threading.Thread(target=receive, args=(child.stdout, messages), daemon=True).start()
    diagnostics = threading.Thread(target=drain, args=(child.stderr, tail), daemon=True)
    diagnostics.start()
    ready, finished = False, False
    try:
        try:
            write_message(child.stdin, (kind, args, kwargs))
        except OSError as error:
            raise Unavailable(f'o processo de cálculo não aceitou a tarefa: {error}') from error
        while True:
            if cancelled():
                raise InterruptedError()
            try:
                message = messages.get(timeout=poll)
            except queue.Empty:
                continue
            tag = message[0]
            if tag == 'ready':
                ready = True
            elif tag == 'progress':
                progress(message[1])
            elif tag == 'result':
                finished = True
                return message[1]
            elif tag == 'error':
                raise rebuild(message)
            else:  # 'closed': o canal fechou sem resultado
                code = wait_code(child)
                diagnostics.join(timeout=STOP_WAIT)
                detail = f'saiu com código {code}: ' + ' | '.join(tail)
                if ready:
                    raise Failed('O processo de cálculo morreu durante o cálculo, ' + detail)
                raise Unavailable('O processo de cálculo não chegou a começar, ' + detail)
    finally:
        stop(child, graceful=finished)


def rebuild(message):
    _, name, text, trace = message
    if name == 'InterruptedError':
        return InterruptedError()
    if name == 'RecursionError':
        return RecursionError(text)
    if name in ('ValueError', 'KeyError'):
        return ValueError(text)  # o servidor só mostra o texto; str(KeyError) já vem entre aspas
    return Failed(f'{name}: {text}\n{trace}'.rstrip())


def receive(stream, messages):
    try:
        while (message := read_message(stream)) is not None:
            messages.put(message)
    except Exception:  # canal corrompido: tratado como processo morto
        pass
    messages.put(('closed',))


def drain(stream, tail):
    try:
        for line in iter(stream.readline, b''):
            tail.append(line.decode('utf-8', 'replace').rstrip())
    except (OSError, ValueError):
        pass


def wait_code(child):
    try:
        return child.wait(timeout=STOP_WAIT)
    except subprocess.TimeoutExpired:
        return child.poll()


def stop(child, graceful):
    """Sem pressa quando o processo já entregou o resultado; na hora quando é cancelamento ou erro."""
    try:
        if not graceful and child.poll() is None:
            child.terminate()
        try:
            child.stdin.close()
        except OSError:
            pass
        try:
            child.wait(timeout=STOP_WAIT)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    finally:
        for stream in (child.stdin, child.stdout, child.stderr):
            try:
                stream.close()
            except (OSError, ValueError):
                pass


# ---------------------------------------------------------------- lado do processo filho
def exit_with_parent(stream):
    """A entrada só fecha quando o servidor encerra ou desiste do cálculo."""
    try:
        stream.read()
    finally:
        os._exit(3)


def main():
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    sys.stdout = sys.stderr  # um print perdido não pode corromper o canal de mensagens
    if hasattr(os, 'nice'):
        try:
            os.nice(10)  # o servidor e as telas têm prioridade sobre o cálculo
        except OSError:
            pass
    request = read_message(stdin)
    if request is None:
        return 2
    kind, args, kwargs = request
    threading.Thread(target=exit_with_parent, args=(stdin,), daemon=True).start()
    try:
        function = calculation(kind)  # importa o motor antes do 'ready': falha aqui é do ambiente, e o servidor calcula sozinho
    except BaseException:
        traceback.print_exc()
        return 4
    write_message(stdout, ('ready',))
    last = [-1.0]

    def progress(value):
        if value >= 1 or value - last[0] >= PROGRESS_STEP:
            last[0] = value
            write_message(stdout, ('progress', float(value)))

    try:
        result = function(args, kwargs, lambda: False, progress)
    except (InterruptedError, ValueError, KeyError, RecursionError) as error:
        write_message(stdout, ('error', type(error).__name__, str(error), ''))
        return 0
    except BaseException as error:
        write_message(stdout, ('error', type(error).__name__, 'Falha interna', traceback.format_exc()))
        return 1
    write_message(stdout, ('result', result))
    return 0


if __name__ == '__main__':
    code = main()
    sys.stderr.flush()
    os._exit(code)  # sem encerramento normal: a thread que vigia a entrada continua bloqueada na leitura
