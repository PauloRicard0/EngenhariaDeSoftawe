"""Compressão gzip das respostas JSON da API. Não guarda nada: cada resposta é comprimida na hora.

O estado completo (`/api/state`) passa de 2 MB em uma oficina grande e comprime para cerca de 3% disso, em poucos milissegundos.
Só comprime respostas sem cookie (as de entrada e saída de sessão): um segredo no corpo junto de texto escolhido por terceiros é o
cenário do ataque BREACH, e essas respostas são pequenas.
"""
import gzip

MIN_SIZE = 1024  # abaixo disso o ganho não paga o cabeçalho nem o processamento
LEVEL = 6        # 2,4 MB de estado em cerca de 8 ms, 72 KiB


def accepts_gzip(accept):
    """O cabeçalho Accept-Encoding aceita gzip? Vale a qualidade (`q=0` recusa) e o curinga `*`."""
    options = {}
    for token in (accept or '').split(','):
        name, *params = [part.strip() for part in token.split(';')]
        quality = 1.0
        for param in params:
            if param.lower().startswith('q='):
                try:
                    quality = float(param[2:])
                except ValueError:
                    quality = 0.0
        options[name.lower()] = quality
    return options.get('gzip', options.get('*', 0)) > 0


def compressible(body, cookie=None):
    """A resposta pode ser comprimida (ainda depende de o cliente aceitar)? Defina `Vary: Accept-Encoding` quando sim."""
    return len(body) >= MIN_SIZE and not cookie


def compress(body):
    return gzip.compress(body, compresslevel=LEVEL, mtime=0)
