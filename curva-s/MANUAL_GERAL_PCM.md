# PCM Maity V16.4.0 — Manual da versão atual

**Versão comercial 0.9.0 · SQLite esquema 22 · entrega final.**

Leia primeiro o [manual de atualização pelo PCM SERVER](docs/ATUALIZACAO_PCM_SERVER_V16.4.0.html) e as [notas da entrega](docs/V16.4.0-ENTREGA-FINAL.md). **Os testes desta revisão não foram executados, conforme solicitado.** A entrega não inclui assinatura Ed25519 corporativa nem certificação de produção. Os relatórios anteriores, preservados mais adiante, pertencem às respectivas versões e não validam a V16.4.0.

## Atualização da instalação existente

Receba `PCM_MAITY_V16.4.0_Final.zip` e seu `.zip.sha256`. Faça o backup pelo PCM SERVER atual, aguarde a conclusão e encerre o supervisor com **Parar**. Extraia todos os arquivos em uma pasta local nova e permanente. Abra o **`curva-s/PCM_Server.exe` da pasta nova**, na mesma conta Windows da instalação atual.

No **Gerenciador de versões**, confira **Pacote aberto: 16.4.0**, **Esquema necessário: 22** e o banco de origem. Use **Atualizar usando o banco operacional atual**. Se necessário, o acesso está em **Manutenção → Gerenciar versões / migrar**. A troca cria um backup independente e migra uma cópia do banco anterior. Ao terminar, anote o banco novo e o backup e clique **Iniciar** no painel novo. Confirme o caminho do banco migrado, a versão do supervisor e o código em execução.

A **Central de atualizações → Atualizar por ZIP** exige assinatura e esquema igual ao ativo; não executa a mudança 21 → 22. O SHA-256 verifica integridade, sem substituir assinatura. Se a política de assinatura já estiver ativa, a ativação direta também será bloqueada; encaminhe à TI para procedimento autorizado e preserve a política.

A cópia migrada recebe nova geração e encerra sessões/pareamentos anteriores. Entre novamente e revise os envios pendentes dos dispositivos antes de reconciliá-los. Não apague o armazenamento do navegador com registros pendentes. Preserve o banco anterior e a cópia nova. Uma versão de esquema 21 não deve abrir a base 22, e gravações feitas depois da troca exigem conciliação antes de eventual retorno. O manual específico descreve recuperação de transação pendente, caminhos, rede e mensagens.

## Entenda os estados da frota

| Informação | O que representa | Ação correspondente |
| --- | --- | --- |
| Atendimento | Demanda ativa ou explicitamente suspensa | Suspender ou reativar atendimento |
| Fila | Solicitação para uma etapa/destino | Colocar na fila, alterar espera ou retirar da fila |
| Posição física | Onde o equipamento realmente está | Confirmar entrada, retirada ou transferência |
| Execução | Início, avanço, pausa e conclusão do serviço | Iniciar, apontar, pausar, retomar ou concluir |
| Programação | Previsão de datas e recursos | Reservar, reprogramar ou retirar reserva |
| Baseline | Compromisso aprovado para comparação | Aprovar uma referência; não é regravada pelo apontamento |

Uma frota pode estar com execução pausada, permanecer dentro do box e manter atendimento ativo. Esses fatos são compatíveis. A vaga é liberada pela confirmação da saída física, não pela pausa ou pela retirada da reserva.

## Fila, prioridade e capacidade dos boxes

Use **Colocar na fila** nas ações da frota ou da Oficina. Selecione etapa e destino e confirme. A demanda aparece mesmo sem baseline ou reserva e enquanto aguarda recursos ou liberação. Registrar espera não ocupa box nem reserva executantes.

A fila diferencia demanda apta individualmente, aguardando vaga/equipe e aguardando liberação. **Várias frotas aptas individualmente não significam várias entradas simultâneas:** elas podem disputar a mesma vaga ou o mesmo executante. A seleção e a confirmação da entrada conferem novamente os recursos reais. Alternativas de box consideram compatibilidade e capacidade física; escolher uma sugestão não movimenta o equipamento.

O tempo total pertence ao episódio da solicitação. O tempo no destino atual inicia quando a etapa/box de destino muda. Os períodos registrados de suspensão e impedimento são apresentados separadamente; são tempos corridos, sem equivalência automática com HH, produtividade ou responsabilidade do box. A elegibilidade para entrar é observada no momento da consulta; não há cronômetro histórico completo do tempo pronto para admissão. Registros antigos sem datas suficientes permanecem identificados como incompletos.

**Alterar espera** conserva o início total do episódio. **Retirar da fila** encerra a espera sem apagar reserva, avanço ou presença e impede que a mesma previsão a recrie. Uma inclusão posterior ou um novo evento operacional de retorno pode iniciar outro episódio. A prioridade pode ser registrada mesmo sem reserva, com justificativa e auditoria; ela não dispensa dependências, presença, capacidade e equipe.

Na saída durante uma pausa, a espera de retorno é registrada junto com a movimentação. Se houver impedimento, a demanda continua bloqueada tecnicamente até sua resolução. A entrada física encerra a espera. O cadastro inicial não coloca todas as frotas na fila: a solicitação é explícita ou decorre de evento operacional real.

## Entrada, execução, pausa e retorno

Na reforma, a programação é previsão: ausência de reserva, janela futura ou vencida e reserva retirada não bloqueiam o início/continuidade. A etapa pode operar a partir do cadastro, sem baseline, desde que haja compatibilidade, capacidade, dependências resolvidas, jornada e executantes disponíveis. Um box apenas previsto não obriga deslocar a frota de outro box compatível; o vínculo técnico obrigatório do cadastro continua valendo.

Confirme os executantes reais no apontamento. Quando a política permitir entrada e início conjuntos, confirme também a presença física para gravar ambos na mesma operação. **Registrar somente a entrada** permanece disponível. A entrada por si só não registra produtividade. Em corretivas/preventivas, a chegada antes do início conserva a vaga ocupada e a etapa programada até o apontamento real.

Ao pausar, registre motivo e decida se a frota permanece ou saiu. Se a saída ocorrer depois, use **Gerenciar manutenção → Confirmar retirada do box**. Não é necessário criar outra pausa. Se houver outra etapa física trabalhando na mesma frota, pause ou conclua essa etapa antes da retirada. Divergência de presença exige conferência na auditoria de movimentações.

Para retomar, resolva o impedimento, confirme equipe e presença e use **Retomar**. Reformas, retomadas de rotina e de centro de custo não reprogramam silenciosamente a reserva. Trocar equipe também preserva a referência programada. Recursos reais e dependências continuam obrigatórios. A primeira entrada/início de rotina conserva as regras específicas da sua modalidade; a autonomia irrestrita em relação às datas da previsão é o contrato da reforma.

Se a confirmação conjunta não estiver permitida, salve a resolução mantendo a pausa, registre a entrada separadamente e retome. A presença observada e as versões dos registros são verificadas novamente ao confirmar.

## Atendimento e programação semanal

**Suspender atendimento** conserva serviço, avanço, motivo e histórico e retira temporariamente a demanda ativa. A presença só termina com saída confirmada. **Reativar atendimento** devolve a demanda à operação sem iniciar o trabalho nem criar uma reserva.

Salvar uma programação preserva a suspensão existente. A reativação também trata a inconsistência legada em que o atendimento aparecia ativo enquanto a fila permanecia suspensa. Se a frota deve voltar à operação, use a ação explícita de reativação.

**Retirar reserva da programação** remove o compromisso futuro selecionado e as sucessoras pertinentes; não pausa o trabalho, não suspende o atendimento e não retira a frota do box. **Reprogramar saldo** continua sendo uma decisão de programação, com prévia de datas, recursos, dependências e conflitos. Retirar apenas a fila não cancela uma reserva.

A agenda distingue **Plano aprovado**, **Reserva operacional** e **Realizado**. Antes de confirmar um arraste/reprogramação, confira data, box, equipe, jornada e impacto. Cancelar a prévia não grava. Nenhuma edição da previsão substitui confirmação de entrada ou saída física.

## Turnos, HH e histórico de execução

Em **Administração → Turnos**, cadastre nome, horários e, se for comum aos vinculados, a escala. Em **Equipes e executantes**, selecione o turno de cada pessoa e informe o primeiro dia de trabalho do ciclo. Um turno sem escala própria aceita escala individual. **Aproveitar jornadas atuais** agrupa jornadas antigas com prévia e confirmação. **Manter jornada individual atual** preserva o legado até uma escolha explícita.

HH de reforma usa o turno de cada executante, escala e ausências. Cada sessão nova guarda seu calendário; mudanças posteriores no cadastro dividem sessões abertas no horário da alteração e conservam o contexto anterior. A duração da atividade usa a união dos intervalos de execução; HH soma os intervalos individuais. Permanência física tem cálculo próprio.

Intervalos antigos sem jornada histórica comprovada continuam **estimativas**, identificadas na tela. Ao congelar o cadastro disponível na transição, o sistema registra essa origem como `legacy_catalog_at_cutover`; não apresenta o turno como um fato conhecido do passado. Correções retroativas continuam exigindo o fluxo e a justificativa de histórico.

Turnos desativados preservam vínculos existentes e impedem novos. Um período de `22:00–06:00` começa às 22h e termina às 6h do dia seguinte. A escala usa o dia de início desse plantão. A atualização preserva os calendários históricos e a referência aprovada.

## Permissões, dependências e paralelismo

Em **Administração → Usuários e permissões**, confira delegações explícitas e permissões efetivas. As autorizações individuais começam desativadas; contas antigas conservam seus direitos. A tela explica quando uma operação também é concedida por uma permissão ampla antiga. Desmarcar apenas a delegação não revoga esse direito herdado. Escopo de frotas, acesso à tela e proteção de TV somente leitura continuam verificados.

O editor de dependências separa **Bloquear liberação excepcional**, **Permitir avaliar exceção**, **Autorizar início antecipado** e **Autorizar execução em paralelo**. As autorizações exigem a permissão correspondente, apontamento, seleção e justificativa. Não iniciam a atividade nem dispensam posição, capacidade ou equipe.

Novas exceções técnicas têm validade padrão de **24 horas para iniciar**, ajustável até **7 dias**, e vínculo com as regras de dependência da atividade. Mudança dessas regras exige revisão. Alterar só a data prevista não cancela a avaliação. Se a autorização foi usada dentro da validade, continua evidência daquela execução. Autorizações antigas sem prazo permanecem identificadas como legadas. Antes do início, autorização vencida pode ser renovada com nova avaliação.

Etapas independentes da mesma frota podem compartilhar o mesmo box com executantes distintos e uma única presença. Uma frota não ocupa simultaneamente dois boxes; um executante não trabalha simultaneamente em duas atividades. Frotas diferentes só compartilham um box quando sua capacidade permite.

## Curva S física

A visão principal acompanha **o escopo aprovado fixo**. Iniciar uma etapa adicional não amplia silenciosamente o denominador do compromisso original. Extras e escopo operacional consolidado continuam disponíveis, identificados separadamente.

Sem baseline, o avanço do cadastro aparece com sua origem; não existe aderência a um compromisso aprovado inexistente. Compare indicadores usando a mesma referência e o mesmo corte. Avanço acima de um limiar visual não equivale ao encerramento formal de uma etapa.

## Curva S financeira e orçamento

Compare planejado e realizado acumulados no mesmo corte. **Escopo com orçamento** calcula o desvio para as frotas com referência financeira aprovada, incluindo orçamentos de valor zero. **Realizado total** mostra todos os custos datados do recorte e deixa o desvio indisponível. Gasto abaixo do previsto pode acompanhar atraso de execução.

Em **Orçamento de trabalho**, digite zero para registrar R$ 0,00. Deixe o campo vazio para retirar um valor. A lista de pendências inclui alterações fora da página e do filtro. Se outra pessoa alterar o mesmo valor, consulte o orçamento salvo e revise antes de confirmar.

A referência financeira pode ser independente da baseline física, com uma janela linear de apropriação e justificativa na interface. A distribuição proporcional às horas aprovadas e a definição por etapa permanecem disponíveis. Marcos financeiros explícitos são aceitos pelo contrato da API, sem uma nova tela de edição nesta entrega. Referências aprovadas são imutáveis e não deixam de valer apenas por mudança da baseline física.

A curva mede **apropriação de custos**, não pagamentos. Um realizado manual começa **A conciliar**; use **Conciliar / detalhes** para classificar como adicional, já importado, excluído ou pendente, preservando origem e justificativa. Importações posteriores da mesma frota/O.S. podem exigir reconferência. Saldos importados são observados na data da coleta; não se inventam lançamentos anteriores.

## Confiabilidade da oficina

O painel apresenta disponibilidade dos grupos, meta, desvio em pontos percentuais, MTBF e MTTR. A fonte do cálculo continua sendo a O.S. importada. A conciliação compara essa fonte aos encerramentos do PCM e evidencia ausência/defasagem, sem transformar automaticamente toda manutenção registrada em evento de falha.

Em **Importar O.S. e critérios**, confirme intervalo e **Frotas incluídas na cobertura**. Uma frota nova não herda a confirmação histórica. Ausência de O.S. só pode resultar em 100% de disponibilidade quando há cobertura integral confirmada para aquela frota e período.

O.S. do mesmo incidente podem ser vinculadas explicitamente a um evento de falha. Sem vínculo, cada O.S. classificada como falha permanece separada; coincidência de horário não comprova identidade de evento. A disponibilidade usa a união dos intervalos de parada e não duplica períodos sobrepostos.

O MTBF é calculado pelas horas disponíveis divididas pelos eventos de falha iniciados no período. O MTTR padrão considera eventos encerrados no período, inclusive os iniciados antes dele; a coorte por entrada permanece selecionável. O intervalo de entrada até encerramento inclui espera, peças e períodos sem trabalho e não representa só tempo ativo do mecânico. O calendário é de 24 horas por dia ativo; não há horímetro presumido.

Metas por grupo podem ter vigência. A comparação pondera a exposição no período e usa a meta geral fora das vigências específicas. Revise categorias, coorte, cobertura e meta antes de comparar com outro relatório. A edição de critérios corporativos exige o acesso administrativo correspondente; contas com escopo restrito veem a explicação da limitação em vez de um formulário que o servidor recusaria.

## Interface, comunicação e suporte

A navegação, os temas, as exportações e os controles existentes permanecem disponíveis. Ações têm contexto de frota, estado e consequência. O catálogo de componentes está acessível pelo caminho previsto e o diagnóstico de arquivos deriva o inventário das referências da própria versão. O design system usa Segoe UI/system, espaçamentos de 4/8/12/16/24/32 px e botões P de 36 px, M de 40 px e G de 48 px, com toque mínimo de 44 px nos contextos móveis. A paleta clara/escura e a escala completa estão nas notas da entrega; temas e Layout permanecem ajustáveis. Não foi executada inspeção visual em navegador.

Confirmação de gravação e atualização da tela são etapas diferentes. Se o servidor confirmou o comando mas a leitura seguinte falhou, atualize os dados antes de repeti-lo. Não limpe o armazenamento com envios pendentes e não trate ausência de atualização visual como prova de que a gravação não ocorreu.

O PCM SERVER apresenta a versão do supervisor, o código em execução, o banco ativo, a URL e a condição das cópias. Use **Detalhes e caminhos** e **Visualizar logs** para encaminhar uma ocorrência. As verificações internas da partida e as políticas existentes de backup/recuperação foram preservadas; a solicitação de entrega sem testes não desativa controles do produto.

## Limites da entrega

Não foram executados testes, navegador, Windows ou compilação Go nesta revisão. Legados sem evidência continuam identificados como incompletos. A reorganização integral dos módulos grandes e a medição histórica completa de elegibilidade permanecem como evolução técnica. Nenhuma remoção ampla de CSS, navegação, tema ou documento histórico foi realizada sem aprovação específica.

---

# Histórico documental até V16.3.5

> O conteúdo abaixo é preservado como registro das versões anteriores. Números de esquema, iniciadores locais, métodos antigos, validade de exceções e resultados de testes pertencem às revisões citadas. Para a entrega atual, prevalecem as seções V16.4.0 acima e o manual de atualização pelo PCM SERVER.

# Histórico V16.3.5 — Manual da revisão então vigente

**Versão comercial 0.8.5 · esquema SQLite 21 · candidata de homologação.** Leia [fila operacional desta revisão](docs/V16.3.5-FILA-OPERACIONAL.md), [o aceite da fila](docs/ACEITE_FILA_V16.3.5.md), [as melhorias da V16.3.4](docs/V16.3.4-OPERACAO-E-MELHORIAS.md), [a matriz geral de aceite](docs/ACEITE_OPERACIONAL_V16.3.4.md), [a auditoria e o plano original](docs/auditoria-v1632/AUDITORIA_E_PLANO.md), [os fluxos físicos](docs/V16.3.2-FLUXO-FISICO.md) e [turnos e dependências](docs/V16.3.1-TURNOS-E-DEPENDENCIAS.md). O diagnóstico por perfil da V16.3.3 é histórico. As seções de versões anteriores abaixo conservam os números de esquema e o estado de homologação da época.

## Abrir a candidata local

Extraia o ZIP em uma pasta nova e abra `INICIAR_PCM_LOCAL.cmd` na raiz. Informe um backup SQLite na primeira abertura ou crie uma base vazia. O iniciador copia e migra os registros, cria uma conta de homologação e conserva o arquivo de origem. A conta ativa aparece no terminal. Defina senha exclusiva e mantenha a janela aberta; Ctrl+C encerra o servidor local.

