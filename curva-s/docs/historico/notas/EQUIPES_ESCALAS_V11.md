# PCM V11.1.0 RC1 — Equipes, escalas e manutenção integrada

Pré-homologação. Não instalar em produção sem validar uma cópia real atualizada. O esquema 14 e o motor da reforma são preservados.

## Cadastro e alterações

A disponibilidade combina calendário geral (dias, feriados e turnos), escala individual (ciclo em dias corridos a partir da referência), ausências, equipe, especialidades, classe e capacidade. Uma escala individual não amplia os dias de funcionamento do calendário geral. O diagnóstico compara as reservas futuras da reforma ainda não concluídas com o cadastro atual, por atividade; não é um novo cálculo de capacidade global ou de caminho crítico. A capacidade nominal da semana é uma estimativa de HH, não disponibilidade garantida de vagas. O cadastro atual é usado para rotina; vigências e empréstimos complexos não são integralmente modelados neste módulo.

1. Em Cadastros, altere a equipe, escala, capacidade ou ausência.
2. Se a alteração gerar incompatibilidades em ordens abertas, o salvamento normal solicitará confirmação. Confirme somente se for uma mudança real.
3. Abra Cronograma e programação e consulte Revisão de recursos. As ordens incompatíveis ficam sinalizadas; novas entradas incompatíveis são bloqueadas. Reprograme as etapas futuras ou escolha outro técnico. Etapas concluídas e apontamentos permanecem.
4. Utilize Buscar horários e equipe para obter até cinco alternativas de uma etapa, em horizonte de 14 dias corridos, com busca limitada. O número de coincidências com o plano é diagnóstico de sobreposição, não uma projeção de dias de atraso. Salvar valida a ordem inteira. A prioridade urgente não desloca automaticamente a reforma.
5. Se necessário, simule e aprove separadamente um novo plano da reforma. O sistema continua verificando reservas da rotina. A baseline original não é alterada por mudanças no cadastro.

Importações de cadastros não passam necessariamente pela confirmação do formulário normal; consulte o diagnóstico depois de importar. A verificação de entrada e a validação de reservas continuam obrigatórias. Não há histórico de escalas efetivas por dia para reconstruir toda a disponibilidade passada.

## Operação

Em Cronograma e programação, alterne dias e executantes/equipes. Arrastar uma etapa programada de rotina para outro dia abre uma proposta de alteração das etapas ainda programadas da ordem; revise e salve. Etapas de reforma não são deslocadas por este controle. Reutilizar como modelo cria rascunho de uma preventiva existente, com nova O.S.; revise a frota, os horários e os técnicos. Não é um catálogo independente de modelos.

Custos previstos e realizados de mão de obra, materiais e serviços são lançados manualmente por ordem, na área de programação, com permissão financeira de administrador. Não entram nos custos da reforma e não substituem o módulo de custos oficial. A interface mostra totais das ordens acessíveis. Histórico de impedimentos registra mudanças de motivo a partir desta versão, com duração útil calculada pelo calendário da abertura. Não soma causalmente atrasos nem reconstrói motivos antigos ausentes.

A Oficina Digital incorpora a posição confirmada das ordens em andamento, e os cartões e placas identificam a modalidade. Os cartões da TV semanal incluem reforma e rotina com os executantes. A Curva S permanece exclusiva da reforma.

## Limites

Sem reprogramação automática integrada que desloque a reforma, projeção causal de atraso, paralelismo avançado das etapas de rotina, catálogo independente de modelos, integração plena do módulo oficial de custos ou de todas as camadas 3D. A TV semanal ainda não agrupa por executante. Revisão de reforma verifica incompatibilidades por atividade, não toda a carga simultânea agregada. Homologar Windows, TV física, WebGL e operação concorrente na rede real. Consulte resultados da versão.
