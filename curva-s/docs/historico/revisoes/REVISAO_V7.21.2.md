# V7.21.2 — Correção da evolução das entregas no Modo TV

## Causa técnica
O painel de entregas usava uma altura estimada para o SVG, independente das alturas reais do cabeçalho, indicadores e nota. Quando a altura excedia a do deck, o paginador gerava a continuação 2/2 contendo apenas o final do painel. Também foi identificado que a primeira medição de offsets após alterar a resolução podia refletir dimensões anteriores.

## Correções
- Slide exclusivo de uma página, com altura vinculada à área útil do deck e layout flex/grid dimensionado para os indicadores, gráfico e nota.
- Altura do desenho SVG ajustada ao espaço medido após a montagem, com recalculação quando a área muda; evita remontagem em dimensões idênticas.
- Paginador reinicializa a altura mínima das seções com a altura atual do deck e confirma a geometria em um segundo frame após redimensionamento. A paginação das demais seções continua dinâmica.
- Cálculos de entregas, tooltip por grupo, baseline e motor permanecem inalterados. Não há migração do banco.

## Validação
- check_delivery_tv_deck.py: deck real (CSS e funções de montagem/paginação), dados fictícios, 1366x631, 1366x768, 1024x600, 1920x1080 e 1280x720; retorno à resolução inicial. Uma página de entregas, gráfico e nota dentro da área útil, valores inteiros corretos, tooltip e navegação para seção seguinte.
- check_delivery_curve_browser.py: cinco cenários de gráfico, mouse/teclado, dados futuros, largura.
- check_delivery_curve.mjs: 12 verificações de cálculo.
- check_executive.mjs, check_executive_view.mjs, check_weekly_axis.mjs: aprovados.
- Sintaxe JS verificada.

Limite: testes de navegador com dados fictícios em cenário isolado, usando os componentes reais; não incluem autenticação, servidor operacional, rotação automática completa ou todos os painéis no ambiente do usuário. Sem alteração em backend ou dados.