O pacote não contém dados da empresa. O iniciador local desativa envio de e-mails e sincronização automática de fontes. Os executáveis Windows foram conservados, sem recompilação, e a candidata não possui assinatura oficial para o atualizador de produção. Para voltar a uma versão anterior, use o aplicativo e a cópia de banco compatíveis daquela versão.

## Fila operacional da reforma

Use **Colocar na fila** nas ações da frota ou na Oficina. Confira a etapa e o box de destino, acrescente uma observação se necessário e confirme. A frota aparece na fila mesmo sem plano aprovado ou reserva semanal e enquanto aguarda vaga, equipe, dependência ou resolução de impedimento. Registrar a espera não ocupa box nem reserva executantes. As ações exigem apontamento e acesso à frota, sem exigir programação ou autorização excepcional.

A lista distingue **Pode entrar agora**, **Aguardando vaga ou equipe** e **Aguardando liberação**. O cartão identifica a etapa, a origem e o horário registrado da espera. Esse relógio é independente da baseline; as esperas provenientes apenas da previsão ficam identificadas como estimadas. Os intervalos são horas corridas, incluindo períodos em que a demanda está impedida; não equivalem a horas produtivas perdidas. A suspensão do atendimento conserva a origem da solicitação, mas retira a demanda da fila ativa até a reativação.

Retornos anteriores a esta revisão continuam visíveis. Quando existe uma saída física anterior válida, ela serve como referência estimada; sem essa evidência, o início é apresentado como não registrado e o tempo fica em branco. A previsão não substitui o relógio de um retorno real.

**Alterar espera** permite revisar etapa, destino e observação, conservando o início do episódio em aberto. **Retirar da fila** encerra a espera e impede que a mesma previsão a faça reaparecer. A ação preserva reserva, execução e presença física. Uma inclusão posterior inicia um novo episódio; uma saída física nova também pode gerar uma nova demanda de retorno. O histórico conserva as decisões anteriores.

Ao confirmar a saída durante uma pausa, a espera de retorno é registrada na mesma transação. Se o impedimento continuar ativo, o cartão fica em **Aguardando liberação**. Resolva o impedimento mantendo a etapa pausada para deixá-la apta a retornar. Confirmar a entrada encerra a espera e registra a ocupação; iniciar ou retomar ainda exige a conferência normal da equipe. Uma etapa pausada indicada na fila tem prioridade sobre sugestões genéricas de outras etapas da mesma frota.

A conclusão corrente de uma preparação sem box pode registrar a espera da próxima etapa que exige box. Uma conclusão dentro do box mantém a presença até a saída confirmada. Correções históricas e registros futuros não criam demanda operacional por conta própria. O cadastro inicial não coloca todas as frotas em fila: a primeira espera é uma solicitação explícita ou decorre de um evento operacional real.

## Entrada, pausa e retirada física

No apontamento da reforma, selecione os executantes reais e confira o box da etapa. Quando **Permitir confirmar entrada e iniciar na mesma operação** estiver habilitado, marque a confirmação da presença física e a confirmação dos executantes antes de iniciar. O salvamento verifica a etapa e a equipe escolhidas e registra entrada e início juntos. **Registrar somente a entrada** continua disponível para registrar a chegada separadamente e conservar os demais campos em edição.

Uma etapa anterior sem uso de box não consome a primeira entrada física da frota. **A programação é previsão: ausência de reserva, reserva futura ou vencida e reserva retirada não impedem a execução da reforma.** Tarefas cadastradas podem começar sem plano aprovado; a comparação com baseline exige uma referência aprovada. Um box apenas previsto não obriga a deslocar uma frota já presente em outro box compatível. O box técnico obrigatório do cadastro continua valendo. A posição confirmada é a referência da execução e a baseline não é regravada pela entrada.

Se houver impedimento real, o sistema informa a causa: predecessora pendente, atendimento explicitamente suspenso, incompatibilidade, falta de vaga, equipe incompleta/ocupada ou fora da jornada. Use **Revisar equipe e iniciar** para conferir a seleção quando a equipe de referência não puder executar. A autorização de entrada excepcional não é necessária apenas por executar fora da programação.

Em **Administração → Usuários e permissões → Editar usuário**, o Administrador pode habilitar **Registrar apontamentos e posições** e autorizações específicas para um Gestor: entrada excepcional, exceções técnicas, correção de O.S. executada, revisão de conflitos históricos e gestão de atendimento/reservas. As autorizações específicas começam desativadas e exigem apontamento. Mantenha as telas e frotas permitidas conforme a responsabilidade do usuário. Ao salvar, as sessões da conta são encerradas e a pessoa precisa entrar novamente. A entrada excepcional exige justificativa e registra presença; iniciar ainda depende das regras de execução. Retomada, reativação e retirada física normais dependem de apontamento, sem exigir programação.

**Pausar conserva a vaga enquanto o equipamento permanecer fisicamente no box.** Informe o motivo e selecione se permanece ou se já saiu. Se a saída acontecer depois, abra **Gerenciar manutenção → Confirmar retirada do box**. A ação também aparece nos pontos de consulta da frota e da oficina. Ela preserva o avanço, o início real e o motivo da pausa; não é necessário criar outra pausa.

O comando mostra frota, origem, destino e consequência. Confirme somente após verificar a movimentação no local. Uma transferência registra saída da origem e entrada no destino na mesma decisão. Se a posição mudar enquanto a confirmação estiver aberta, atualize os dados e confira novamente. Uma recusa não deixa metade do movimento gravada.

Se outra etapa da frota estiver trabalhando, a retirada fica bloqueada com explicação. Pause ou conclua todas as etapas físicas pertinentes. Registros de presença divergentes exigem conferência na **Auditoria de movimentações**. A retirada de reforma pode ser feita nas telas operacionais permitidas, com apontamento e escopo da frota; não exige abrir outra tela apenas para liberar a vaga.

Em corretivas e preventivas programadas, **Confirmar entrada no box** registra a chegada antes do início produtivo. A etapa permanece Programada e a vaga passa a constar como ocupada. Não há início real nem horas produtivas geradas por essa entrada. O início posterior volta a conferir equipe, jornada, dependências e recursos. A prioridade de candidatos já liberados e a capacidade continuam sendo respeitadas.

Uma entrada confirmada antes do trabalho também pode ter sua retirada registrada. Não cancele nem mova a programação para simular uma saída física: registre a retirada primeiro. Se permaneceu durante a pausa, a retomada conserva a visita aberta. Se saiu, resolva o impedimento, marque **Pronta para retornar** e confirme a retomada; a nova visita conserva as anteriores.

## Atendimento, reserva e retorno

**Suspender atendimento** retira temporariamente a demanda ativa e pausa as etapas em execução, mantendo avanço, motivo, serviço e histórico. Pode ser usado também antes do primeiro início. Informe se a frota permanece ou saiu; somente uma saída confirmada libera a presença. Quando for atender novamente, **Reativar atendimento** devolve a demanda à operação, sem iniciar o trabalho nem criar uma reserva. A entrada e a equipe serão conferidas nas suas próprias ações.

**Retirar reserva da programação** remove o compromisso futuro selecionado e suas sucessoras dependentes, com motivo e confirmação de reserva fixada quando aplicável. Não pausa execução, não suspende o atendimento e não libera o box. A frota continua apta à operação pelos recursos reais. **Reprogramar saldo** calcula outra janela com prévia, recursos e conflitos e continua exigindo programação.

A espera operacional registrada possui controle próprio: use **Retirar da fila** para encerrá-la. Retirar somente a reserva não cancela essa solicitação de atendimento; retirar somente a espera não cancela a reserva.

**Retomar** valida versões dos apontamentos, equipe, impedimentos, dependências e presença, sem recalcular datas da agenda. Não exige reserva válida no horário. Confirme a equipe; se houve saída, confirme a nova entrada. A reserva anterior e a baseline permanecem preservadas. A opção antiga de primeira entrada passa a controlar sugestões automáticas; uma entrada explicitamente selecionada continua sujeita às regras reais, independentemente dessa preferência.

Se a pausa tiver um impedimento registrado, confirme explicitamente que ele foi resolvido. Quando a política não permitir entrada e início conjuntos, salve essa resolução mantendo a etapa pausada, registre a entrada física separada e então retome. Uma mudança apenas na previsão durante a revisão não impede a retomada; alterações no apontamento ou na posição ainda exigem nova conferência.

## Programação semanal

As telas distinguem **Plano aprovado**, **Reserva operacional** e **Realizado**. A comparação ajuda a identificar execução antecipada, atraso e saldo sem substituir a referência aprovada. Os cards mantêm frota, modalidade, serviço/O.S. e etapas identificados, inclusive quando uma frota tem mais de uma modalidade no dia.

Ao arrastar, confira data de destino, início/fim, box, equipe, jornadas e impacto nas etapas seguintes antes de confirmar. O servidor recalcula e verifica se os dados da prévia continuam atuais. Cancelar a prévia não grava. Exportações usam o recorte e os filtros apresentados; a prévia não é autorização para movimentar fisicamente o equipamento.

O esquema agora é 21, com tabelas próprias da fila e das confirmações de comandos. A cópia anterior é preservada antes da migração. Não abra a base migrada com a versão antiga; para retorno, use o aplicativo e a cópia anterior compatíveis e concilie registros feitos após a troca. Integrações próprias devem seguir os contratos em `docs/V16.3.5-FILA-OPERACIONAL.md` e `docs/V16.3.2-FLUXO-FISICO.md`.

TV pareada exige conta de consulta, sem permissões operacionais. Use a sessão pessoal do Gestor para apontar ou autorizar entradas; sessões pareadas permanecem somente para exibição.

## Turnos cadastrados

Em **Administração → Calendário da oficina**, marque **Oficina aberta 24 h por dia** se a operação física inclui noites, fins de semana e feriados. Dias e horários padrão continuam disponíveis para as jornadas herdadas.

Em **Administração → Turnos**, cadastre o nome, os horários e uma escala comum, como **5x1**. São cinco dias de trabalho e um de folga. Em **Equipes e executantes**, selecione o turno e informe o primeiro dia de trabalho no ciclo daquela pessoa. A tela mostra os horários e a escala herdada. Edições de turno atualizam os vínculos e passam pela conferência de reservas afetadas. Ausências continuam individuais.

Use **Aproveitar jornadas atuais** para conferir grupos de colaboradores com horários iguais, nomear os turnos ou reutilizar um equivalente e salvar os vínculos em conjunto. Até converter, **Manter jornada individual atual** conserva os horários anteriores. **Horário padrão da oficina** usa os horários cadastrados no calendário.

Desativar um turno conserva os vínculos existentes e impede novos. Renomear conserva o identificador. A importação de executantes preserva os vínculos e períodos que a planilha omite. O cadastro rejeita sobreposição, inclusive após a meia-noite. O histórico preserva a referência aprovada e os calendários de execução já registrados.

## Dependências e paralelismo dos boxes

O editor divide os comandos em **Proteção da dependência** e **Liberação desta execução**. Selecione as etapas pelo nome e identificador e informe a justificativa. **Bloquear liberação excepcional** protege os vínculos contra exceções; **Permitir avaliar exceção** retira essa proteção e mantém a dependência em vigor.

**Autorizar início antecipado** dispensa os vínculos selecionados que bloqueiam o início naquele momento. **Autorizar execução em paralelo** registra a independência técnica dos vínculos selecionados, inclusive os que ainda não bloqueiam. Ambas exigem aprovação geral ou a autorização específica **Autorizar exceções técnicas**, além de apontamento, e só se aplicam antes do início real. Quando há autorização ativa, aparece **Cancelar autorização**. A autorização não tem prazo automático de expiração, não inicia a atividade e não altera a baseline; consulte o roteiro da versão para seus limites.

Duas etapas independentes da mesma frota podem ocorrer no mesmo box, com executantes distintos, contando uma única posição física. A mesma frota não pode ocupar dois boxes simultaneamente. Um executante não pode trabalhar em duas atividades ao mesmo tempo. Frotas diferentes podem compartilhar um box somente quando a capacidade cadastrada permite. As autorizações de dependência mantêm essas verificações.

## Curva S financeira e conciliação

Em **Financeiro → Curva S financeira**, confira planejado e realizado acumulados até a mesma data, desvio em R$ e %, orçamento aprovado, saldo e comparação por grupo. Orçamento de trabalho só se torna referência da curva após aprovação. Sem referência, o indicador informa ausência; orçamento aprovado igual a zero é tratado como zero e não gera divisão por zero. Gasto abaixo do planejado pode decorrer de atraso de execução.

Em **Orçamento e materiais → Lançamentos**, um realizado manual começa **A conciliar**. Abra **Conciliar / detalhes**, selecione adicionar ao realizado, já incluído no arquivo importado, excluir do consolidado ou manter pendente, e justifique. Importações e lançamentos originais são preservados. Nova importação da mesma frota/O.S. exige reconferir adicionais e duplicados. Os valores pendentes são visíveis e não entram silenciosamente no realizado.

Saldos importados são observados na data da coleta; o sistema não inventa movimentos anteriores. Valores sem data ficam identificados e fora da curva temporal. O painel avisa quando existe realizado sem referência financeira no recorte. A rastreabilidade identifica corte, referência, origem e parcelas por frota/O.S., incluindo pendências de conciliação. Compare o desvio financeiro com o avanço físico: gasto menor não demonstra economia quando a execução está atrasada.

## Indicadores de confiabilidade da oficina

O painel prioriza disponibilidade, meta, desvio em pontos percentuais, MTBF e MTTR. Os grupos são comparados com a meta e as séries mostram a evolução no período. A regra é de calendário de 24 horas, com O.S. importadas e cobertura declarada. Uma frota sem O.S. não recebe disponibilidade de 100% por simples ausência de registros. Confirme cobertura e categorias antes de comparar com outro relatório.

O período padrão é 90 dias, compartilhado com TV. A disponibilidade por frota na TV percorre todo o recorte, enquanto os dez mais críticos ficam em um ranking separado. A classificação configurável de motivos preserva o texto importado e recalcula os indicadores. O detalhamento explica corte, população, cobertura e exclusões e permite conferir as O.S. que sustentam os números. Os grupos e os registros detalhados continuam sujeitos ao escopo do usuário. Não há cálculo por horímetro sem uma fonte de horas operadas.

## Jornada, histórico e impedimentos

A disponibilidade considera os períodos dos executantes; a permanência física do equipamento tem cálculo separado. Os cálculos históricos conservam os registros e a metodologia de cada módulo. Etapas paralelas exigem dependências, equipe e box compatíveis e não duplicam a presença da mesma frota. A confirmação volta a validar recursos.

Use **Registrar histórico** ou **Corrigir histórico**, com justificativa, para execução retroativa ou correção encerrada. Sobreposições exigem conferência e aprovação geral ou a autorização específica **Revisar conflitos de histórico**. Corrigir uma O.S. válida já executada usa aprovação geral ou **Corrigir O.S. executada**, com prévia de impacto, motivo e versão anterior. Se os dados mudarem, reabra a revisão. As causas de impedimento são administradas por código estável; renomear conserva identidade e retirar da lista conserva o histórico. Motivos de novo prazo permanecem separados.

## Backup e validação

O marcador do backup corresponde à cópia concluída. Repetições no mesmo intervalo preservam revisões anteriores; restauração e ensaio verificam a geração da base. A cópia remota trabalha separada do supervisor, com prazo finito, e o encerramento acompanha o progresso. Confira o resultado local e remoto separadamente.

O PCM Server mostra a instalação e a base efetivas e separa estado de execução, última cópia e ensaio de recuperação. O monitor de desempenho da aplicação incorpora medidas do navegador atual, limitadas à aba e ao período de observação. Nenhum conteúdo de formulário ou credencial integra essas medidas. Para reproduzir a amostra HTTP sem dados reais, execute `python tools/medir_operacao.py --saida medicao.json`.

Os resultados completos desta revisão estão em `docs/resultados/RESULTADOS_TESTES_V16.3.5.txt`. Os testes automatizados usam dados sintéticos. Chrome/Edge real, Windows, OneDrive e amostra corporativa ainda precisam de homologação; capturas de versões anteriores não comprovam o novo layout. Use a matriz de aceite desta versão para registrar o resultado efetivo nesses ambientes.

---

# Histórico V16.2.0 · checkpoint de consolidação do esquema 19

**Finalidade.** Esta revisão se destina ao desenvolvimento e à homologação em cópia. O ensaio parte do pacote candidato V16.2.0 com esquema 18. É possível restaurar uma base de esquema 15 em diretório isolado. Guarde separadamente o aplicativo anterior e seu banco original.

### Apontamento da oficina

Na oficina ou no passaporte, abra a atividade. Na agenda, abra a etapa da ordem. Para corretivas e preventivas, escolha iniciar, registrar avanço, pausar, retomar ou concluir conforme a situação apresentada. Informe uma O.S. válida para a execução. Confira a equipe na mesma tela de início ou retomada. A consulta de equipes disponíveis verifica o comando com os dados atuais. A gravação volta a conferir a disponibilidade e a versão do registro. Em uma etapa em andamento, use **Substituir equipe** para trocar executantes preservando o início real, o avanço e a presença no box. Uma recusa conserva a equipe anterior.

