# V7.18.4 — Onde está o atraso por equipe

- Curva S: a aba antiga Setor passa a Equipe, consultando `teams` do endpoint físico, exatamente como o pódio por equipe.
- Identificação pelo ID de equipe do plano aprovado; apresentação pelo `display_name` em `team_owners`, com nome padrão como fallback. Responsável exibido quando cadastrado.
- Frotas: destaque da equipe com mais horas vencidas e filtro por equipe programada; o cartão apresenta a etapa vencida da equipe selecionada. O detalhe da frota continua completo.
- Modo TV: título Atrasos por equipe; mantido o identificador `sectors` da tela para preservar programações salvas.
- O setor de origem continua nos cadastros, filtros gerais e outras rotinas. Não houve alteração de baseline, cálculo físico, SQLite ou alocação de executantes. Atribuição é à equipe programada, não ao técnico real substituto.
- Atividades fora do plano sem equipe aprovada não entram no recorte por equipe. Nenhum nome de equipe é inferido pelo setor.

Validação: `node tests/check_team_delays.mjs` aprovado; teste HTTP Python `test_scope.FleetScope.test_team_podium_splits_the_same_sector_and_preserves_custom_names` aprovado; sintaxe de app.js e tv-layout.js verificada. Testes antigos de navegador que esperavam a aba e os agrupamentos por setor precisam de atualização; navegador completo e regressão geral não executados nesta revisão.
