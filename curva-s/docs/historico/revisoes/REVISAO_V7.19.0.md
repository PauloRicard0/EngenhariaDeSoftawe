# V7.19.0 — Central de movimentações

Base: V7.18.5. Não altera o motor, a baseline, a fórmula do avanço físico nem a versão do esquema SQLite.

## Entregas
- Oficina 3D > Fluxo e movimentações > Central de movimentações: entradas elegíveis, revisão de saídas e transferências, acesso à auditoria. Os comandos usam os endpoints existentes e suas permissões.
- Mapa de capacidade: ocupação física confirmada, posições sugeridas e vagas disponíveis. Posições sugeridas continuam reservando capacidade por segurança. Em perfis com escopo restrito, as identidades e contagens visíveis podem ser parciais.
- Ordem FIFO calculada no servidor para a lista operacional, mesclando entradas de transição com a fila liberada do plano; as classes incompatíveis não recebem vaga. A ordem é uma recomendação, não uma proibição de movimentação manual fora dela.
- Fluxo detalhado: deixa de repetir o motivo da espera em cada item; o ocupante e a etapa de liberação permanecem na seção de saída. As atividades bloqueadas continuam separadas da fila real.
- Alertas: box com vaga e fila apta, entrada a confirmar e permanência excedida.
- Demanda futura: próximas etapas por frota, em sete dias corridos, fora da fila real. Não é simulação de capacidade diária nem projeção confiável de saída. O horizonte não inclui todas as visitas futuras de uma mesma frota.
- Trajetória física na ficha da frota, em Tempo nos boxes: visitas válidas ordenadas por entrada e intervalos corridos entre visitas (não equivalem a tempo comprovado em fila).
- Auditoria: pesquisa dos atalhos por frota, sem limite de 100, com rolagem; restauração de visita invalidada, com justificativa e proteção do histórico. A restauração de saída exclusiva somente ocorre quando sua vinculação à invalidação é identificável; caso ambíguo é rejeitado. Mantém as verificações de ordem cronológica e de capacidade atual da API. Não valida a capacidade histórica completa.
- Modo TV: fluxo dividido em blocos de quatro ou seis registros, conforme altura, com todos os ocupantes, filas e bloqueados da visão; sem controles de edição. A paginação existente distribui os blocos.

## Limitações
A saída automática ao concluir uma visita foi preservada, e a entrada continua manual. Não foi criado um estado novo de 'pronta para sair' com saída manual obrigatória. Não foi criada uma previsão de capacidade com simulação de executantes, nem paginação da pesquisa de auditoria além da rolagem/seleção. Não há validação visual ponta a ponta nesta revisão. Não foi usado o banco de produção. Testes direcionados não equivalem a homologação completa.

Antes de instalar, faça backup do SQLite e teste com cópia da base operacional.
