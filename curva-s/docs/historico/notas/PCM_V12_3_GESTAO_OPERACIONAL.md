# Gestão operacional e aderência — V12.3.0 (pré-homologação)

## Instalação e proteção

Faça uma cópia do diretório e do banco SQLite. Teste em homologação, não substitua a instalação operacional sem validar com dados reais. O esquema continua 15. Não há migração destrutiva: prioridades e retiradas usam os metadados da agenda existentes. A baseline e os registros de avanço originais não são recalculados por estas operações. Os executáveis Windows são os mesmos da V12.2.0, não recompilados nem testados neste ambiente. Use a inicialização Python/servidor da instalação em homologação.

## Fluxo

- Abra **Agenda operacional** (aba de Cronograma). A grade semanal usa o componente comum do cronograma aprovado. As células livres mostram apenas `+`. Clique em uma reserva ou no botão Gerenciar dos equipamentos em manutenção.
- **Suspender / liberar recursos**: informe o motivo e confirme se a saída física ocorreu. Se ficar no box, a vaga continua indisponível sem previsão inventada de liberação; se sair, a posição vazia é registrada. Os executantes são liberados, as sessões de trabalho encerradas e o avanço anterior permanece. Exige as permissões de planejar e apontar.
- **Retirar etapa e dependentes**: cancela a reserva operacional da etapa ainda não iniciada e suas dependentes. Nunca apaga a atividade da reforma. Uma permanência que ainda suporta outras etapas do mesmo box é conservada por segurança.
- **Reprogramar / retirar**: busca recursos para a frota ou saldo, em vez de mudar o planejamento. O retorno reinclui todas as etapas restantes. Ao retirar a frota, registre o motivo. A lista Suspensos / retirados preserva o acesso.
- **Prioridade**: número de 0 a 100, maior primeiro nas filas aptas; não interrompe execução, não força precedência e não confirma entrada. O motor considera a prioridade entre reservas deslocáveis da mesma data. Datas comprometidas e recursos continuam sendo validados.
- Para retomar atividade suspensa: regularize o impedimento cadastrado, se existir; busque a melhor janela do saldo e confirme. O apontamento fica pausado até a confirmação explícita de presença e retomada dentro da janela. O servidor verifica box, equipe, reservas e exclusividade de executantes. Retomada simultânea de várias etapas ativas exige revisão individual. A janela de busca continua limitada a 30 dias.
- **Acompanhamento**: acessível por botão separado no topo da agenda. Navegue pelas semanas; filtre por modalidade e agrupe por setor, equipe ou grupo de frota. Clique no grupo para conferir os compromissos. O Modo TV pode incluir a seção opcional Aderência à programação.

## Indicador

Coorte: atividades cujo primeiro prazo operacional auditado vence na semana. Aderência = concluídas até o primeiro prazo / compromissos já devidos até a hora da consulta. Atividades ainda não devidas não entram no denominador. Cancelamentos permanecem no histórico. Inclusões na própria semana são identificadas como extras, ainda incluídas no indicador. Uma atividade pode aparecer em mais de uma equipe; o total global não duplica. A classificação e os responsáveis são recuperados dos cadastros disponíveis, não uma fotografia histórica dos responsáveis. Em ordens de rotina, a identidade de etapas antigas é ordinal: alterações que reorganizam etapas devem ser revistas ao interpretar o indicador. Registros importados sem trilha de auditoria não são inventados. Reprogramações persistidas são contadas; projeções automáticas de saldo não são registros históricos de reprogramação.

## Refatoração e limites

Separação dos serviços de ciclo de vida (agenda_lifecycle.py) e aderência (agenda_adherence.py), painel JS isolado, reaproveitamento de regras de exclusividade e execução. Retirada de reservas inválidas da grade futura, manutenção de avisos de conflitos, remoção de cálculos de tela sem uso. Não foi efetuada uma refatoração geral de todos os módulos de administração, custos e planejamento. As rotinas corretivas/preventivas participam das verificações de disponibilidade e aderência, porém suspensão com saída física e retorno automático por saldo desta versão são específicas da reforma. A rotina conserva a gestão de ordens anterior; conflitos futuros de corretivas/preventivas ainda exigem tratamento manual. Não foi implementado arraste arbitrário de uma única etapa de reforma: retirada individual considera dependências e a reprogramação é por saldo da frota. Ativação inicial da agenda independente continua explícita por compatibilidade.

## Roteiro de homologação com dados reais

1. Guarde o ID e conteúdo da baseline antes das operações. Agende uma reforma antecipada e confirme que não mudou.
2. Registre 50% de avanço em uma etapa; suspenda mantendo o box. Verifique a vaga bloqueada e mão de obra livre.
3. Em outro caso, retire fisicamente a frota; verifique fila, Oficina 3D e disponibilidade de uma nova frota. A primeira não deve voltar à fila sem reprogramação explícita.
4. Retire etapa não iniciada com dependência. Verifique que as dependentes deixam a agenda e que o planejamento original continua intacto.
5. Reprograme o saldo, regularize bloqueios, confirme entrada e retomada. Teste conflito de box e técnico, além de tentativa por usuário sem permissão.
6. Altere prioridade entre frotas aptas. Confirme que nenhuma execução ativa foi interrompida.
7. Compare o compromisso original e o prazo remanejado; o atraso original não pode sumir do indicador. Confira filtros, cancelamentos e extras.
8. Confira o Modo TV e a tela em desktop/celular; valide o banco e a restauração de backup.

## Validação desta entrega

108 execuções de unittest passaram (módulos direcionados, com fixtures compartilhadas); 5 scripts Node de lógica/renderização passaram, além da verificação de sintaxe dos JS alterados. A suíte integral não foi executada com sucesso: `freezegun` e `puppeteer-core` estão ausentes; executáveis Windows, navegador integrado e dados reais não foram homologados. Não considere este ZIP uma release de produção certificada.
