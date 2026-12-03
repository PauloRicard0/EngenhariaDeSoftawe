# V7.21.1 — Evolução acumulada das entregas

- Resumo Geral: substitui gráfico pequeno de entregas semanais pelo mesmo componente SVG da Curva S física, em unidades inteiras de frotas. Degraus representam entregas discretas; guias semanais, anos separados, linha de hoje, rótulos de valores e legenda azul/verde sem preenchimento.
- Uma entrega é uma frota com todas as etapas concluídas no corte válido. Prazo da frota é o maior término entre etapas, se todas pertencem ao plano aprovado e possuem término. O planejado considera o fim de cada data, inclusive hoje; o realizado usa apontamentos válidos até o corte atual. O cartão Entregas até hoje acompanha esta regra. O percentual físico continua independente.
- Mouse, toque e teclado: data, planejado, realizado e diferença líquida. O tooltip destaca até cinco grupos com pendências; o painel desktop mostra todos, mantendo a última data consultada. A lista diferencia déficit líquido e frotas previstas ainda não entregues, mesmo quando antecipações compensam a quantidade. Datas futuras não recebem realizado. Se a cobertura do plano é incompleta, o desvio global fica indisponível, e o previsto inclui somente frotas com prazo aprovado.
- Modo TV: gráfico em slide próprio; indicadores operacionais continuam na visão geral. Sem alteração do esquema SQLite, baseline ou motor de planejamento.

## Validação
- `node tests/check_delivery_curve.mjs`: 12 verificações aprovadas.
- `node tests/check_executive.mjs`, `node tests/check_executive_view.mjs`, `node tests/check_weekly_axis.mjs`, `node tests/check_costs_logic.mjs`: aprovados.
- `node --check static/app.js` e `node --check static/physical-chart.js`: aprovados.
- `python tests/check_delivery_curve_browser.py`: cenário isolado no Chromium (requer Playwright e Chromium em /usr/bin/chromium); 1920×1080, 1366×768, 1024×768, 390×844 e 1366×768 TV. Tooltip, teclado, futuro, valores, largura e hover verificados. Não equivale à homologação da aplicação inteira.
- `check_costs.mjs`: não executado por ausência de puppeteer-core. Regressão geral da aplicação e homologação com banco real não realizadas.