Ao pausar, registre o motivo e indique se a frota permanece ou se houve saída física. O avanço fica registrado e a equipe deixa de estar produtivamente alocada. Na retomada de uma frota que saiu, marque-a pronta para retornar após resolver o impedimento. Confirme a entrada no box e a equipe. O saldo usa a jornada disponível e mantém a janela anterior no histórico. Na conclusão, confirme a saída ou a permanência. A última opção deixa a frota visível até que a saída seja registrada. Centros de custo possuem equipe, avanço, pausa e retomada próprios, sem associação a frota ou box.

### Conferência de presença

Se houver mais de uma presença informada ou um vínculo legado de rotina sem início confirmado, a central sinaliza a frota para conferência. O administrador com acesso integral abre a auditoria de movimentações, confere a frota no local, escolhe a origem correspondente ou confirma ausência e registra a justificativa. A decisão é datada no momento da inspeção. Presenças de rotina rejeitadas ficam encerradas na observação e etapas ainda em execução ficam pausadas. A leitura anterior permanece disponível no histórico. Quando outro registro mudar durante a conferência, volte a abrir o caso.

### Ordens de serviço e saldos observados

Em Ações, abra **Regularizar O.S.** para consultar atividades já iniciadas com O.S. pendente no escopo permitido. A correção de uma O.S. válida exige a permissão de aprovação e justificativa. Confira o impacto antes de confirmar. Valores financeiros dependem da permissão de consulta. A alteração conserva o avanço, o início real, a associação dos lotes anteriores e o registro da decisão. A coleta seguinte usa a associação vigente. Uma coleta legada sem associação registrada pode ser reconstruída a partir do histórico disponível na migração. O histórico financeiro identifica a origem do vínculo.

Na consulta financeira, expanda o histórico da O.S. para comparar saldo, variação e vínculo em cada coleta. Uma O.S. compartilhada entre etapas fica sem apropriação direta. Uma etapa com valor zero observado deve ser distinguida de uma etapa sem apropriação. O orçamento de trabalho só entra na curva após aprovação da referência financeira associada à baseline física.

### Recuperação em cópia

1. Identifique um backup SQLite consistente e preserve o instalador/aplicativo da mesma versão. Com o serviço em uso, use o mecanismo de backup do PCM ou a API de backup do SQLite.
2. Em homologação, prepare as dependências do projeto. Na raiz do código, execute `python tools/ensaiar_integridade.py CAMINHO_DO_BACKUP --amostra CAMINHO_DO_XLSX`. O banco de entrada é aberto para leitura. O ensaio cria uma cópia temporária, migra, compara tabelas críticas, verifica chaves e concilia os centavos do lote de amostra.
3. Registre o hash, os esquemas de origem e destino, a quantidade de tabelas verificadas e as diferenças. Para ensaiar retorno de versão, use a cópia anterior junto com seu aplicativo compatível. Gravações posteriores ao backup precisam de conciliação à parte.
4. Consulte a matriz e as evidências desta revisão antes de autorizar qualquer instalação. O checkpoint não é uma entrada para o atualizador.

# Adendo V16.1.1

Consulte [histórico financeiro, configuração da base de três colunas e migração](docs/V16.1.1-HISTORICO-FINANCEIRO.md). As instruções antigas de data/ID se aplicam somente à fonte detalhada.

> **V16.1.0 — candidata incremental:** consulte [o manual de integração financeira e migração](docs/V16.1.0-INTEGRACAO-FINANCEIRA.md) antes de atualizar. A mudança para o esquema 17 requer cópia isolada e homologação; não é uma atualização automática in-place pelo protocolo atual.

## V16.0.0 — Núcleo operacional (candidata incremental)

Navegação em seis áreas, ações de admissão contextuais, comparação de alternativas de programação e central de exceções na visão executiva. Ocupação e capacidade compartilham o gate de recursos; a reabertura de uma baixa não cria impedimento técnico fictício. O backup é ensaiado antes da ativação da atualização. Para diagnóstico local, use `python diagnostico_v16.py --help`. O esquema 16, a baseline e os executáveis Windows são preservados.

Consulte [as alterações, os limites e o roteiro de homologação](docs/V16-NUCLEO-OPERACIONAL.md). Candidata incremental sem assinatura oficial, não homologada para produção.

## V15.3.1 — Prioridades operacionais

A ordem aprovada é aplicada à admissão e fila integrada. Consulte `docs/V15.3.1-PRIORIDADES.md` para critérios e limites.

## V15.3.0 — Consolidação e Integridade Operacional (candidata)

Em Administração → Política operacional, configure a primeira entrada de reforma sem reserva semanal, a confirmação física conjunta com o início e a validade da reserva de executantes (5–240 minutos, padrão 30). O equipamento continua fisicamente no box após a expiração; selecione técnicos disponíveis ao iniciar. Se uma rotina impedida foi retirada, use Marcar pronta para retornar após a resolução e, então, Retomar execução. A baseline e o esquema 16 são mantidos.

Homologue em cópia isolada. O pacote não é uma release oficial assinada. Consulte `docs/V15.3.0-INTEGRIDADE.md` para limites, testes e roteiro.

## V15.0.0 — Reengenharia e Consolidação Corporativa (candidata)

A Administração identifica intervalos de executantes abertos após o encerramento e exibe a etapa afetada. A comparação por grupo mostra entregas pendentes junto ao saldo. Antes da primeira carga ou realização, a matriz semanal exibe um travessão. Na Confiabilidade, o último filtro solicitado prevalece. O ensaio de recuperação também confere centros de custo, serviços e correções de movimentação quando presentes.

Consulte [a auditoria e o roteiro de homologação](docs/AUDITORIA-V15.md).

## V14.0.0 — Consolidação técnica, fase 1 (candidata)

O esquema 16 e a baseline aprovada permanecem inalterados. A conclusão de reforma, rotina e centro de custo usa a mesma proteção cronológica: término anterior ao início é recusado. Backups com referências órfãs são recusados na validação; preserve a origem para recuperação assistida, sem apagar o arquivo. A API recusa comprimento ambíguo e codificação de corpo não suportada. A projeção mantém uma cópia independente por leitor, com menor duração da trava de cache.

Homologue em cópia separada. HTTPS remoto e assinatura Ed25519 continuam obrigatórios para operação produtiva e Central de atualizações, respectivamente. Este pacote não é assinado. Não use duas versões na mesma base ativa. Consulte `docs/V14.0.0-CONSOLIDACAO.md` para os limites e resultados direcionados.

## V13.2.1 — Correções da auditoria operacional

No quadro semanal, corretivas e preventivas podem ser reprogramadas por arraste ou por data. Reformas em espera passam a ter linha de grupo mesmo antes da primeira reserva. No celular, a agenda abre no dia do turno. Use Mais ações para exportar ou programar lote. No Resumo, abra o grupo em atraso para consultar as frotas. O menu da conta permite conferir arquivos de recuperação por identificador de envio.

## V13.2.0 — Evolução integrada (candidata)

A fila offline passa a utilizar IndexedDB no mesmo navegador, perfil e origem HTTPS. O snapshot antigo permanece como fonte de recuperação, não como fila ativa. Antes de rollback, exporte os registros, sincronize e solicite apoio da TI para reconciliar os identificadores. Não limpe o armazenamento nem misture versões. Consulte `docs/V13.2.0-EVOLUCAO-INTEGRADA.md`.

O resumo executivo distingue avanço ponderado da amostra, atividades encerradas e impedimentos; o teste de sensibilidade não é previsão probabilística. A baseline não é alterada.

## V13.1.3 — Estabilização e segurança (candidata)

Antes de atualizar, confirme o backup do banco, sincronize os envios pendentes e feche abas da versão anterior. A fila local é migrada no primeiro registro de alteração para uma representação única e atômica. Os recusados permanecem disponíveis em Envios guardados; descarte somente após conferir os detalhes. Não limpe o armazenamento do navegador quando houver pendências ou indicação de corrupção. O formato novo não é lido por versões anteriores: sincronize ou preserve os registros antes de rollback. Não use simultaneamente abas de versões diferentes. Não é uma migração IndexedDB; dispositivos sem Web Locks ainda exigem uma única aba de operação.

A API remota de produção exige HTTPS (Direct HTTPS ou IIS). O HTTP em loopback serve para diagnóstico local; `--lan-http --environment teste` ou `homologacao` só deve ser usado em rede de testes isolada e sem dados reais. Se a instalação atual é Direct HTTP, migre e homologue HTTPS antes da troca de versão. Não desative a proteção para contornar problemas de certificado.

A Central de atualizações agora exige assinatura Ed25519, com chave pública confiável fora do pacote. Instale `cryptography` no Python utilizado pela Central e provisione a chave por procedimento autorizado da TI. O ZIP candidato distribuído tem SHA-256, mas não assinatura corporativa. Homologue em pasta separada, com cópia do banco ou base fictícia, sem iniciar duas instâncias sobre a mesma base.

O token da prévia é obrigatório para as reprogramações de rotina e reservas convencionais de reforma. Se a proposta mudou, recalcule e confirme. Conclusão técnica anterior pode liberar a dependência, mas nunca confirma a saída física. Os percentuais dos cartões de agrupamento indicam atividades concluídas, não avanço físico ponderado.

Consulte `docs/V13.1.3-ESTABILIZACAO.md` e o relatório de testes. Esquema SQLite 16; sem alteração nos executáveis Go. Não homologada para produção.

## V12.6.26 — Execução de corretivas e preventivas

## V13.0.0 — Simplificação operacional

Consulte `docs/V13-SIMPLIFICACAO.md`. Na agenda, Retomar valida a situação atual sem exigir reserva prévia de rotina. Reprogramar etapa pede início e calcula o término; a cascata depende de confirmação e validação. A reforma suspensa com uma etapa ativa pode calcular o saldo e retomar em uma operação. Os menus Mais opções e Mais camadas preservam as funções autorizadas. Exportar contém PDF e PowerPoint. A baseline aprovada permanece imutável.

Uma ordem cuja janela inicial terminou pode ser iniciada quando liberada na fila e quando o servidor confirma box, técnico, escala, habilitação e reservas atuais. Não é necessário reprogramar só porque o horário passou. O início real é registrado sem alterar o compromisso original; a projeção operacional do saldo é calculada separadamente. Retomadas explicitamente suspensas continuam utilizando sua janela de retomada.

Na fila, use Entrar e iniciar quando disponível. Na programação, selecione a atividade e use Registrar avanço para percentual, impedimento e saldo estimado em um único diálogo. Concluir atividade permite indicar se a frota permanece no box ou se saiu fisicamente. Com permanência confirmada, a vaga só é liberada após registrar a saída. A edição de atividade/O.S. aberta não altera os apontamentos. A reforma aprovada permanece independente.

Homologue em cópia da base antes de atualizar a produção. O banco de produção não acompanha este pacote; o esquema continua 16.

## V12.6.25 — Cobertura da disponibilidade

Em Administração → Integrações → Confiabilidade → Critérios, informe o primeiro e o último dia de cobertura completa das ordens de serviço. A confirmação se aplica à frota cadastrada e requer que a fonte inclua as paradas abertas antes do intervalo. Amplie as datas à medida que conferir novas importações.

Na vigência individual, informe apenas as exceções. Por exemplo, `1991;2026-11-15;` inclui a frota a partir de 15 de novembro. Para uma frota retirada em 20 de novembro, use `1991;;2026-11-20`. As datas são inclusivas. Uma frota atualmente arquivada pode participar do histórico quando tiver vigência informada.

O painel pondera a disponibilidade pelas horas ativas de cada frota. Com cobertura confirmada, zero hora parada equivale a 100% de disponibilidade registrada. Quando falta cobertura, consulte a indicação de amostra parcial e a quantidade de frotas sem dados suficientes. A ação de excluir as O.S. importadas também limpa a confirmação de cobertura.

## V12.6.23 — Decidir na programação semanal

Na Programação Semanal, selecione uma etapa para consultar a entrada registrada, a reserva e os executantes já envolvidos em serviços visíveis. Para comparar datas, abra **Reprogramar / saldo → Outras opções → Comparar alternativas**. O horário de término é comparado com a reserva atual ou, quando ela falta, com a referência aprovada. Escolha uma alternativa para revisar suas etapas e confirmar a reserva.

Em **Oficina ao vivo → Passagem de turno**, consulte as movimentações, os impedimentos de reforma e as alterações de reserva das últimas oito horas. As saídas físicas pendentes aparecem mesmo quando o serviço terminou antes dessa janela. O detalhe da etapa identifica apontamentos, duração estimada e espera por saída conforme os dados disponíveis.

## V12.6.14 — Confiabilidade gerencial

Modelo 01 de confiabilidade: quatro KPIs, disponibilidade por grupo de cadastro, Top 10 alternável (menor disponibilidade, menor MTBF, maior MTTR), distribuição por quantidade de O.S. e histórico individual no recorte. Somente frotas cadastradas com evidência no período entram no cálculo; O.S. externas são preservadas. Sem migração do SQLite. Modo TV usa o painel executivo.

## V12.6.13 — Programação semanal

Consulta da oficina ao vivo acima dos indicadores nas três visões. Percentuais por equipe na escala do texto da grade.

## V12.6.12 — Confiabilidade

Top 10 de disponibilidade por equipamento no período filtrado, com meta e parada acumulada.

## V12.6.11 — Oficina e programação

Programação semanal com detalhe de conflitos por frota, ocupação de HH, legibilidade de equipe, destinatários e retirada física. Histórico periódico em horas e retenção diária em cópias.

## V12.6.10 — Programação e execução

A agenda inativa mostra as reservas do aprovado. Após a ativação, confirme as reservas independentes. O congelamento semanal continua opcional. Novas fotografias incluem as etapas programadas de centro de custo; fotografias anteriores preservam o conteúdo original. A escala 5×1 conta dias corridos desde a data-base; feriados e dias fechados bloqueiam a programação sem deslocar o ciclo. Antes de iniciar um serviço em centro de custo, confira a janela da etapa e a disponibilidade real dos técnicos. Conclua o serviço para liberar a equipe.

## V12.6.9 — Jornada individual dos executantes

Em Administração → Executantes, edite a matrícula e informe os períodos produtivos da jornada, um por linha. Deixar a jornada vazia aplica os horários da oficina. Almoço e descanso são as lacunas entre períodos do mesmo dia. A escala 5x1 precisa do primeiro dia trabalhado. Dias fechados, feriados e ausências bloqueiam reservas. Uma dupla só trabalha na interseção das jornadas. Revise reservas futuras e recalcule o planejamento após alterar uma jornada.

## V12.6.8 — Programação semanal e consulta da frota

Na programação, selecione uma reforma e use Abrir frota no painel. Em Frotas, consulte a ficha pelo passaporte e registre a liberação na seção de prontidão. A aderência compara atividades devidas no prazo original. A ocupação mede intervalos produtivos, limita vagas simultâneas e sinaliza o excesso. A escala individual define os dias do ciclo dentro do calendário da oficina. Os intervalos horários são comuns aos executantes.

> **V12.6.3 / comercial 0.3.3 — candidata:** esquema 16, sem migração a partir da 12.5.5/12.5.6/12.6.0/12.6.1/12.6.2. Novidades em `docs/historico/notas/PCM_V12_6_3.md`. Esta seção prevalece sobre o histórico.

# V12.6.3 — Novidades

- **Personalizar esta tela (Administrador):** botão de paleta ao lado de Imprimir, em todas as páginas com blocos configuráveis. Cada bloco mostra uma barra: exibir/ocultar, título, largura (automática, inteira, metade) e ordem (↑ ↓), por perfil (Padrão geral, Administrador, Planejador, Encarregado, Gestor, TV dedicada). "Ver como este perfil" mostra a página exatamente como o perfil verá. Salvar grava para todos (o mesmo Layout da Administração).
- **Catálogo de Layout completo:** 113 blocos em 16 páginas (e nomes de menu e títulos em todas as 20), inclusive Confiabilidade, Programação semanal (filtros, indicadores, ocupação geral, grade, aderência, oficina ao vivo…), Cronograma aprovado, Planejamento, Recursos e Saúde do servidor. A antiga "Central de segurança" foi incorporada à Saúde do servidor (configurações antigas continuam valendo).
- **Modo TV:** telas novas "Confiabilidade", "Equipamentos críticos" e "Ocupação geral da semana". A programação (padrão e por perfil) virou uma lista: adicionar, arrastar ou ↑ ↓, tirar, tempo por tela, volta completa estimada. "Pré-visualizar" abre a TV com o que está na tela, mesmo antes de salvar, e volta ao Layout sem perder o rascunho.
- **Impressão revisada:** grade da equipe não invade mais o conteúdo seguinte; cartões da agenda, indicadores de Frotas e Curva S, alertas e frotas da fila voltam ao papel; tabelas não quebram datas e números no meio; gráficos ficam com o título; Gantt com dias legíveis; detalhes recolhidos não ocupam folhas.
- **Programação da equipe:** equipe e executante no mesmo tamanho de texto; sem listras alternadas — cada equipe abre um bloco e a linha sob o cursor é destacada.


# V12.6.2 — Novidades

