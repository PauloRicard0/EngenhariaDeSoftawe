# Medição operacional — V16.3.4

**Data:** 2 de dezembro de 2026. **Natureza:** amostra sintética local, anterior à execução da suíte completa.

## Escopo e integridade

As duas versões foram executadas sequencialmente no mesmo ambiente Linux/Python 3.12.16, em HTTP loopback com gzip. Cada execução criou sua própria base descartável: **48 frotas, 6 etapas por frota (288 atividades), 4 clientes autenticados e 12 requisições por cliente por fase**. O conteúdo inicial é identificado pelo mesmo SHA-256; as credenciais de ensaio não integram o relatório.

Cada versão respondeu com HTTP 200 às **96 requisições medidas**: 48 leituras e 48 requisições de leitura/gravação. A fase mista contém 12 gravações distribuídas por quatro registros independentes. O ensaio verifica as versões persistidas e a igualdade integral da baseline aprovada antes/depois. A leitura inicial sem cache e a autenticação são apresentadas separadamente e não entram nas duas fases.

## Resultados observados

| Medida | V16.3.3 | V16.3.4 |
|---|---:|---:|
| Leitura — média | 61,31 ms | 61,40 ms |
| Leitura — p95 | 84,88 ms | 83,60 ms |
| Leitura — vazão da amostra | 62,73 req/s | 63,25 req/s |
| Leitura com gravações — média | 137,40 ms | 117,18 ms |
| Leitura com gravações — p95 | 225,30 ms | 194,99 ms |
| Leitura com gravações — vazão da amostra | 28,20 req/s | 31,92 req/s |
| Gravação `/api/actual` — p95 (12 pedidos) | 197,56 ms | 148,97 ms |
| Resposta inicial descompactada de `/api/state` | 376.985 bytes | 387.289 bytes |

O p95 da fase mista foi aproximadamente **13,5% menor nesta amostra**; a fase somente de leitura ficou próxima da anterior. A resposta de estado cresceu cerca de **2,7%** descompactada ao incorporar contexto operacional. Esses resultados descrevem as execuções feitas e não demonstram, isoladamente, ganho estável de produção. Login, cache, escalonamento de threads e condições momentâneas do host influenciam uma amostra curta. O relatório registra esses componentes para permitir repetição.

Não houve erro HTTP, conflito, banco ocupado ou erro interno registrado pelo monitor durante essas duas execuções. Isso não substitui testes de disputa intencional: concorrência, conflito de versões e rollback são cobertos separadamente pelos testes de integração do projeto.

## Reprodução

Na pasta `codigo`, execute:

```bash
python tools/medir_operacao.py --frotas 48 --etapas 6 --clientes 4 --pedidos 12 --referencia 2026-12-02 --saida medicao.json
```

Use `--projeto /caminho/da/outra/copia/codigo` para comparar outra versão com o mesmo gerador. O comando não aceita o caminho de uma base corporativa: cria e descarta sua própria base. O relatório informa a versão e a impressão digital do código efetivamente medido.

## Limites

- Uma única execução curta de cada versão, sem repetição estatística ou distribuição de cargas representativas.
- Quatro clientes simultâneos; não determina o número máximo de usuários suportados.
- Não mede a rede da oficina, Windows, navegador, renderização, experiência móvel, TV/3D ou execução prolongada.
- O ensaio grava notas em atividades independentes; a jornada física e o início/retorno são verificados nos testes HTTP operacionais.
- A telemetria da aba e o monitor por rota permitem completar a medição no ambiente real, com o volume e os dispositivos usados pela equipe.

Os dados completos, parâmetros, impressão digital, cache e métricas por rota estão em `MEDICAO_OPERACIONAL_V16.3.4.json`. O roteiro externo de aceite está em `ACEITE_OPERACIONAL_V16.3.4.md`.
