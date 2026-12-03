# Guia de testes

Um comando roda tudo o que pode rodar na sua máquina e diz com clareza o que não rodou:

```
python -m pip install -r requirements-dev.txt     # uma vez: freezegun e ruff, nas versões fixadas
python tests/run_all.py                           # análise estática + testes Python + verificações Node
```

No Windows, `Rodar_Testes.cmd` faz as duas coisas. O código de saída é 0 só se nenhuma verificação falhar; o que não puder rodar
(Node, Go, ruff, Chrome ausentes) aparece como **PULADO**, com o motivo, e vai para o relatório. Nada é aprovado em silêncio.

## O que cada etapa faz

| Etapa | O que roda | Precisa de |
|---|---|---|
| `static` | compila todos os `.py`; `ruff` (importações e variáveis sem uso, nomes indefinidos); `node --check` em cada `static/*.js` como módulo; `go vet` e `go test` dos iniciadores (`corporate_source/`) | ruff, Node, Go (cada um é pulado se faltar) |
| `python` | cada `tests/test_*.py`, em um processo próprio (`tests/run_module.py`) | `freezegun` |
| `node` | os `tests/check_*.mjs` que não abrem navegador (regras de tela escritas em JavaScript puro) | Node 22 |
| `browser` | os `tests/check_*.mjs` que usam puppeteer e quatro verificações em Python com Playwright | Chrome ou Chromium, `npm install`, `pip install playwright==1.63.0` |

A etapa `browser` só roda com `--browser` (ou `--only browser`). Defina `CHROME_PATH` se o Chrome não estiver no caminho padrão.

Opções úteis:

```
python tests/run_all.py --jobs 2                   # dois módulos Python ao mesmo tempo
python tests/run_all.py --only python -k planning  # só os arquivos de teste com "planning" no nome
python tests/run_all.py --browser                  # inclui o navegador
python tests/run_all.py --report resultados.txt    # grava o resumo (é a base do arquivo de resultados da release)
python tests/run_module.py test_curva              # um módulo, direto
```

## O relógio dos testes

O servidor decide muita coisa pela hora de agora: expediente da oficina, quem está disponível, quais entradas de box estão
liberadas, quanto da Curva S já passou. Por isso os módulos de teste que dependem da hora rodam com o relógio parado em **quinta-feira,
26/11/2026, 14:00 em São Paulo** (17:00 UTC); os que simulam um instante próprio fazem isso por conta própria. Quem escreve um teste novo
faz:

```python
from support import freeze_module
setUpModule, tearDownModule = freeze_module()
```

Regras para os testes: não ler a data de hoje por fora do relógio fixo; não usar `tz_offset` (o freezegun o soma também às chamadas
com fuso e desloca o horário da oficina); `time.monotonic()` e `time.perf_counter()` continuam reais, para que esperas com limite de
tempo não travem.

### Simular outro dia e hora

```
python tests/run_all.py --only python --at "2027-03-06 03:00"    # sábado de madrugada, UTC
python tests/run_all.py --only python --at "2026-12-02 22:30"    # quarta-feira à noite
```

Serve para provar que nenhum teste depende de "hoje". O relógio corre normalmente a partir do instante escolhido. **Só o relógio do
Python é simulado**: o SQLite, o OpenSSL e os processos filhos continuam com a hora real. Os testes que dependem disso (TLS e o
supervisor em outro processo) levam `@real_clock_only()` e aparecem como pulados quando `--at` é usado; rode também sem `--at`.

## Testes pulados

O resumo e o relatório dizem quantos testes o próprio teste pulou; eles estão na contagem de testes, mas não rodaram. Em uma rodada
normal neste ambiente de desenvolvimento é **1**: `test_daily_renewal_actual_https_and_stop`, que precisa de uma interface de rede privada
e é pulado ("No private interface") onde ela não existe. Com `--at`, entram mais 7 (os `@real_clock_only`). Rode a bateria também em uma
máquina com rede privada (não precisa ser o servidor de produção) para que o primeiro rode de verdade.

## Verificações de navegador: estado na 12.1.1

**35 de 35 aprovadas** (22 em Node com puppeteer, 13 em Python com Playwright), rodadas com:

```
npm install
pip install playwright        # só o pacote, na mesma versão do Playwright do npm; não baixe navegador
CHROME_PATH=/caminho/do/chromium python tests/run_all.py --only browser
```

Todas usam o relógio fixo (seção "O relógio dos testes"): o resultado não depende da hora em que a bateria roda.
As verificações em Python aceitam `CHROME_PATH` (padrão `/usr/bin/chromium`). As da Oficina 3D abrem a cena com WebGL 2 mesmo sem
GPU (SwiftShader do Chrome); `check_office.mjs` exige menos de 320 chamadas de desenho (a cena faz 255; o limite antigo era 500).

`check_tv_preferences_browser.py` (e `check_tv_admin_http_browser.py`) homologam o acesso HTTP pela rede local e exigem um IPv4
privado na máquina. Onde não houver (contêineres, CI), `PCM_BROWSER_LOCAL_ONLY=1` roda o mesmo roteiro em 127.0.0.1, sem a parte
`--lan-http`; na homologação da oficina, rode sem essa variável.

O executor grava a saída de cada verificação em arquivo e encerra o grupo de processos ao final: um servidor de teste que sobrar
não trava mais a bateria.

Quando uma falhar: rode-a sozinha (`node tests/check_nav.mjs`), abra a tela correspondente e decida se a interface mudou de
propósito (atualize o seletor ou o texto, mantendo o comportamento que a verificação protege) ou se é defeito (corrija o produto).
Se a funcionalidade foi retirada, retire o passo. O histórico da reparação está em `docs/historico/notas/REVISAO_V12.1.1.md`, seção 6.

Os arquivos `tests/qa_*.py` e `tests/qa_demo_server.py` são ferramentas de conferência manual e de apoio (servidor de demonstração com
dados de exemplo); não fazem parte da bateria.

## Integração contínua

`.github/workflows/tests.yml` roda, no GitHub: análise estática, Python e Node em Linux com Python 3.11 e 3.13; uma segunda rodada
com o relógio em um sábado de madrugada; uma rodada em Windows e outra de navegador, ambas **informativas** (não reprovam o
conjunto); e a repetição semanal. **Ainda não foi executado**: foi escrito a partir dos comandos que rodaram em Linux com Python
3.13 e deve ser ajustado na primeira execução real.

## O que a bateria não cobre

- Windows, IIS e Android reais: os testes rodaram em Linux. O manual e o `iis/GUIA_IIS.md` dizem o que a TI deve conferir.
- Os executáveis (`PCM_Server.exe` e outros): os testes Go cobrem o código-fonte; não há teste do `.exe` em Windows. Veja
  `docs/RELEASE.md` sobre compilação.
- Carga com usuários reais e a base de dados de produção.
- Medidas de desempenho (compressão, cálculo em processo separado) foram feitas à parte, em Linux; estão registradas no arquivo de
  resultados da versão (`docs/resultados/`).