- **Fonte automática da planilha (Confiabilidade → Importar O.S. → Fonte automática, só Administrador):** o servidor busca o arquivo na pasta do OneDrive sincronizada no PCM SERVER (recomendado) ou por link "Qualquer pessoa com o link", na frequência escolhida (15 min a 1 vez por dia, com horário), e importa só quando o arquivo mudou. Mostra última busca, última mudança, próxima busca e o erro com orientação. "Buscar agora" força a busca. O histórico registra "Fonte automática".
- **Serviços em centro de custo (Programação semanal → + Centro de custo):** cadastro de centros de custo (código, nome, área; colar lista; arquivar) e serviços sem equipamento, com etapas, especialidade, executantes, backlog e dias sem execução. Ocupam só executantes; entram na validação de agenda da rotina e da reforma nos dois sentidos. Iniciar, avanço, concluir e cancelar.
- **Dias sem execução (etapas em vários dias):** escolha os dias pulados (cura, peça, terceiro) ou "Pular folgas dos executantes". A frota continua reservada no box; os executantes ficam livres e o dia não conta HH. O cálculo do término pelo backlog já pula as folgas dos executantes escolhidos.
- **Ocupação geral da semana:** gráfico acima da grade com HH por dia empilhadas por Reforma, Corretiva, Preventiva e Centro de custo, capacidade do dia, livre e definições; respeita os filtros de equipe e executante.
- **Confiabilidade:** disponibilidade, MTBF e MTTR em linha com meta; composição do tempo parado por tipo de O.S.; mapa de criticidade MTBF × MTTR; mapa de calor mensal dos equipamentos críticos.


# V12.6.1 — Novidades

## Confiabilidade (Gestão → Confiabilidade)
1. Abra **Importar O.S. e critérios → Escolher planilha** e selecione o Excel de ordens de serviço (o mesmo usado no Power BI).
2. Confira a conferência (novas, atualizadas, ignoradas e por quê) e clique **Importar**. Repetir o mesmo arquivo não duplica nada.
3. Escolha o período e os filtros. Disponibilidade, MTBF, MTTR, falhas, tempo parado e backlog são recalculados na hora.
4. Em **Critérios**, defina o que conta como falha e como parada e a meta. A explicação do cálculo fica em "Como os números são calculados".

## Padronização geral de nomes
**Administração → Importar e padronizar → Revisar nomes.** Desmarque o que não deve mudar e confirme. Depois, ajuste o
**Nome de exibição** de cada equipe em **Equipes e executantes** (ex.: Veículos Automotivos). Uma cópia do banco é gravada antes.

## E-mails
**Administração → E-mails e relatórios → Testar e-mail**: **Diagnosticar** (sem enviar), **Enviar teste** e **Prévia**.

## Programação semanal
- **Por equipe**: mapa de calor da semana; clique na equipe para ver os executantes.
- **Exportar por equipe (Excel)**: uma aba por equipe, resumo e dados.
- Na etapa de uma corretiva/preventiva: informe **Backlog (HH)** e **Executantes previstos** e clique **Calcular término pelo backlog**.

## Ícones e formatos 3D
**Administração → Sistema → Ícones e formatos 3D**: Retirar por classe, enviar ícones próprios e criar formatos 3D próprios.

> **V12.6.0 / comercial 0.3.0 — candidata:** esquema 16, sem migração a partir da 12.5.5/12.5.6. Notas completas, decisões e limites em `docs/historico/notas/PCM_V12_6_0.md`. Esta seção prevalece sobre o histórico.

# V12.6.0 — Operação do dia a dia

## Primeiro acesso e senhas
1. **Banco sem contas** (instalação nova): no computador servidor, abra o **PCM Server → Acesso e rede → Contas de administrador**, informe login e senha (2×) e **guarde os 10 códigos de recuperação** (Copiar ou Salvar em arquivo). Pela linha de comando: `py -3 app.py admin --name LOGIN --db CAMINHO_DO_BANCO`.
2. **Administrador esqueceu a senha**: na tela de entrada, **Esqueci minha senha → Usar código de recuperação**. Sem códigos: PCM Server → Contas de administrador → informe o login existente e a nova senha (a conta é reativada e as sessões dela encerradas).
3. **Outros perfis**: o administrador abre **Administração → Central de Administração → Usuários → ⋯ → Gerar senha temporária**. Vale 24 h e a pessoa escolhe a própria senha no primeiro acesso. Ao cadastrar uma conta, "Exigir troca da senha no primeiro acesso" vem marcado.
4. O login não diferencia maiúsculas nem espaços. Dez falhas seguidas bloqueiam a conta por 10 minutos (também depois de reiniciar o servidor).

## TVs
Cadastre uma conta de perfil **TV** (somente leitura). Em **Central de Administração → Dispositivos e TVs → Parear nova TV**, dê um nome e gere o código de 6 dígitos. Na TV, abra o PCM e toque em **Parear uma TV** (ou abra `https://ENDEREÇO/?parear`). A TV não usa senha e não expira no turno; **Desconectar** encerra o acesso na hora.

## Retirada do box (regra R1)
Concluir uma etapa não move a frota. Em **Operação → Frotas**, "Concluídas, aguardando retirada do box" lista quem terminou e continua no box; passado o prazo de **Metas e prazos → Prazo para retirar a frota do box** (padrão 4 h), vira alerta. Use **Registrar retirada** quando a frota sair fisicamente.

## Cópias de segurança
O PCM Server grava: cópia de intervalo (só se houve alteração), diária (retenção: as N mais recentes, a última de cada semana por 8 semanas e de cada mês por 12 meses), na partida e no encerramento. Cada cópia é verificada e registrada em `backups/catalogo.jsonl`. Uma vez por semana o supervisor restaura a cópia mais recente numa pasta temporária e confere o conteúdo; o resultado aparece em **Visão geral → Ensaio de restauração**. Antes de qualquer migração de esquema no próprio arquivo, uma cópia `…-pre-migracao-v<N>-…` é gravada.

## PCM Server
Quatro áreas: **Visão geral** (estado, cópias, ensaio e **Verificar antes de iniciar**), **Acesso e rede** (contas de administrador, IP/porta, hospedagem, certificados, celulares), **Dados e backups** e **Manutenção** (versões, inicialização com o Windows, logs). Ao clicar **Iniciar**, a verificação roda; um impedimento (ex.: banco sem administrador, porta ocupada, IP mudou) impede a partida e diz o que fazer.

> **V12.5.6 / comercial 0.2.1 — candidata:** esquema SQLite 16. Migração guiada em cópia separada, gêmeo digital, passaporte e filtros TV em `docs/historico/notas/PCM_V12_5_5_EVOLUCAO.md`. O procedimento desta versão prevalece sobre o histórico.

> **V12.5.4 / comercial 0.1.0 — candidata:** instruções atuais de instalação, correção HTTP, três visões de agenda e limites em `docs/historico/notas/PCM_V12_5_4_AGENDA_PDF.md`. Este aviso prevalece sobre versões históricas abaixo.

> V12.1.1 (pré-homologação, esquema 15, atualização pela Central sem migração): os arquivos de `static/` passam a ser servidos com versão de build e `Cache-Control: immutable`. Em publicação via IIS, não sobrescreva o cabeçalho `Cache-Control` das respostas do PCM. Para validar a versão: `python tests/run_all.py --report docs/resultados/RESULTADOS_TESTES_V12.1.1.txt` e `python tools/empacotar_release.py --check` (o relatório precisa ser do código atual). Detalhes: `docs/historico/notas/REVISAO_V12.1.1.md`.

> V11.5.0 (pré-homologação): consulte `docs/historico/notas/ROADMAP_PCM_V12.md` para as mudanças e testes de aceite. A agenda independente governa as entradas programadas; baseline preservada.

# V11.3.0 RC1 — Agenda operacional

Em **Planejamento → Cronograma e programação**, escolha Agenda semanal. O cronograma aprovado permanece em consulta separada. A agenda operacional deve ser ativada explicitamente em instalações antigas; a ausência de reservas não comprova disponibilidade. Use **Adicionar equipamento** e escolha a modalidade. Reforma permite validar a data ou buscar a primeira janela em até 14 dias, com os técnicos e intervalos originais; não há otimização de esperas. Corretivas/preventivas têm formulário lateral, etapas manuais e busca de alternativas por etapa. Clique nas barras para detalhes; arrastar entre datas prepara proposta, não confirma automaticamente. Consulte as três visões, zoom, dia/semana e filtros. A oficina ao vivo usa apontamentos e posições existentes. A coluna de pico visível do box não é garantia de disponibilidade (escopo, continuidade, filtros e ocupação física podem limitar). Congele uma referência semanal para comparar conclusões; só as etapas com término previsto na semana entram no indicador de cumprimento. Ordens alteradas que não podem ser reconciliadas são sinalizadas, não creditadas. Não é possível apagar ou substituir a referência congelada pela interface nesta RC. Faça backup antes de atualizar; esquema 14. Cenários integrados pendentes devem ser recalculados devido à separação entre reservas físicas e de mão de obra. Não há publicação automática da reforma, saldo parcial em execução, reotimização global, admissão integrada, histórico de vigências ou homologação completa. Veja `docs/historico/notas/AGENDA_V11_3.md`.

# V11.2.3 RC1 — Painel do servidor responsivo

O painel mostra resumo de status e caminhos abreviados para manter os botões das quatro abas acessíveis. Use **Detalhes e caminhos** para ler ou copiar os textos completos e **Atualizar detalhes** para consultar o status mais recente. Abas possuem rolagem vertical, inclusive por teclado; maximize a janela se desejar. Esquema 14 preservado.

# V11.2.2 RC1 — Recuperação de janelas

Se perder a janela de configuração, clique no PCM Server ou Gerenciador de versões para recuperá-la. A janela é independente, sem captura modal do teclado/mouse; Esc cancela sem salvar a proposta de rede. Os botões de confirmação e cancelamento ficam no rodapé. A configuração só é aplicada após os controles de confirmação existentes. Homologar no Windows.

# V11.2.1 RC1 — Portabilidade e adaptação de rede

Se o Gerenciador de versões exibir erro 10049, abra **Configurar rede nesta atualização (IP, porta e backup)**. Escolha o IPv4 da máquina atual, confira a porta, o certificado e o destino de backup, confirme a seleção e só então escolha atualizar usando o banco operacional atual. Não é necessário voltar ao executável anterior. Em versões já ativadas, use **Rede e hospedagem → Perfis de rede / trocar IP**, com o servidor parado. Veja [Portabilidade de rede](docs/PORTABILIDADE_REDE.md).

# V11.1.0 RC1 — Equipes, escalas e manutenção integrada

Veja [Equipes, escalas e manutenção integrada](docs/historico/notas/EQUIPES_ESCALAS_V11.md). Atualização compatível com esquema 14, sem migração adicional da V11.0.0. Revise os conflitos da programação após alterações de cadastro. A baseline não será substituída automaticamente.

# V11.0.0 — Programação integrada (RC1)

Novo guia: [Programação integrada](docs/PROGRAMACAO_INTEGRADA.md). Esquema 14: extraia a versão e execute PCM_Server.exe; utilize Gerenciador de versões para migração em cópia do banco. Não instale pelo atualizador de ZIP de esquema 13. Teste em homologação antes de produção.

# V10.6.8 RC1 — Permanência e serviços por box

Em Oficina 3D → Permanência nos boxes, na Web ou no Modo TV, os cartões identificam presença física registrada e serviços em andamento sem ocupação adicional. Quando a frota está registrada em outro box, aparece como serviço paralelo com sua localização; sem registro, aparece posição a confirmar. Os boxes sem visitas abertas ou serviços ativos não aparecem. A ocupação e a média física consideram somente visitas confirmadas. As horas de atividades do box, somadas entre visitas, são convertidas em dias equivalentes à jornada cadastrada; não são dias físicos nem HH. Se faltar cobertura de horas planejadas ou realizadas, o desvio fica sem comparação. Consulte o histórico individual para visitas encerradas. Limites de cartões e campos de apresentação continuam em Cartões e visibilidade TV. Não há migração de esquema.

# V10.6.7 RC1 — Fila adaptativa e apresentações por perfil

Em Administração → Layout e aparência → Modo TV, expanda a página (Curva S, Resumo geral da safra etc.) dentro do padrão global ou do perfil desejado. Marque as telas que deseja exibir; informe a ordem geral e, no perfil personalizado, os segundos de cada tela. Desmarcar uma tela também elimina os horários especiais associados ao salvar. O perfil personalizado continua independente do padrão global. As permissões não são modificadas.

Em Cartões e visibilidade TV, a fila usa distribuição automática por padrão. Se desejar impor a quantidade máxima manual de cartões por box por quadro, desmarque a distribuição automática; o limite manual anteriormente salvo permanece disponível. A consulta Web continua com todos os boxes. A TV mostra apenas boxes com fila. Quando a atividade da entrada possuir impedimento ativo registrado, seu motivo aparece separadamente do motivo automático. A existência de impedimento não prova que ele causou todo o tempo de espera.

# V10.6.6 RC1 — Backups em compartilhamento de rede

Corrige `invalid uri authority` na leitura de arquivos SQLite em caminhos UNC. A base operacional deve continuar em disco local fixo. O compartilhamento deve estar acessível e gravável à conta que executa o PCM; a TI deve validar as permissões. Não apague nem migre novamente uma base já no esquema 13.

# V10.6.5 RC1 — Gerenciador de versões e migração

1. Extraia o ZIP completo em pasta permanente, autorizada pela TI, distinta da anterior. Abra o `PCM_Server.exe` da nova pasta. Quando for detectada uma versão anterior, o assistente exibe o pacote aberto, a versão registrada e a versão do supervisor, se ativo.
2. Selecione **Atualizar usando o banco operacional atual** para manter os dados mais recentes desta máquina; ou selecione outro backup explícito, conferindo o esquema e a última alteração auditada. Confirme a janela de manutenção. Pare outros serviços e processos externos que possam escrever na base. Cancelar ou continuar na versão anterior não altera dados ou configurações.
3. O supervisor anterior é encerrado cooperativamente. É criado um backup local verificado em `%LOCALAPPDATA%\PCM-Maity\instalacoes_arquivadas\versao-...`. A migração 12 → 13 mantém a base anterior e cria nova base local em `%LOCALAPPDATA%\PCM-Maity\dados-versoes\versao-...\oficina.sqlite3`. Em troca sem mudança de esquema e sem outro backup escolhido, o caminho operacional é mantido. A migração em cópia renova a identidade do banco e invalida sessões antigas. Não reutilize apontamentos pendentes da geração anterior sem conferência.
4. A configuração autorizada de rede, portas, certificados e réplicas é mantida. O destino principal precisa estar disponível e gravável. A tarefa de login pode ser atualizada opcionalmente; falhas nessa atualização são informadas. Não mova ou exclua a nova pasta do código; o ponteiro ativo agora indica essa pasta. Atalhos antigos compatíveis com o redirecionamento passam a abrir a versão nova.
5. Confira a versão, o caminho do banco e o backup indicado no painel novo. Clique **Iniciar**, confirme os caminhos e confira versão do supervisor e código em execução. A troca deixa o servidor parado propositalmente. Não opere as duas bases em paralelo como produção.
6. Se a troca for interrompida, reabra esta versão e use **Recuperar troca interrompida**. Se falhar antes de concluir a ativação, a configuração anterior é preservada ou recuperada; o servidor fica parado para conferência. Se já iniciou a nova produção, não faça retorno automático para um backup antigo: isso descartaria lançamentos posteriores. O retorno deve ser autorizado após reconciliação dos dados. Política de assinatura ativa impede troca direta; solicite procedimento aprovado pela TI.
7. O assistente também pode ser aberto em **Instalação > Gerenciador de versões**. Para homologação independente, utilize cópia e porta separadas; a opção no assistente oferece orientação, não provisiona outro ambiente. Windows, tarefas agendadas e certificados/rede reais ainda exigem validação. Não edite `ativa.json` nem apague AppData para atualizar.

# V10.6.4 RC1 — Fila TV sem boxes vazios

No Modo TV, Fila por box apresenta somente boxes com equipamentos aguardando entrada. Se nenhuma frota estiver em fila, exibe uma mensagem geral. A consulta Web continua mostrando todos os boxes. Os limites de cartões e a paginação são preservados.

# V10.6.3 RC1 — Todos os boxes na fila TV

Na apresentação Fila por box, os boxes sem fila aparecem primeiro, inclusive os inativos (identificados), seguidos dos boxes com fila. O resumo informa a cobertura; avance os quadros para consultar todos os equipamentos. Sem fila não significa vaga livre.

# V10.6.2 RC1 — Central de certificados HTTPS

PCM Server > Rede e hospedagem > Central de certificados HTTPS (também pelo PCM Connect, para consulta). Confira SAN, validade, emissor, par PEM e SHA-256. Testar HTTPS publicado verifica cadeia e identidade pela confiança do Python local, não dos demais dispositivos. Exporte relatório à TI. Com servidor parado, gere/renove teste IPv4 privado ou importe certificado/cadeia PEM e chave local da TI. Configuração anterior preservada. Reinicie e teste nos dispositivos. Renovação de teste pode exigir nova distribuição. IIS é gerenciado pela TI; HTTP não usa TLS. Operações PEM exigem cryptography. Nenhuma confiança é instalada automaticamente.

# V10.6.1 RC1 — Cartões e visibilidade da TV

