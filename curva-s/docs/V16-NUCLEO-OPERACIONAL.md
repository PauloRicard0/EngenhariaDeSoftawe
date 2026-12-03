# V16.0.0 — Núcleo operacional (candidata incremental)

Base: V15.3.1. SQLite esquema 16, versão comercial 0.7.0. Não é release oficial assinada nem homologada em produção.

## Alterações verificáveis

- `operational_execution.resource_snapshot` e `require_resources`: ocupação efetiva, reservas temporárias válidas, exclusividade individual e capacidade simultânea em uma consulta compartilhada. Reforma, rotina e centro de custo utilizam o gate de recursos. A retirada de impedimento de rotina em execução também usa o gate. `operational_policy.available_people` compartilha o filtro de jornada e ausência na admissão. `physical_occupancy` compartilha a projeção de presença física, sem substituir o modelo de armazenamento.
- Reabertura de baixa de rotina: mantém pausa e histórico de reabertura sem criar impedimento técnico fictício. Impedimentos verdadeiros continuam a exigir resolução antes de retorno. Registros antigos de impedimento não são apagados automaticamente.
- Primeira entrada mantém a política da V15.3.0. A interface apresenta o motivo de admissão e destaca Entrar e iniciar quando a operação combinada está habilitada. A seleção e substituição continuam sujeitas aos validadores existentes.
- A hierarquia da V15.3.1 permanece: emergência, continuidade, grupo, compromisso semanal, grupo principal, espera, apoio. O lote futuro de reformas aplica o prefixo compatível (continuidade, grupo, compromisso); critérios de equipe/espera não foram universalizados no motor futuro. Não desloca automaticamente reservas válidas.
- Programação: comparação de alternativas com diferença de término em relação à reserva anterior ou baseline quando disponível. Estimativa de impacto na própria atividade, não simulação de todas as entregas. A prévia não grava a baseline. O usuário continua a confirmar a operação.
- Navegação: Visão geral, Operação, Programação, Planejamento, Indicadores e Administração. Mantém rotas, perfis, módulos e navegação responsiva existentes. Ações de programação mais visíveis, estilos compartilhados e central de exceções na visão executiva. Exceções usam o recorte autorizado do estado recebido; não constituem auditoria global para um perfil restrito.
- Oficina: projeção compartilhada da ocupação. Gêmeo digital e passaporte existentes preservados. Indicadores existentes de Curva S, aderência, confiabilidade e custos preservados; nova lista de exceções, sem recalcular as fórmulas existentes.
- Atualização: validação de recuperabilidade do backup antes da ativação, com registro no journal. Assinatura oficial e controles anteriores permanecem. Diagnóstico local via `python diagnostico_v16.py instalacao CAMINHO_CONFIG [--online]` e ensaio de backup via `python diagnostico_v16.py backup CAMINHO_ARQUIVO`. Não substitui o launcher Windows e não modifica o backup selecionado.

## Limites e próximos passos

A centralização ainda não abrange todas as precedências, transições de estado, reservas futuras, escalas e movimentações gravadas. Permanecem validadores específicos por modalidade. O novo agrupamento não é um redesenho completo de todas as telas. Não houve novo renderizador 3D, alteração geral de fórmulas dos indicadores, decomposição completa de app.js, benchmark de desempenho, revisão exaustiva de segurança ou recompilação dos executáveis Windows. O código de diagnóstico é CLI Python, não novo botão no executável. A suíte completa e homologação com base real, Windows/IIS, Android e carga HTTP concorrente não foram concluídas. Consulte o relatório de testes desta versão.

## Homologação recomendada

1. Sincronizar envios pendentes, arquivar o pacote da versão ativa e fazer backup. Ensaiar recuperação com o comando de diagnóstico. Trabalhar em cópia separada; não iniciar duas versões sobre o mesmo banco.
2. Conferir identidade, esquema, quantidades e dados da baseline, histórico e permissões. Validar com usuário limitado a grupos e com administrador.
3. Testar primeira entrada sem reserva semanal, dupla mínima, reserva vencida, conflito entre modalidades, bloqueio real de peça, retomada após liberação, correção de baixa e saída física.
4. Conferir agenda/alternativas, prioridade, fila, oficina, passaporte, TV, Curva S, indicadores e exportações. Testar desktop e celular, folgas, jornada individual e data de corte.
5. Executar suíte completa com dependências de desenvolvimento; testar concorrência HTTP, atualização, falha na recuperação e rollback em instalação isolada. Só publicar após homologação e assinatura oficial. SHA-256 confirma integridade de transporte, não identidade do emissor.
