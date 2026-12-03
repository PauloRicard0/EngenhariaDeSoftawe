# V7.21.3 — Resumo Geral simplificado

- Retiradas as explicações permanentes de cobertura do planejamento, corte, peso físico e composição do percentual de prazo. O critério físico permanece no atributo title dos indicadores.
- Atividades encerradas: linha compacta com quantidade e percentual, preservando o indicador.
- Sem referência: legenda exibida apenas se houver entregas sem referência. Cobertura incompleta: aviso conciso e desvio indisponível, preservando as regras anteriores.
- Evolução das entregas: nota curta de interação no desktop; no Modo TV, sem rodapé redundante quando o plano é completo. Tooltip e detalhamento por grupo preservados.
- Não houve alteração de cálculos, motor, baseline, banco de dados ou permissões.

## Verificações
- `node --check static/app.js`: OK.
- `node tests/check_executive.mjs`: OK.
- `node tests/check_executive_view.mjs`: OK, incluindo estados completo/incompleto, ausência de base física e TV.
- `node tests/check_delivery_curve.mjs`: 12 verificações OK.
- `python tests/check_delivery_tv_deck.py`: componente isolado no Chromium, página única, navegação e tooltip em cinco resoluções distintas e retorno à inicial. Em 1366x631 o gráfico mediu 399 px (antes 373 px com nota).
- A aplicação completa e o banco operacional não foram homologados nesta revisão. Os testes visuais utilizaram dados de demonstração.