Em Administração > Layout e aparência > Cartões e visibilidade TV, ajuste de 1 a 60 cartões. Padrões: fila Web 15, permanência Web 6, fila TV 15 e permanência TV 6 (por box em cada quadro), ocupação TV 15 antes de Mostrar mais. A TV pode paginar menos cartões por quadro para evitar cortes; fila e permanência não omitem os demais registros. O limite de ocupação continua sendo uma prévia expansível. Os campos opcionais da fila e permanência são globais para TV; a Web não é afetada. Para esconder apresentações inteiras use Modo TV e programação por perfil. Ocultar informação visualmente não restringe o acesso à API. Não há nova migração; preserve backup e atualize a página com Ctrl+F5. Nesta RC, os demais painéis ainda não têm edição individual de campos e não há perfis independentes por dispositivo, exportação dedicada de modelos, prévia dinâmica dos cartões ou faixas de cor personalizáveis.

# V10.6.0 RC1 — Configurações do servidor

Com o PCM parado, abra Backups > Política de backups / portas ou Rede e hospedagem > Configurar servidor / portas. Escolha a frequência de 5 a 1440 minutos entre as opções oferecidas, o horário diário (HH:MM no relógio local do servidor; vazio mantém a primeira réplica diária UTC), a retenção e a réplica secundária opcional. O intervalo de retenção em horas é convertido em quantidade máxima de cópias periódicas, considerando a frequência selecionada; os backups manuais e de encerramento não são eliminados por essa regra. Horários de arquivos periódicos são UTC. A cópia diária local interna do aplicativo é uma proteção independente. A execução depende do servidor ligado; o backup diário configurado é efetuado na primeira oportunidade após o horário. A opção de partida permite gravar o intervalo corrente; se desmarcada, a réplica periódica começa no próximo intervalo. As cópias obrigatórias antes de atualizar continuam protegidas. O destino secundário deve ser configurado e validado explicitamente; a restauração guiada com novo destino principal desativa a réplica secundária anterior. Falhas em uma réplica são registradas, preservando a cópia local. A troca de frequência aplica a nova quantidade de retenção às cópias periódicas gerenciadas. As gerações diferentes do banco têm proteção contra reutilização indevida de snapshots. O painel permite consultar espaço livre e histórico dos arquivos de configuração. Limites de reinício e retenção/tamanho do log do supervisor são configuráveis; não se aplicam a todos os logs auxiliares.

Portas: selecione uma opção ou digite 1–65535. Testar porta verifica a disponibilidade local neste instante, não o firewall. Em Direct use o botão Usar IP na URL ou informe a URL autorizada correspondente; em IIS, a porta interna precisa corresponder ao proxy. O servidor deve estar parado para salvar. Na primeira restauração/seleção de banco, a porta é solicitada. Se aparecer esquema incompatível, não abra diretamente um banco de esquema 12: use Gerenciador de instalação > Iniciar projeto a partir de backup. A migração guiada preserva a origem. Não é necessária migração de esquema 13. Configuração e banco produtivo não acompanham o pacote.

# V10.5.5 RC1 — Fila TV, base e destino de backups

No Gerenciador, use Trocar base / iniciar projeto a partir de backup. Escolha a pasta e o arquivo de origem, confira os dados e selecione explicitamente a pasta existente de destino dos próximos backups. Cancele se não tiver certeza. A partida gráfica exige confirmar os dois caminhos. A pasta anterior e o backup de origem são preservados. O banco operacional restaurado ocupa o caminho configurado, com a base anterior arquivada; não é um novo ambiente isolado. Em Backups > Destino dos backups é possível mudar somente o destino com servidor parado. As réplicas são gravadas em subpastas por identidade. As cópias locais de segurança continuam independentes. Modo TV: fila e permanência em quadros sucessivos sem cabeçalhos isolados.

# V10.5.4 RC1 — Revisão visual transversal

A interface se adapta ao espaço disponível. A Oficina organiza as camadas em grade em telas pequenas. No Modo TV, listas longas são distribuídas por quadros sucessivos, sem exigir rolagem interna; os botões de mostrar mais continuam disponíveis. Após atualizar, use Ctrl+F5. Não exige migração do banco. Consulte o relatório de testes e os limites da revisão.

# V10.5.3 RC1 — Filtros responsivos

Custos e materiais utiliza grade adaptativa, com datas e pesquisas sem sobreposição. A ordem e os critérios dos filtros permanecem iguais. Não exige migração de banco.

# V10.5.2 RC1 — Ajuste de navegação

Cabeçalho responsivo em todas as páginas, atalhos compactos e identificação do usuário preservada. Não exige migração de banco.

# PCM Maity | Manual geral — V10.1.0 RC1

## 10.1.0 — RC1 — Consolidação de navegação e apresentação

- Menu em Gestão, Operação, Planejamento, Administração e Sistema; mesmas rotas e permissões. Área de trabalho inicial por perfil, com atalhos autorizados.
- Pesquisa global por frota, OS, equipamento e atividade no escopo recebido, acessível a quem possui acesso a Frotas.
- Layout por perfil e página: título de bloco quando existe cabeçalho simples, largura de grade e ordem entre irmãos em contêineres flex/grid. Herança do padrão geral; não altera TV nem permissões.
- Resumo Geral: ocupação observada por box, com posições sugeridas separadas e vagas livres omitidas para usuários restritos. Não mede tempo histórico improdutivo. Dicionário dos indicadores, sem alterar cálculos oficiais.
- Workflow: falhas de Windows e navegador não são mais ignoradas. O workflow remoto não foi executado nesta entrega.
- Mantidos esquema SQLite 12, motor, baseline, executáveis lançadores, modos de hospedagem e instalação guiada. Não é uma versão homologada para produção.

Consulte Administração > Layout e aparência > Dimensões e ordem. Abra Buscar no topo para consultar atividades. A ocupação observada e o dicionário ficam no Resumo Geral; podem ser ocultados por perfil.

# PCM Maity | Manual geral — V10.0.1 RC2

## 10.0.1 — RC2 — Operação compacta e instalação guiada

- Operação / Frotas: Tempo nos boxes e Linha do tempo recolhidos inicialmente; abertura mantida ao atualizar a mesma frota. Os boxes são ordenados pelo primeiro início previsto na baseline, sem data ao final; múltiplas visitas ao mesmo box continuam agregadas. Datas previstas visíveis.
- Permanência: grade por box compacta, frotas agrupadas por modelo/equipamento e número, seis cartões por box antes de Mostrar mais. Horas em detalhe recolhido na navegação comum. Indicadores de permanência inalterados.
- Manutenções finalizadas: cartões compactos, linha do tempo de atividades expansível no próprio cartão e consulta detalhada. Frotas totalmente encerradas não aparecem por padrão na operação geral nem na TV, exceto se ocuparem box; busca explícita permite consultá-las. Em escopos restritos, não presume conclusão global por etapas visíveis.
- Administração > Layout e aparência > Nomes e textos: menu, título e descrição inicial por página; gravados no layout global, sem alterar rotas ou permissões. Não é editor de todos os textos internos nem dos títulos das apresentações TV.
- Primeira instalação: nenhuma escolha implícita de banco. Gerenciador abre na ausência de configuração, solicita pasta atual, arquivo de backup, conferência de caminho/data/integridade e confirmação. Banco operacional pode ser selecionado explicitamente. Configuração autorizada existente continua sendo utilizada. CLI sem configuração exige origem explícita; backups e arquivos anteriores não são apagados. A data de arquivo SQLite avulso é a data de modificação, não garantia de última atualização operacional.
- Esquema 12 e motor preservados. Executáveis lançadores mantidos sem recompilação. Testes selecionados aprovados; homologação visual e Windows pendentes.



## 10.0.0 — 2026-11-26 — RC1 (pré-homologação)

- PCM Server: painel com cartões de hospedagem, tempo online, réplica e comunicação; abas por domínio, copiar URL, reinício seguro aguardando liberação do lock (sem matar processos), teste de resposta /healthz em segundo plano, leitura filtrada de logs locais. O executável é um lançador do Python externo; os quatro binários foram recompilados/gerados pelo script Go e os hashes conferidos.
- Resumo Geral: prioridades de entrada/saída e atividades vencidas no escopo visível, com consulta da frota; novas verificações de consistência dos apontamentos.
- Curva S: fluxo acumulado reconstruído por datas reais do escopo atual, sem inferir fila histórica. Curva S oficial e SPI existentes preservados.
- Planejamento aprovado: rede nominal de precedências TI/II e defasagens por frota; folgas em horas de atividade, sem restrições de recursos ou calendário. Simulador teórico de HH, sem alterar dados.
- Modo TV: Prioridades como tela opcional (o Fluxo acumulado foi retirado na Versão 0); até três intervalos especiais diários por perfil no horário America/Fortaleza, com validação de sobreposição, inclusive meia-noite. Cada intervalo fixa uma tela selecionada; fora dele segue a rotação normal. O administrador define os intervalos. Atualização na próxima consulta; pausa manual preservada.
- Novos blocos no catálogo de conteúdo por página e perfil. Esquema 12 e motor preservados.
- Não implementado nesta RC: medição efetiva de tempo improdutivo, reprodução histórica 3D, cadastro permanente de TV, prontuário com fotos/anexos, ordem/dimensões por bloco, reprogramação parcial e horizonte congelado, caminho crítico com restrições de recursos, otimização do motor e API, QR Code e bandeja do Windows, métricas de sessões/CPU/RAM no painel nativo. Exige homologação real e testes completos; consulte resultados.

### Utilização

1. Exporte o backup e encerre o servidor antes de atualizar; preserve a instalação anterior.
2. Abra PCM_Server.exe. Use as abas Instalação, Rede e hospedagem, Backups e Diagnóstico e logs.
3. No PCM Web, abra Resumo Geral, Curva S ou Planejamento aprovado para consultar os novos painéis.
4. Administração > Layout e aparência > Modo TV: marque as telas, configure horários especiais e salve. Conteúdo por página: personalize os novos blocos por perfil.
5. Use HTTP apenas em rede privada isolada autorizada pela TI.

# PCM Maity | Manual geral V8.0.8 — pré-homologação

## V9.0.0 — candidata à produção

1. Antes de atualizar: encerre o servidor, exporte um backup pelo Gerenciador de instalação e mantenha a versão anterior disponível. O esquema SQLite permanece 12.
2. Abra Administração > Layout e aparência > Conteúdo por página e perfil. Expanda a tela desejada. Em Padrão geral escolha Exibir/Ocultar; por perfil escolha Herdar, Exibir ou Ocultar. Salve o layout. A configuração é apenas visual; para restringir acesso use Usuários e permissões. Filtros e funções essenciais continuam disponíveis.
3. Em Modo TV, escolha a programação por perfil, telas, ordem, segundos e atualização. As apresentações continuam sem edição local. Inteligência operacional e Projeção de conclusão são telas opcionais.
4. Na parte superior de Layout e aparência, consulte TVs conectadas. O sinal é recebido a cada 15 segundos; após 45 segundos sem sinal o dispositivo é marcado desconectado. Atualizar dados solicita uma leitura integral no próximo sinal; a confirmação depende de a TV receber e aplicar o comando. Identificação e presença são temporárias nesta instância; não equivalem a cadastro permanente de TVs.
5. A Curva S preserva o planejado e realizado oficiais. A projeção separada estima a data de conclusão pelo ritmo físico recente; não modifica atividades nem a baseline.
6. Em Planejamento aprovado, compare a versão vigente com versões anteriores. A comparação é somente leitura.
7. Para uso HTTP, selecione Direct HTTP operacional no gerenciador de hospedagem, somente em rede privada isolada e autorizada pela TI. HTTP não criptografa senhas ou informações em trânsito. Prefira HTTPS/IIS para uso corporativo.
8. Esta versão é candidata à produção, não versão homologada. Execute a homologação na rede e no Windows reais, valide o banco e o rollback, e confronte o planejamento com HF04 antes da liberação definitiva. Veja docs/resultados/RESULTADOS_TESTES_V9.0.0.txt.


**Instalação, operação, segurança, atualização, inicialização Windows e migração Direct → IIS**  
Uma instância operacional por conta Windows. Python 3.11+ (64 bits recomendado). A base operacional V10.3.0 usa esquema 13. A restauração guiada aceita backup de esquema 12, migra somente a cópia preparada e exige confirmação. O atualizador automático não aceita mudança de esquema. O instalador não cria banco vazio. Use a conta de execução definitiva do servidor desde o início. A base real não acompanha o ZIP.

## 1. Instalação do zero (modo Direct)

1. Encerre todas as instâncias anteriores do PCM. Não execute a mesma base em dois computadores. Garanta uma cópia íntegra da base e que a sincronização da origem tenha terminado.
2. Extraia o ZIP em uma pasta de trabalho fixa: Área de Trabalho, C:\PCM-Maity ou OneDrive corporativo, com os arquivos disponíveis localmente. Uma Área de Trabalho redirecionada ao OneDrive tem as mesmas regras de sincronização. Evite executar diretamente de dentro do ZIP. Se mudar a pasta, atualize a tarefa de inicialização. Coloque **apenas a base operacional** em `curva-s\dados\oficina.sqlite3`. O nome pode ser diferente se for o único arquivo SQLite válido em `dados` ou na raiz do projeto. Não coloque outras cópias na mesma pasta.
3. No Windows, execute **PCM_Server.exe** (o executável existente chama o novo código Python) ou, no terminal dentro de `curva-s`, execute:

```powershell
py -3 pcm_install.py
```

O Python detecta a base, verifica integridade e esquema, escolhe a interface privada se inequívoca, prepara uma cópia consistente local, instala `cryptography` se necessário, gera o certificado de teste de 365 dias, configura a réplica e salva a configuração persistente. A biblioteca requer acesso a um repositório Python autorizado se não estiver instalada. O PCM inicia o supervisor, que abre a aplicação no navegador após o backend responder. A primeira instalação registra a autorização explícita implícita no uso deste instalador de implantação, destinado à TI; não é uma autorização independente da empresa.

Se o Python não estiver instalado, instale Python 3.11+ aprovado pela TI; o executável não instala o interpretador. A primeira configuração não pede respostas quando existe apenas uma base válida e um IPv4 privado elegível. Se houver mais de uma base ou rede, indique explicitamente:

```powershell
py -3 pcm_install.py iniciar --banco "D:\Bases\oficina.sqlite3" --ip 192.168.3.63
```

O IP acima é exemplo; use um IP efetivamente atribuído à máquina. Para usar outra porta ou uma pasta de réplica específica, acrescente `--porta 8081 --replica "D:\PCM_Backups"`. A pasta de réplica deve ser autorizada e independente da pasta do banco. Se a pasta do projeto não estiver no OneDrive, a réplica padrão é local e não substitui uma cópia externa.

## 2. Armazenamento e atualização

| Local | Função |
|---|---|
| `%LOCALAPPDATA%\PCM-Maity\dados\oficina.sqlite3` | Banco ativo padrão (não sincronizado) |
| `%LOCALAPPDATA%\PCM-Maity\config\corporate.json` | Configuração permanente |
| `%LOCALAPPDATA%\PCM-Maity\config_last_good.json` | Última configuração gravada com sucesso |
| `%LOCALAPPDATA%\PCM-Maity\config_backups` | Configurações anteriores |
| `%LOCALAPPDATA%\PCM-Maity\certificados_teste` | Certificados e chaves locais, separados por versão |
| Pasta irmã `PCM_Backups` do projeto OneDrive | Réplicas verificadas de 30 min, diárias e de encerramento |
| Pasta do banco `corporate` e `backups` | Logs do supervisor, estado e cópias locais |

A partir desta versão, `corporate.json` não precisa ficar dentro da pasta distribuída. Configurações históricas nunca são importadas automaticamente; o exemplo não é utilizado. Se a configuração permanente for apagada, escolha explicitamente Recuperar ou Reinstalar — manter dados. Se o banco configurado estiver ausente, o instalador não adota outra cópia silenciosamente. Se houver duas bases sem configuração inequívoca, escolha a operacional pelo caminho (a existente no destino padrão nunca será sobrescrita). Uma nova pasta de projeto com o mesmo usuário Windows reutiliza a mesma instalação. Para outra conta ou servidor, migre a base e configure o novo ambiente de forma controlada.

Para migrar da V7.24.1 para a V7.24.2, pare o servidor, aguarde o backup final e extraia a V7.24.2 em pasta separada. A partir da V7.24.2, utilize a Central de atualizações para instalar versões futuras compatíveis; veja a seção 10. Não apague `%LOCALAPPDATA%\PCM-Maity`, a réplica nem os arquivos do banco operacional. O instalador não reinicializa os usuários ou o planejamento. Ao copiar a base pela primeira vez, sessões antigas são encerradas; faça novo login. A sincronização OneDrive é externa e precisa ser conferida. Certificados de teste próprios são renovados 30 dias antes de expirar, ou quando o IP muda; certificados corporativos importados não são substituídos. A confiança nos clientes continua necessária.

## 3. Comandos Python

Execute sempre a partir da pasta `curva-s`, usando a mesma conta Windows do servidor.

| Comando (`py -3 pcm_install.py ...`) | Efeito |
|---|---|
| `iniciar` ou sem argumento | Prepara e abre o painel, com partida automática por padrão |
| `preparar` | Configura, sem iniciar o servidor |
| `iniciar --sem-navegador` | Supervisor em primeiro plano, sem GUI; use outro terminal para parar |
| `diagnostico` | Mostra configuração e estado do processo |
| `parar` | Solicita encerramento normal, aguarda liberação do banco |
| `iis --url ... --pasta-iis ...` | Para o supervisor se estiver ativo, prepara proxy e troca o modo |
| `direct --ip ... --iniciar` | Volta ao modo Direct e abre o painel de partida |
| `verificar-iis` | Confere backend local e HTTPS público com TLS confiável |
| `ativar-inicio` | Cadastra/atualiza a tarefa para iniciar após login no Windows |
| `desativar-inicio` | Remove a tarefa de inicialização (não para o servidor atual) |
| `status-inicio` | Consulta o cadastro da tarefa |
| `manual` | Abre este manual HTML |
| `--help` | Lista as opções |

A partir da V7.24.1, o iniciador e seus processos Python não abrem uma janela CMD durante a operação normal. O painel gráfico continua visível e os logs continuam disponíveis. O processo não é ocultado de administradores, ferramentas de inventário ou monitoramento.

`PCM_Server.exe` mantém o painel de parada, diagnóstico, backup, configuração manual, restauração e manual. Se ocorrer erro, não force o processo nem ignore a mensagem: revise o diagnóstico e os logs. Se a porta ainda estiver ocupada, aguarde o encerramento das conexões e tente novamente, ou escolha uma porta livre aprovada. Não utilize `iniciar.py` ou outro iniciador antigo para abrir a base de produção.

## 4. Direct versus IIS

**Direct:** navegador → HTTPS/IP:8081 → servidor Python → SQLite local. Certificado PEM de teste é gerado e gerenciado pelo PCM. Para produção, utilize certificado confiável administrado pela TI, firewall restrito às redes autorizadas e identidade adequada de serviço.

**IIS:** navegador → HTTPS/DNS:443 → IIS/ARR → HTTP 127.0.0.1:8081 → servidor Python → o mesmo SQLite local. TLS é encerrado no IIS. O backend não escuta na rede. A URL pública deve ser a real, sem caminho adicional. O Python não é executado dentro do IIS; o IIS é proxy reverso.

### 4.1 Pré-requisitos de infraestrutura

- IIS instalado no mesmo Windows do backend, com módulos de administração `WebAdministration` e `IISAdministration`, URL Rewrite 2 e Application Request Routing (ARR) para a opção automática.
- Nome DNS interno aprovado, resolvendo para o servidor, e certificado corporativo válido com chave privada em `Cert:\LocalMachine\My` e SAN compatível com o DNS.
- Uma conta de execução autorizada com acesso à pasta local do PCM e à réplica. Para provisionar o IIS, abra um terminal elevado **na mesma conta** ou faça a configuração de IIS separadamente e mantenha a aplicação na conta original.
- Porta HTTPS publicada liberada apenas nas redes autorizadas. Backend 8081 exclusivamente loopback. Nunca publique a pasta do código ou da base como raiz de site.
- Política de execução deve permitir o script assinado/aprovado pela TI. Se a execução do script PowerShell estiver bloqueada pela política, use o procedimento manual; o Python não desativa a política.

### 4.2 Migração automática (IIS e módulos já instalados)

No PowerShell elevado, consulte certificados disponíveis:

```powershell
Get-ChildItem Cert:\LocalMachine\My | Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey
```

Substitua os três valores de exemplo (DNS, diretório e thumbprint) pelos valores aprovados:

```powershell
py -3 pcm_install.py iis --url "https://pcm.seudominio.interno" --pasta-iis "C:\inetpub\PCM-Maity" --provisionar-iis --thumbprint "THUMBPRINT_HEXADECIMAL_DE_40_CARACTERES" --iniciar
```

O comando faz pré-verificações administrativas, prepara `web.config` em raiz dedicada, encerra o PCM com segurança, configura o backend em loopback, cria backup da configuração IIS, habilita o proxy ARR no nível do servidor, permite a variável `HTTP_X_PCM_CLIENT_IP`, cria um pool dedicado e um site HTTPS com SNI e certificado indicado, e inicia o PCM. O provisionador usa comandos nativos PowerShell chamados pelo Python. Não substitui sites, pools ou vínculos existentes; diante de conflito, interrompe. As duas alterações globais (ARR e variável permitida) são explicitamente autorizadas pelo parâmetro `--provisionar-iis`. Se houver falha, revise a configuração global e o backup IIS; o programa não restaura a configuração global automaticamente porque pode haver outras alterações simultâneas. A configuração anterior do PCM é recuperada em caso de falha do provisionamento se a base permanecer a mesma; reinicie conforme o modo anterior. O site criado pode precisar de revisão/limpeza manual se a falha impedir a remoção automática.

### 4.3 Migração manual (IIS já administrado ou opção automática indisponível)

```powershell
py -3 pcm_install.py iis --url "https://pcm.seudominio.interno" --pasta-iis "C:\inetpub\PCM-Maity"
```

No IIS Manager:

1. No servidor, abra Application Request Routing Cache → Server Proxy Settings e habilite Enable proxy.
2. Em URL Rewrite → View Server Variables, permita `HTTP_X_PCM_CLIENT_IP`. O proxy sobrescreve esse cabeçalho com o endereço observado no IIS.
3. Crie site dedicado apontando para a pasta com **somente** `web.config`. Use um application pool dedicado (No Managed Code). Mantenha autenticação anônima para o PCM fazer login e perfis. O proxy encaminha para `http://127.0.0.1:8081` (ou a porta escolhida).
4. Configure vínculo HTTPS com DNS real, certificado corporativo e SNI quando aplicável. Não use a pasta do projeto nem a do banco como raiz IIS. Não deixe HTTP público para o PCM.
5. Inicie pelo `PCM_Server.exe` ou `py -3 pcm_install.py iniciar`. O servidor deve escutar exclusivamente em `127.0.0.1` no modo IIS.
6. Valide limites de upload e timeout ARR para os arquivos Excel e recálculos reais; teste com base de homologação. Consulte também `iis/GUIA_IIS.md` para detalhes adicionais (use os comandos novos deste manual para o backend).

### 4.4 Validação e reversão

```powershell
py -3 pcm_install.py verificar-iis
```

O comando confere o backend e consulta `/healthz` na URL HTTPS pública, com validação TLS normal. Teste de outro dispositivo, autenticação, gravação de uma pendência em homologação, sessão, recálculo e backup. Erro 502: verifique o backend, o ARR, o `web.config` e os logs. Não desative a verificação TLS para contornar um certificado inválido.

Para voltar a Direct, interrompa o site PCM dedicado no IIS para evitar apresentar um proxy sem backend; não pare sites alheios. Execute:

```powershell
py -3 pcm_install.py direct --ip 192.168.3.63 --iniciar
```

O comando retorna ao modo direto com o mesmo banco e reutiliza o PEM válido compatível. Se necessário, cria novo certificado **de teste** gerenciado pelo PCM. O site IIS e seus certificados não são removidos automaticamente. Confira as regras de firewall e a nova URL. O backend não deve ficar aberto em dois modos simultaneamente.

## 5. Continuidade operacional e limites

- Para iniciar após o boot sem sessão interativa, configure uma tarefa do Agendador de Tarefas com a conta de serviço autorizada e `python.exe` + caminho absoluto de `pcm_install.py iniciar --sem-navegador`; use a pasta do projeto como diretório inicial e política de instância única, sem limite de duração. O OneDrive precisa de um cliente de sincronização operante nessa conta; para servidor sem sessão, prefira réplica corporativa gerenciada, por exemplo SMB autorizado, e teste permissões e recuperação.
- A instalação não modifica firewall, DNS, política de execução, confiança global dos certificados, direitos administrativos nem instala automaticamente extensões de IIS. Esses requisitos dependem do ambiente Windows. O PEM autoassinado não é certificado corporativo confiável.
- Restore: selecione uma cópia íntegra no painel “Restaurar em cópia” e valide separadamente. Nunca sobrescreva a base ativa. A recuperação de configuração não recupera arquivos apagados de banco que não possuem backup.
- O instalador e a troca do backend foram testados em Linux com SQLite de demonstração e pasta simulada OneDrive. A execução nativa Windows, provisionamento efetivo do IIS/ARR, confiança TLS de clientes e sincronização remota devem ser homologados no ambiente alvo.

## 6. Inicialização automática após reinicialização do Windows

No painel PCM_Server, clique em **Inicialização Windows** e escolha Sim. Ou execute, na conta definitiva do servidor:

```powershell
py -3 pcm_install.py ativar-inicio
py -3 pcm_install.py status-inicio
```

O Python cadastra a tarefa visível `PCM-Maity-Logon`, no Agendador de Tarefas, com execução 30 segundos após o login do usuário, nível de privilégio limitado, sem senha armazenada, sem limite de duração e política de instância única. O painel abrirá e iniciará o servidor conforme a configuração de partida automática. Não exige que a janela de CMD permaneça aberta. O Windows pode impedir o cadastro por política corporativa; nesse caso consulte o Agendador e os logs, não desative a política. O caminho da tarefa é absoluto: ao mover a aplicação, recadastre a tarefa. Para desativar:

```powershell
py -3 pcm_install.py desativar-inicio
```

Antes de desligamento planejado, clique **Parar** e aguarde o backup final. Um desligamento forçado não garante backup final; o SQLite poderá recuperar transações confirmadas pelo WAL ao reiniciar. Confira integridade e eventos após falha elétrica. Use endereço IP reservado pelo DHCP ou DNS administrado, para que clientes saibam onde acessar.

**Antes do login:** a tarefa padrão não inicia antes de uma sessão de usuário. Para disponibilidade 24h, a TI pode configurar uma tarefa de boot ou serviço Windows com uma conta de serviço dedicada, perfil e caminhos de dados próprios, ACLs mínimas, recuperação de falhas e encerramento controlado. O comando de backend é `python.exe C:\PCM-Maity\curva-s\pcm_install.py iniciar --sem-navegador`, com diretório inicial da aplicação e Python absoluto. Prepare e valide a base e configuração com a mesma conta antes de ativar. Não existe serviço Windows registrado automaticamente neste pacote; o comando Python não é, por si só, um serviço SCM. Evite executar a conta pessoal e a conta de serviço simultaneamente. Em serviço, não dependa do OneDrive de uma sessão interativa; configure réplica externa autorizada. IIS não inicia o Python por conta própria. Teste o reinício real em homologação.

## 7. Central de segurança e tráfego

Acesse **Administração → Central de segurança** com perfil administrador, permissão de usuários e acesso à página de configurações. A página atualiza a cada dez segundos enquanto aberta. Os números são da aplicação PCM, não do tráfego geral da rede. Contas e IPs recentes representam atividade em cinco minutos; sessões válidas não equivalem a conexões simultâneas. Os bytes são os corpos HTTP efetivamente lidos/escritos, sem cabeçalhos, TLS, retransmissões e sondas de monitoramento bem-sucedidas. A amostra é limitada a 20.000 requisições em cinco minutos e a interface informa truncamento.

O histórico inclui login aceito/recusado, limitação de login, acessos negados, saídas, erros de servidor, operações POST bem-sucedidas, exportações das rotas monitoradas e revogações. Não guarda corpo das mensagens, credenciais, tokens, cookies, nem parâmetros das URLs. Não é captura de pacotes ou inspeção de outros serviços. Em Direct usa IP do par TCP; em IIS usa cabeçalho próprio sobrescrito pelo proxy local configurado. Não aceite cabeçalhos de proxies externos. Em NAT, um IP pode representar várias pessoas. Não utilize IP como identidade inequívoca.

A página permite revogar todas as sessões de outra conta (não a própria) e exportar o histórico em JSON. Revogação exige confirmação, autorização e novo login da conta afetada. Não cancela operações que já estejam em execução. A auditoria de alterações de negócio continua no histórico existente. Eventos de segurança são gravados em SQLite separado na pasta `logs` ao lado do banco, com nome `<nome-do-banco>.security.sqlite3`, retenção de até 30 dias ou aproximadamente 50 mil eventos (limpeza periódica). O histórico não é prova inviolável, não é replicado com o backup operacional e pode ficar incompleto se houver falhas de disco; exporte e proteja conforme política de TI/LGPD. Restrinja ACLs e acesso ao painel. Os logs de inicialização ficam em `%LOCALAPPDATA%\PCM-Maity\logs\launcher.log` e na pasta `corporate` ao lado do banco. A pasta `logs` junto ao banco contém o log HTTP rotativo.

**Política opcional de rede:** copie `security-policy.json.example` para `logs/security-policy.json` ao lado do banco ativo. Por padrão, nenhuma restrição adicional é aplicada e o limitador de login original permanece ativo. Para habilitar redes CIDR específicas e bloqueio adicional temporário, edite o JSON (exemplo apenas; use suas redes reais):

```json
{"allowed_networks":["192.168.3.0/24","127.0.0.1/32"],"login_block_after":10,"login_block_seconds":300}
```

Encerre e reinicie o servidor após alterar. `login_block_after` aceita 0 (desativado) ou 10–240 falhas por IP em 60 segundos; duração 60–1800 segundos. O bloqueio só restringe novas tentativas de login, não é regra de firewall; é mantido em memória e reinicia com o processo. O limite de tentativas original continua aplicado. `/healthz` não é restringido pela lista adicional. No IIS, teste o cabeçalho do cliente antes de aplicar lista; a falta de IP válido pode bloquear acesso. Guarde uma cópia anterior da política; se houver bloqueio indevido, pare via painel e corrija/remova o arquivo localmente. Nunca desative TLS ou controles corporativos para contornar bloqueio. A lista não substitui firewall. Alertas de volume e falhas são heurísticos, não confirmam um ataque.

## 8. Diagnóstico e recuperação

- Tela Carregando: aguarde a mensagem de falha do carregador, confira o log do servidor, `/healthz`, `/api/session` e F12 → Console; faça Ctrl+F5. Não limpe o armazenamento local se houver apontamentos offline pendentes.
- Após reboot sem acesso: confirme login da conta responsável, tarefa `PCM-Maity-Logon`, resultado da tarefa, status do painel, porta, IP e firewall. Se o IP mudou, rode `py -3 pcm_install.py direct --ip IP_ATUAL --iniciar` com IP válido. Se o DNS IIS mudou, corrija DNS/vínculo/certificado conforme seção 4.
- Configuração apagada: abra Gerenciar instalação e escolha Recuperar configuração anterior ou Reinstalar — manter dados. Se a base local sumiu, não crie banco vazio; localize backups e valide restauração em cópia. Se houver mais de uma base, informe `--banco`. Não sobrescreva a base operacional.
- Certificado: verifique vencimento no painel. O certificado gerenciado local dura 365 dias e é renovado 30 dias antes da expiração; validação no início e a cada 24 h em operação. A renovação causa breve reinício controlado e pode exigir confiança do novo certificado nos clientes. Certificado corporativo do IIS é gerenciado pela TI.
- Backups: com réplica OneDrive ativa, confira último backup de 30 minutos, diário e encerramento. A confirmação do PCM significa gravação local, não conclusão de upload. Fora do OneDrive, configure réplica externa aprovada; duas cópias no mesmo disco não protegem contra perda do disco. Teste restauração regularmente.
- Segurança: altere senhas de implantação, restrinja permissões por tela, mantenha Python/Windows/IIS atualizados, valide TLS nos clientes, limite exposição por firewall e mantenha backups protegidos. O PCM não é um IDS da rede nem substitui a administração de endpoints.

## 9. Validação desta versão

Testes Python automatizados e análise de sintaxe do JavaScript realizados em Linux; o executável Windows foi recompilado para x64. A criação real da tarefa, início após reboot, comportamento de janelas no Windows, IIS/ARR e sincronização OneDrive precisam de homologação local. O projeto não registra serviço do Windows nem altera firewall, DNS, certificados confiáveis do sistema ou políticas administrativas. O pacote não contém banco real.

## Referências técnicas Microsoft

- [Proxy reverso com URL Rewrite e ARR](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing)
- [New-IISSite](https://learn.microsoft.com/en-us/powershell/module/iisadministration/new-iissite)
- [Referência de URL Rewrite](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/url-rewrite-module-configuration-reference)
- [WebAdministration](https://learn.microsoft.com/en-us/powershell/module/webadministration/)


## 9. Gerenciador de instalação — V7.24.1

**Para começar do zero mantendo os dados:** pare o PCM, aguarde o backup final e confirme que não há outra instância, tarefa ou serviço utilizando a base. Se houver publicação IIS, pare o site/proxy dedicado e revise o serviço externo antes da troca. No painel `PCM_Server.exe`, clique em **Gerenciar instalação → Reinstalar — manter dados**. Confirme a base indicada ou selecione a base operacional local. O Python configura Direct, detecta a rede, usa porta 8081 por padrão, gera outro certificado local de 365 dias e configura os backups. Se houver mais de uma interface ou base, não haverá escolha arbitrária.

Pelo terminal:

```powershell
py -3 pcm_install.py parar
py -3 pcm_install.py reinstalar --confirmar --iniciar
```

Se a configuração já estiver ausente, não é necessário executar `parar`, mas confirme que nenhuma instância está rodando. Se houver múltiplas bases, indique o banco que deseja manter:

```powershell
py -3 pcm_install.py reinstalar --confirmar --banco "$env:LOCALAPPDATA\PCM-Maity\dados\oficina.sqlite3" --iniciar
```

O banco local existente nunca é sobrescrito. Se for necessário trocar para outra base, faça uma migração separada com backup e validação. A cópia anterior da configuração e um snapshot verificado do banco ficam em `%LOCALAPPDATA%\PCM-Maity\instalacoes_arquivadas\<data-id>`, com `manifest.json`. Os snapshots não contêm sessões ativas. A reinstalação invalida os tokens de sessão no banco operacional; todos os usuários devem autenticar novamente. Usuários, permissões, planejamento, baseline, cadastros, configurações de negócio gravadas no banco e backups permanecem. Chaves/certificados antigos permanecem no armazenamento local, inativos, para recuperação explícita; não são reutilizados numa reinstalação. Logs e política de segurança são mantidos para auditoria e para não remover restrições existentes. A tarefa PCM-Maity-Logon é removida; reative-a se desejado. O IIS externo, certificados corporativos, DNS e firewall não são removidos nem alterados.

Se a configuração ativa desaparecer, o painel abre o gerenciador. A recuperação somente ocorre por solicitação explícita:

```powershell
py -3 pcm_install.py status
py -3 pcm_install.py recuperar --confirmar --config "C:\caminho\corporate.json" --iniciar
```

Sem `--config`, a recuperação só escolhe automaticamente se todas as configurações históricas válidas tiverem conteúdo equivalente. Arquivos arquivados podem ser selecionados manualmente. Não se substitui uma configuração ativa. Se a configuração aponta para banco ausente, recupere o banco em uma cópia independente primeiro. Se uma reinstalação falhar, o marcador `installation_reset.json` impede a partida normal; corrija o erro e execute novamente a reinstalação. Não apague o marcador para contornar a proteção.

| Comando | Uso |
|---|---|
| `py -3 pcm_install.py status` | Ver configuração ativa, banco padrão, históricos e marcador |
| `py -3 pcm_install.py reinstalar --confirmar --iniciar` | Reinstalação limpa de infraestrutura mantendo dados |
| `py -3 pcm_install.py recuperar --confirmar --config "caminho.json" --iniciar` | Recuperar configuração específica |
| `py -3 pcm_install.py desinstalar --confirmar` | Arquivar configuração, desativar tarefa e impedir partida automática; manter dados |
| `py -3 pcm_install.py renovar-certificado` | Renovar certificado de teste gerenciado pelo PCM, com servidor parado |
| `py -3 pcm_install.py configurar-rede --ip 192.168.3.63 --iniciar` | Alterar rede Direct, usando IP local real |

Desinstalar é uma remoção lógica da instalação, não exclusão física dos executáveis ou do banco. Para descartar definitivamente configurações antigas, após conferir backups e validar a nova instalação, remova apenas os JSON arquivados que não deseja manter (inclusive os de versões antigas em outras pastas do projeto). Preserve snapshots SQLite, chaves atualmente configuradas, logs sujeitos à retenção e dados. Não remova chaves ou certificados corporativos. Revise a confiança dos certificados antigos nos clientes com a TI. A primeira migração para a V7.24.2 utiliza a configuração ativa. Após uma atualização gerenciada, os iniciadores compatíveis redirecionam para a versão ativa registrada localmente.

## 10. Central de atualizações — V7.24.2

A primeira instalação da V7.24.2 é manual (não tente instalar este ZIP pelo antigo Preparar atualização). Encerre a V7.24.1, confirme o backup, extraia a V7.24.2 em nova pasta e inicie PCM_Server.exe. Se a inicialização Windows estava habilitada, recadastre-a nessa pasta com `py -3 pcm_install.py ativar-inicio`. Nunca inicie as duas versões simultaneamente.

### Instalar uma versão futura

1. Obtenha o ZIP, a assinatura Ed25519 e o SHA-256 aprovado de uma fonte independente. O hash verifica integridade, não autoria; instale apenas código confiável.
2. No painel PCM_Server, abra **Central de atualizações → Selecionar e validar ZIP**. Informe o hash e selecione a assinatura.
3. Revise o relatório com versões, esquema e arquivos adicionados, removidos e modificados. Homologue antes de instalar em produção.
4. Na janela de manutenção, clique em **Instalar pacote validado** e confirme. O PCM encerra o serviço de forma cooperativa, cria backup local consistente, inicia a versão nova e consulta healthz, página, JavaScript e sessão anônima (quando a política de rede permite).
5. Confira o login, o planejamento, a Curva S, os apontamentos e a integração IIS/OneDrive. A verificação automática é de disponibilidade, não uma homologação funcional completa.

As versões preparadas ficam em `%LOCALAPPDATA%\PCM-Maity\atualizacoes\pacote-...\validado\curva-s`. O arquivo `ativa.json` indica a versão ativa. O executável original V7.24.2 e os posteriores compatíveis redirecionam para essa versão, mantendo o caminho do Agendador de Tarefas. **Não exclua o iniciador utilizado pelo Agendador nem a pasta da versão ativa.** Para reinstalar somente a infraestrutura, utilize Gerenciar instalação; para trocar código, utilize a Central. Não use app.py, iniciadores anteriores à V7.24.2 ou serviços externos para iniciar outro processo com o banco operacional durante a troca. O IIS continua apontando ao mesmo backend/porta, sem alteração do site ou do certificado; valide a URL pública separadamente.

### Comandos

```powershell
py -3 pcm_install.py preparar-atualizacao --zip "C:\Downloads\PCM-nova.zip" --sha256 "HASH_APROVADO_DE_64_CARACTERES" --assinatura "C:\Downloads\PCM-nova.zip.sig"
py -3 pcm_install.py instalar-atualizacao --relatorio "CAMINHO_DO_RELATORIO.json" --confirmar
py -3 pcm_install.py status-atualizacao
py -3 pcm_install.py recuperar-atualizacao --confirmar
```

A Central aceita apenas versões superiores com `release.json`, `update_protocol: 1` e esquema SQLite idêntico. O ZIP não pode conter banco, chave privada, certificados ou configuração ativa. São permitidos apenas o diretório dados vazio e seu LEIA-ME.txt. Não há migração automática de esquema. Se o pacote preparado mudar, prepare novamente.

### Falhas e rollback

Se a nova versão não subir, o PCM solicita seu encerramento e seleciona o código anterior; se ele estava em execução antes da atualização, tenta reiniciá-lo. O banco nunca é sobrescrito com backup automaticamente, evitando perda de apontamentos. O backup pré-atualização permanece disponível para recuperação manual em cópia. O rollback é de código, não de alterações de dados, e pode falhar se o servidor não encerrar ou houver incompatibilidade lógica. Se houver falha no rollback ou interrupção do computador durante a troca, a partida normal fica bloqueada pelo `pendente.json`. Abra a Central e escolha **Recuperar atualização interrompida**, ou use o comando acima. Consulte `atualizacao.log` e a pasta `historico`. Não exclua manualmente o marcador.

Os pacotes e relatórios ficam preservados para auditoria. A V8 oferece prévia e limpeza explícita de versões antigas (seção 11). Acompanhe o espaço local. Não exclua a versão ativa, o caminho do iniciador/agendamento ou uma versão necessária à recuperação. Os testes da V7.24.2 foram executados em Linux, incluindo troca real de supervisor HTTP local; a interface gráfica e a operação no Windows/IIS real precisam ser homologadas.


## 11. V8.0.0 — consolidação técnica e ferramentas de homologação

**A versão é candidata à homologação, não uma certificação de produção.** Esquema SQLite 12 e protocolo de atualização 1 preservados. O motor, a baseline, a Curva S oficial e a interface web existente não foram reescritos. Instale em uma cópia de homologação primeiro; use a Central da V7.24.2 para atualizar após aprovação. Se a Central estiver ativa, ela usa o caminho registrado em `ativa.json`, e não necessariamente a pasta aberta. Não exclua o iniciador cadastrado.

### Iniciadores e instância

Use somente `PCM_Server.exe` ou `py -3 pcm_install.py`. Os antigos CMD e `iniciar.py` redirecionam ao gerenciador. `PCM_Rede_Local.exe` foi removido do pacote novo; `Iniciar_Homologacao_PCM.exe` continua separado. O módulo `Configurar_PCM_OneDrive.py` é dependência interna, não um segundo instalador. Não use `app.py serve` diretamente com o banco operacional. O supervisor oficial aplica trava por conta Windows e por banco local; isso não impede instâncias iniciadas por outros usuários, outros computadores ou versões antigas.

```powershell
py -3 pcm_install.py instancia
```

Mostra caminho do código ativo, base, réplica, TLS, estado e último PID/heartbeat quando disponíveis. O estado antigo não comprova que o processo está ativo; confira `running`. Para mudança de pasta após atualização gerenciada, preserve o iniciador estável e consulte o caminho registrado; reinstalar infraestrutura não é o mesmo que trocar código.

### Política de certificados

Pare o servidor. Em Gerenciar instalação → Política TLS, defina validade entre 2 e 365 dias, antecedência inferior à validade e intervalo entre 60 e 86400 segundos. Ou execute:

```powershell
py -3 pcm_install.py politica-tls
py -3 pcm_install.py politica-tls --validade 180 --antecedencia 15 --intervalo 3600 --confirmar
py -3 pcm_install.py renovar-certificado
```

O prazo novo vale para o próximo certificado; renovação manual gera um novo par. Certificados importados e IIS permanecem com a TI. A renovação automática não instala confiança nos clientes. Alertas de 30/15/7/1 dias continuam independentes da antecedência configurada. Preserve o certificado anterior até validar a confiança e o acesso.

### Diagnóstico do banco, recuperação e migração em cópia

```powershell
py -3 pcm_install.py integridade
py -3 pcm_install.py integridade --banco "D:\Backups\copia.sqlite3"
py -3 pcm_install.py verificar-restauracao --banco "D:\Backups\copia.sqlite3" --destino "C:\PCM-Homologacao\restaurada.sqlite3"
py -3 pcm_install.py migrar-copia --banco "D:\Bases\legado.sqlite3" --destino "C:\PCM-Homologacao\migrada.sqlite3"
```

O diagnóstico lê integridade SQLite, referências estrangeiras, identidade, contagens e hashes das versões de planejamento sem alterar a base. A migração utiliza somente migrações conhecidas pelo Store para esquemas até 12, gera identidade independente e encerra sessões na cópia. Exige destino novo, local e servidor de origem parado. Não promove a cópia automaticamente; valide cadastros, planos, permissões e dados em homologação. Esquema futuro requer migração específica; não force o PRAGMA user_version. Backup nunca deve substituir automaticamente a base ativa.

### Auditoria do motor e Curva S

```powershell
py -3 pcm_install.py auditar-planejamento --corte 2026-11-26
py -3 pcm_install.py auditar-planejamento --benchmark --corte 2026-11-26
```

O resultado JSON apresenta ID da baseline selecionada pelas regras atuais, relações entre versões, avanço auditado oficial, SPI físico (realizado/planejado até o corte quando o planejado é maior que zero), estimativa linear separada por dias úteis, feriados, peso não distribuído se não houver dia útil, observações de entrada, esperas, alertas e verificação independente de pesos/slots e sobreposição nominal. O benchmark recalcula com os cadastros vigentes, mede tempo, quantidade de tarefas, diferenças de datas e erros, sem aprovar nem gravar um plano. Não é uma reprodução exata de todo replanejamento histórico; divergências exigem investigação. A estimativa linear é analítica e não substitui a curva oficial auditada. Use relatório local protegido: contém dados operacionais e nomes de executantes. Para exportar pelo PowerShell, acrescente `| Out-File -Encoding utf8 relatorio.json`.

### Retenção de versões e autenticação de pacotes

```powershell
py -3 pcm_install.py limpar-versoes
py -3 pcm_install.py limpar-versoes --confirmar
```

A primeira chamada apenas lista. A segunda exclui somente pacotes antigos instalados com sucesso dentro da pasta gerenciada, preservando a versão ativa, as duas referências anteriores mais recentes, o iniciador atual, os pacotes ainda não aprovados, backups e histórico. Verifique caminhos de tarefas agendadas e atalhos antes de confirmar. A limpeza é bloqueada durante atualização pendente. Não é uma rotina agendada.

A partir da V13.1.3, a Central exige assinatura Ed25519 além do SHA-256 aprovado independentemente. A TI deve colocar a chave pública Ed25519 confiável em `%LOCALAPPDATA%\PCM-Maity\config\release-signing-public.pem` (fora do ZIP e protegida por ACL). O fornecedor assina os 32 bytes binários do SHA-256 do ZIP, não a string hexadecimal; assinatura binária de 64 bytes. Após instalar a chave, os próximos pacotes sem assinatura ou com assinatura incorreta são rejeitados. A Central guarda o ZIP assinado e confere os arquivos na ativação. Use `--assinatura caminho.sig` com `preparar-atualizacao`, ou selecione o arquivo solicitado na interface. Esta entrega não possui assinatura corporativa ou chave de confiança provisionada. SHA-256 sozinho não comprova autoria. A atualização inicial pela Central antiga não oferece essa verificação adicional.

### Continuidade, Windows e critérios de aceitação

A inicialização após login e o supervisor permanecem disponíveis. Para serviço antes do login, utilize conta de serviço autorizada e wrapper Windows aprovado, com diretório local e permissões explícitas. Valide execução sob essa conta, desligamento gracioso, recuperação de falhas, DNS, IIS, TLS, firewall, sincronização real e backup externo. Não registre serviço de produção sem testar. O pacote não instala serviço Windows nativo, AD, MFA, confiança corporativa ou certificado CA. Não contém credenciais reais. Preserve logs e não contorne o monitoramento corporativo.

**Pendências de homologação:** carga real de apontamentos simultâneos, benchmark com a base operacional, regras combinadas do motor, rastreabilidade de todas as telas em relação à baseline, migração futura, autenticação corporativa, modularização abrangente de frontend/API e validação visual/Windows. O pacote acrescenta ferramentas para medir esses pontos; não declara que todos foram solucionados. Não altere as regras de negócio nem reescreva o motor antes de comparar o resultado com a referência aprovada.


## V8.0.1 — Diagnóstico
Abra PCM_Diagnostico.exe ou Diagnóstico de rede no painel. Exporte o relatório; no navegador, use Testar arquivos na tela de erro. Nenhum teste altera políticas, certificados ou o banco. Consulte o manual HTML para instruções completas.


## V8.0.2 — Pacote consolidado e encerramento independente

Todos os executáveis acompanham este ZIP. Não é necessário extrair complementos.

- **PCM_Server.exe:** gerenciar e iniciar a instalação.
- **PCM_Diagnostico.exe:** diagnosticar rede, TLS e arquivos da aplicação, mesmo quando o painel não abre.
- **PCM_Parar.exe:** solicitar encerramento controlado do servidor, conferir a liberação da porta e criar backup local verificado.

No computador servidor, entre na mesma conta Windows da instalação e abra PCM_Parar.exe. Clique em **Parar servidor e fazer backup**, confirme a desconexão dos usuários e aguarde a conclusão. A ferramenta não força processos, não altera tarefas agendadas nem políticas corporativas. Se uma atualização estiver pendente, a configuração estiver ausente, o servidor não responder ou a porta não estiver livre, consulte o relatório e resolva a situação administrativamente. No IIS, apenas o backend Python é parado. A réplica registrada no OneDrive não comprova upload na nuvem.

Para permanecer desligado após reinício, desative a inicialização Windows pelo painel. Não reabra PCM_Server.exe até desejar iniciar. Preserve o banco e a configuração local. A Central aceita o ZIP consolidado como versão superior à V8.0.1, mediante SHA-256 aprovado e eventual assinatura exigida pela política local. Este pacote não inclui assinatura corporativa. O esquema continua 12. Os executáveis Windows precisam de homologação nativa. Consulte docs/resultados/RESULTADOS_TESTES_V8.0.2.txt.

## V8.0.3 — Diagnóstico móvel

No servidor, atualize para V8.0.3 e reinicie o PCM. Execute PCM_Diagnostico.exe na instalação atual, selecione **Diagnóstico móvel / Android**, informe o IPv4 do Android e, opcionalmente, o prefixo de rede e IPv4 do notebook. Clique em Iniciar observação (90s). No Android conectado ao Wi-Fi autorizado, abra o endereço /healthz indicado e depois a página inicial. Aguarde e exporte o relatório. Se a janela de observação já tiver terminado, Atualizar consulta novamente o histórico desde o início.

Interpretação: TCP ausente = nenhuma conexão observada desse IP (não comprova bloqueio; pode haver NAT, IP incorreto, servidor parado ou histórico incompleto). TCP presente com TLS falho = investigar negociação TLS, não necessariamente certificado. TLS concluído sem HTTP = investigar cliente e caminho de retorno. Resposta HTTP = requisição processada, não comprova que o navegador recebeu a resposta. HTTP 403 com evento de política = conferir redes autorizadas. A página /healthz não aplica a lista CIDR, portanto também teste a página inicial. Em IIS, o backend não vê a negociação TLS externa; consultar logs do IIS e firewall autorizado.

São registrados somente horário, IP, tipo de evento e status HTTP, em logs rotativos locais (256 KiB por arquivo, três cópias anteriores). Não há captura de pacotes, senhas ou conteúdo. O relatório filtra o IP informado. A leitura opcional do log padrão do firewall Windows não altera regras, exige acesso ao arquivo e não substitui a inspeção autorizada da infraestrutura. O servidor HTTP de produção não foi habilitado: Direct mantém HTTPS e IIS usa HTTP apenas no backend local. Para comparar HTTP e HTTPS, solicitar teste isolado autorizado, sem dados ou credenciais, controlando IP e porta; comparar dois sites diferentes não prova bloqueio do protocolo.

Validação: 4 testes novos de conectividade móvel, 3 de diagnóstico HTTPS, 7 de servidor corporativo e 8 execuções de segurança (22 execuções aprovadas, incluindo testes herdados). Ambiente Linux; Windows, Android e IIS reais não homologados. Não foi testada a rede corporativa. Esquema SQLite 12 preservado.


## V8.0.4 — Hospedagem e backups

As instruções abaixo prevalecem sobre a escolha automática de OneDrive das versões anteriores. Novas instalações e reinstalações usam `%LOCALAPPDATA%\PCM-Maity\replicas` como padrão. Instalações existentes mantêm o destino salvo. Pare o servidor e use **Destino dos backups** para selecionar local, outro disco ou OneDrive autorizado. Não são movidos nem excluídos backups antigos. Réplicas a cada 30 minutos, diárias e no encerramento normal.

**Hospedagem / HTTP teste**: Direct HTTPS e IIS usam o assistente; HTTP é um teste de 90 segundos com resposta fixa, restrito ao IPv4 autorizado do cliente, sem acesso ao banco. Informe IP e porta, confirme autorização e abra /healthz no cliente. Para testar na mesma porta, pare previamente o HTTPS. O teste não altera configuração, firewall ou políticas da rede. Encerre o teste antes de reiniciar o HTTPS. IIS requer configuração externa. QR Code e rollback automático de troca de modo não implementados. Homologação Windows/IIS/Android pendente.


## V8.0.5 — Apresentação executiva
Resumo geral e Avanço e prazos dimensionados à altura útil da TV. Conclusão por grupo em grade única adaptativa, com paginação de segurança se necessário. Cálculos preservados.

## V8.0.6 — Personalização local do Modo TV

No Modo TV, use **Personalizar TV** para selecionar as telas permitidas pelo layout global, ordenar por número e definir a exposição de cada tela (5 a 300 segundos por página). As quatro telas executivas podem ser escolhidas individualmente. Salve para aplicar; marque Restaurar padrão global para descartar a personalização. As preferências ficam no navegador e endereço de acesso atuais, não no SQLite; cada televisão pode ter uma configuração diferente. 

**Pausar dados / Retomar dados** controla as consultas automáticas (10 a 300 segundos), independentemente de Pausar/Rolar, que controla a rotação. Atualizar agora solicita nova leitura mesmo quando os dados estão pausados. A barra indica última consulta, próxima consulta, pausa ou falha de comunicação. Consultas continuam quando a rotação está pausada, respeitando os bloqueios de segurança existentes durante edição, diálogos e interações. A rotação automática aguarda consultas pendentes. Nenhuma mudança foi feita no banco ou no modo HTTP. Homologação HTTP: compare `/healthz` no mesmo IP e porta em janelas autorizadas distintas. O teste HTTP existente não expõe a aplicação nem o banco. Homologação funcional HTTP completa requer ambiente de demonstração independente e não está disponível nesta versão.

## V8.0.7 — Histórico da frota e perfis de TV

Em **Operação → Frotas**, abra uma frota. O painel Histórico individual reúne o avanço ponderado pelo backlog das etapas visíveis, encerramentos, impedimentos, datas de início/fim registrados e a trajetória física das visitas válidas (consultada pela API de tempo nos boxes). Registros sem início conhecido aparecem separadamente; não são inventadas datas nem causas de atraso. Os eventos futuros não aparecem como realizados. Os apontamentos pendentes de envio não entram nos registros de eventos. A duração compara a janela aprovada completa com a duração real/decorrida em dias corridos (diferença entre datas, no mesmo dia = zero), e não é o atraso de entrega. A permanência nos boxes continua em dias úteis. A trajetória física é exibida no detalhe operacional; não é um log integral de todas as revisões, que continua disponível conforme permissões na auditoria. O painel respeita o escopo do usuário.

Em **Modo TV → Personalizar TV**, escolha um perfil Executiva, Oficina, Planejamento ou Equipes para preencher a seleção e ordem das telas permitidas. Ajuste os tempos e salve. Informe opcionalmente o nome da TV e ative o alto contraste. A lista executiva oferece Entregas do dia e Compromissos da semana; instalações com preferências locais existentes podem habilitá-las manualmente. Entregas contam a conclusão integral dentro do período; compromissos pendentes são frotas previstas no período sem entrega registrada, e vencidos são os pendentes com prazo em data anterior ao corte. Entregas antecipadas e de outros períodos não são confundidas com o cumprimento da coorte de compromissos. A semana é segunda a domingo.

A barra informa a última consulta bem-sucedida inclusive com a rotação pausada. Após duas vezes o intervalo configurado (mínimo 30 s), sinaliza DADOS DESATUALIZADOS; falhas de consulta e pausa são destacadas. Uma consulta bem-sucedida remove o alerta de desatualização. Preferências e identificação permanecem locais ao navegador; não são cadastro central, inventário de TVs ou controle remoto. Agendamento por turno e destaque das alterações recentes ainda não implementados. Nenhuma alteração de esquema, baseline ou motor.


## V8.0.8 — Testes, desempenho e segurança

Sem alteração de regras de negócio, do motor de cálculo, do esquema do SQLite (continua 12) nem do protocolo da Central de atualizações: o pacote instala sobre a V8.0.7 como qualquer versão nova. Os executáveis são os mesmos da V8.0.7. Resumo das mudanças em `CHANGELOG.md`; resultados dos testes em `docs/resultados/RESULTADOS_TESTES_V8.0.8.txt`.

**Telas mais rápidas de carregar.** As respostas JSON da API a partir de 1 KiB e sem cookie de sessão seguem comprimidas (gzip) para os navegadores que aceitam; o estado completo cai para cerca de 3% do tamanho. Não há nada a configurar. No IIS, o `web.config` do pacote não define compressão nem cabeçalhos e a resposta do PCM passa como está; se a TI acrescentar regras de reescrita de saída, valide com a resposta comprimida. Não foi testado em IIS.

**Cálculo do planejamento em outro processo.** A simulação e a atualização do plano rodam em um processo Python separado, com prioridade baixa, para não disputar o processador com as telas e os apontamentos. Se esse processo não puder iniciar, o PCM calcula dentro do servidor, como na V8.0.7, e registra um aviso. Para desligar o recurso, defina `PCM_PLANNING_PROCESS=0` e reinicie o PCM.

**Cabeçalhos de segurança.** Todas as respostas passam a incluir `Permissions-Policy`, `Cross-Origin-Opener-Policy` e `Cross-Origin-Resource-Policy`, e a política de conteúdo das páginas ganhou `base-uri 'none'` e `form-action 'self'`. O `Strict-Transport-Security` (HSTS) **não** vem ligado: com HTTPS em uso, defina `PCM_HSTS_MAX_AGE` (em segundos; comece com um valor baixo, como 3600) e reinicie. O navegador guarda o HSTS pelo prazo informado e ele não se desfaz com uma reinstalação do PCM.

**Variáveis de ambiente.** Defina-as no ambiente do sistema (ou da conta que executa o PCM) antes de iniciar o servidor; o supervisor repassa o ambiente ao processo do aplicativo. Isso foi conferido no código, não em um Windows real.

| Variável | Efeito | Padrão |
|---|---|---|
| `PCM_PLANNING_PROCESS` | `0`, `off`, `false` ou `no` calcula o planejamento dentro do servidor (como antes) | ligado |
| `PCM_HSTS_MAX_AGE` | segundos de validade do HSTS; só é enviado quando o acesso é por HTTPS | desligado |

**Para quem mantém o código.** A versão vive só em `release.json`; `python tests/run_all.py` roda toda a bateria; `python tools/empacotar_release.py` monta o ZIP da release e recusa o que não está pronto. Veja `docs/TESTES.md` e `docs/RELEASE.md`. A documentação antiga foi reunida em `docs/`; o `README.md` anterior está em `docs/historico/`.

## V10.0.2 — PCM Connect

No PCM Server, abra **Rede e hospedagem > Conectar dispositivos / PCM Connect**. Teste o servidor, copie a URL ou mostre o QR Code, informe o IPv4 do dispositivo e inicie a observação de 90 segundos. No dispositivo, acesse `/mobile-check` na origem configurada e execute os testes. Exporte o relatório local e copie o relatório do navegador para a TI. O teste local não comprova acesso remoto; ausência de registro não prova bloqueio.

A página de diagnóstico não exige login, não expõe dados de manutenção e segue a política de acesso da rede. O teste de arquivos não comprova a execução integral da aplicação ou autenticação. HTTP operacional continua restrito a IPv4 privado autorizado e sem criptografia. Não ignore avisos de certificado.

Para usar portas padrão, configure a hospedagem existente: 80 para HTTP, 443 para HTTPS, desde que disponíveis e autorizadas. Em IIS, o backend permanece local; a TI pode configurar bindings HTTPS e, se desejado, redirecionamento HTTP para HTTPS. Não inicie duas instâncias PCM com o mesmo banco. O modo dual completo, PWA e interface móvel dedicada não fazem parte desta entrega.


### V10.3.0 — Oficina digital

Na Oficina, selecione a camada de análise, escolha a frota presente nos boxes e clique em Localizar. O painel lateral permite consultar fila, atividades, sequência e trajetória física. A trajetória usa o endpoint de tempo nos boxes e exige acesso à operação. Selecione a data: a planta atual destaca somente o box comprovado por visita. Em Administração → Planta, localize uma área e ajuste à grade; salve após conferir sobreposições. Não é cadastro de vagas individuais.

## V10.4.0 — Quatro pilares PCM (RC1)

- Resumo Geral: Central de comando (ação imediata, conferir e oportunidades). Os alertas são consultivos e dependem dos dados visíveis; apontamentos locais ainda pendentes podem aparecer.
- Oficina: abra Tempos registrados por atividade e box. Horas de parada são somas por atividade, não duração líquida de ocupação; atividades simultâneas podem sobrepor-se. HH registradas não equivalem a horas estimadas.
- PCM Mobile: /mobile#actions; selecione um executante para localizar atividades do escopo, sem mudar permissões. O botão abre o formulário existente.
- PCM Server > Backups > Testar recuperação do backup. Selecione cópia independente ou pacote de migração. O ensaio cria e elimina uma cópia temporária, verifica esquema e contagens, não inicia servidor e não altera banco operacional. Violações de referência são informadas como ressalvas. Não substitui homologação funcional.
- Preserve backup recente. Esquema 13 mantido. RC para teste, não produção homologada.


## V10.5.0 — Restauração e consistência

- Ao restaurar, selecione o backup explicitamente. A data do último evento e as contagens internas ajudam a reconhecer cópias antigas; não garantem atualidade. A identidade operacional muda, inclusive o subdiretório de réplicas `pcm-<identidade>`. Guarde a pasta anterior. Envios pendentes da identidade antiga devem ser conferidos e registrados novamente somente se necessários.
- A homologação usa cópia isolada e conta exclusiva. Não altere a instalação de produção para testar.
- Encerramento físico não significa liberação técnica nem entrega à operação. O escopo aprovado vigente é exibido separadamente na Curva S, sem modificar a série consolidada existente.
- Esta versão é candidata à homologação; não inclui o fechamento de todas as pontas soltas.


### V10.5.1 — Restauração com arquivos auxiliares

Encerre o PCM anterior, aguarde a parada e selecione um backup independente no Gerenciador. A restauração tenta finalizar os arquivos WAL/SHM/journal do destino pelo SQLite. Se houver conexão ativa ou falha de integridade, permanece bloqueada. Nunca apague esses arquivos manualmente.


## Programação integrada V11.2

Consulte [guia da integração](docs/historico/notas/INTEGRACAO_V11_2.md), inclusive os limites da simulação e da publicação de cenários com baseline existente.


## V11.2.4 — PCM Server e agenda operacional

No painel local, use Início para iniciar e abrir o PCM, Conexão para IP/porta e certificados, Dados e backups para a base, Atualizações para ZIP ou migração, Diagnóstico para conectividade e Avançado para ações eventuais.

Acesse Cronograma e programação → Agenda semanal da oficina. Ative a agenda independente apenas em homologação primeiro. Após ativação, as novas ordens de rotina são validadas contra as reservas operacionais e não contra as datas da baseline. Não há preenchimento automático da agenda. Adicione uma frota de reforma, escolha um dia útil e valide a janela proposta; as etapas restantes e os recursos são derivados do plano aprovado, preservando seus intervalos relativos, inclusive possíveis esperas. Confirme apenas se a janela fizer sentido. Para alterar ou retirar uma reserva, selecione novamente a mesma frota. A retirada não cancela apontamentos ou reforma.

O cronograma detalhado da reforma permanece em aba própria. A seção Equipamentos em manutenção agora consulta posições e serviços registrados, sem transformar reservas em fatos. Alterações de calendário/recursos pelo cadastro sinalizam a necessidade de revisão das reservas. Não há compactação automática de esperas, reprogramação do saldo de etapas em andamento, ou admissão física integralmente guiada pela agenda nesta versão. A ocupação futura precisa ser confirmada na operação. A ativação não é reversível pela interface nesta RC; use uma base de homologação e preserve o backup anterior.

## V11.2.5 — Inicialização automática com conta Windows

Em **Atualizações → Inicialização com Windows**, com o PCM parado, consulte a tarefa existente, escolha a conta e o gatilho (após login ou ao ligar), configure espera, tentativas e contingência local. Cadastre e teste a partida. A senha é solicitada pelo Windows, não pelo PCM. A tarefa aponta para a instalação autorizada, sem escolher outro banco em outro perfil. Para detalhes de permissões, configuração de backup UNC e homologação, consulte [Inicialização Windows](docs/INICIALIZACAO_WINDOWS.md). Não é serviço nativo nem login automático do Windows. As seções anteriores descrevem versões históricas.


## V11.4.0 RC1
Na Agenda, escolha **Recalcular etapas e equipe** para uma frota ainda não iniciada, ou **Programar lote** (até 10 frotas). Valide a proposta e confirme. Use **Fixar reserva** para impedir deslocamento. Mês e Exportar CSV são recortes da mesma agenda. Em Oficina, consulte Agenda × oficina ao vivo; as vagas registradas não garantem disponibilidade futura. Em Minhas preferências, selecione densidade, tema e favoritos. Na agenda, abra Filtros e escolha Salvar minha visão. Preferências ficam neste navegador e conta; não alteram o layout global.


## V12.6.7 — Retificação de datas e distribuição

Abra a etapa na programação semanal, na operação ou no Gantt. Corrija o início ou fim real e salve. A janela de confirmação apresenta as datas anteriores, as novas datas e o impacto na agenda vigente. Se faltar uma janela viável, consulte as pendências da programação. Um envio offline que exige confirmação volta como item para revisão na fila do aparelho.

Em **Central de Administração → E-mails e relatórios**, cadastre o endereço, a função e a abrangência. Selecione grupos específicos ou autorize a abrangência corporativa. A equipe é opcional e restringe os avisos de alteração. Para a função COA, esses avisos são disparados quando a liberação muda. Assinaturas antigas com grupos vazios aguardam revisão. Confira a prévia do destinatário antes de ativar os envios.

| Relatório | Público | Frequência |
|---|---|---|
| Cobrança de pendências | Encarregado e responsável do grupo | Agenda diária, quando houver pendências |
| Reforma da safra | PCM, gerência e encarregado do grupo | Agenda semanal |
| Programação do turno | Encarregado, líder de box e COA | Hora configurada antes do turno |
| Alteração confirmada | PCM e líderes afetados, com COA quando mudar a liberação | Após a confirmação |
| Confiabilidade | Engenharia e gestão da frota | Agenda semanal |
| Custos da reforma | Controladoria e gerência | Publicação autorizada no fechamento do mês |
| Síntese gerencial | Diretoria e gerências | Publicação autorizada no fechamento do mês |

A senha SMTP é transferida do banco para o perfil da conta que inicia o PCM. No Windows a credencial usa a proteção da conta do serviço. Ao mudar de computador ou de conta, informe a senha novamente. A variável `PCM_SMTP_PASSWORD` tem precedência. As cópias criadas antes da atualização podem conter a credencial anterior, portanto a rotação dessa senha deve acompanhar a migração.

Os indicadores de custos usam a última importação registrada. A competência e a conciliação são verificadas no fechamento pela Controladoria. Dados de produção, tonelagem e outras áreas dependem de fontes homologadas.


### V12.6.15 — Exportação PowerPoint
Em Programação semanal, selecione Exportar PowerPoint. Escolha o período, modelo, conteúdos e se deseja respeitar os filtros. O navegador gera o arquivo editável localmente; não é necessário Office no servidor. O intervalo personalizado aceita até 62 dias. Os valores são reservas de programação e situação registrada na exportação, não HH realizadas.


## V14.3.0 — Qualidade e pré-produção

Consultar [escopo, critérios, validações e roteiro de aceite](docs/V14.3.0-QUALIDADE.md). O painel semanal de desvio é uma reconstrução pela apropriação atual da Curva S; não equivale a uma fotografia congelada de cada semana. A comparação de capacidade usa HH úteis de escala e reserva, não horas efetivas trabalhadas.

Quando a entrada está bloqueada, o painel permite conferir a liberação da etapa, a vaga e a equipe. O encarregado com restrição de grupo recebe a orientação dentro de seu escopo. A justificativa de entrada excepcional continua disponível somente com permissão de aprovação. Bloqueios de jornada, habilitação, impedimento, precedência e confirmação física têm códigos próprios no retorno do servidor.
