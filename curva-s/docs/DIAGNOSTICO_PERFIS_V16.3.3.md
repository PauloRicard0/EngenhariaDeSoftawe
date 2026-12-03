# Diagnóstico dos perfis e dos bloqueios operacionais — V16.3.3

**Data da análise: 2 de dezembro de 2026.**

O projeto tem controles necessários para proteger a programação, os apontamentos e a ocupação física. Também tem ações operacionais que dependem de uma tela específica ou de uma permissão ampla demais. Essas combinações fazem o usuário procurar o Administrador mesmo quando sua responsabilidade na oficina poderia justificar uma autorização mais específica.

Esta análise foi feita no código e em bases temporárias de teste. Ela descreve as regras do projeto; não presume quais permissões estão gravadas na conta de uma pessoa da instalação real.

## 1. Como as permissões funcionam hoje

Há quatro verificações diferentes: **perfil**, **operações concedidas**, **telas liberadas** e, quando aplicável, **frotas permitidas**. Ter acesso à tela não concede automaticamente a operação. Ter a operação também pode ser insuficiente se a rota exigir outra tela.

| Perfil | Operações padrão | Opções relevantes no cadastro de usuário | Escopo por frota, grupo ou classe |
|---|---|---|---|
| Administrador | Cadastros, programação, aprovação, apontamentos, financeiro e usuários | Pode administrar as permissões. A permissão de aprovação existente mantém sua capacidade de autorizar entrada excepcional. | Não usa o escopo restrito desses perfis operacionais. |
| Planejador | Cadastros e programação | Pode receber apontamentos. A interface não disponibiliza a aprovação geral. | Não usa o escopo restrito desses perfis operacionais. |
| Encarregado | Apontamentos e posições | Operação das frotas permitidas, conforme telas liberadas. | Sim. |
| Gestor | Consulta | Pode receber apontamentos e posições. Na V16.3.3, pode receber também **Autorizar entrada excepcional**, por decisão explícita do Administrador. | Sim, inclusive para a nova autorização de entrada. |
| TV | Consulta | Não recebe operações de edição ou aprovação. | A exibição continua sujeita às telas e demais regras da conta. |

As escolhas já gravadas em contas existentes continuam relevantes. Esta tabela descreve os padrões e as opções oferecidas pela interface, sem promover usuários automaticamente.

**Fontes:** [storage.py](../storage.py), `PERMISSIONS`, `GRANTS` e `account_data`; [access.py](../access.py), `ROLE_PAGES`, `account_access` e `authorize`; [static/app.js](../static/app.js), `editUser` e `syncScopeForm`; [scope.py](../scope.py), `Limits.require`.

## 2. Sete pontos de atrito que permanecem como recomendações

### 2.1. Entrar na reforma e sair da reforma exigem acessos diferentes

**Regra atual:** uma entrada em box pode ser registrada a partir das telas operacionais. A retirada física de uma reforma exige acesso à tela **Oficina**, além da permissão de apontamento. Na manutenção corretiva/preventiva, a saída já é aceita a partir das telas operacionais.

**Efeito:** um Encarregado ou Gestor com acesso somente a Frotas pode confirmar entrada, iniciar e pausar uma reforma, mas não consegue confirmar a retirada para liberar a vaga. Isso acontece mesmo quando a pausa e a saída física seriam válidas.

**Avaliação:** exigir confirmação física, versão da posição e ausência de outros serviços ativos é necessário. Exigir uma tela específica para a saída, enquanto a entrada é permitida em outras telas, é um bloqueio de navegação que merece revisão.

**Recomendação:** aplicar uma autorização consistente às movimentações, disponível nas telas operacionais permitidas. Manter o escopo da frota, a confirmação de saída e a proteção contra retirar um equipamento com serviço paralelo ainda ativo.

**Onde:** [access.py](../access.py), `ROUTE_PAGES` e `authorize` para `/api/location`; [static/physical-actions.js](../static/physical-actions.js), `withdrawalState`; [static/app.js](../static/app.js), `canRegisterExit`.

### 2.2. Retomar uma reserva de reforma depende do Planejador

**Regra atual:** uma retomada simples da etapa exige apontamento. Quando a reforma foi suspensa na agenda ou tem saldo reservado para retorno, o caminho `agenda_resume` exige **programação e apontamento**. A retomada de uma corretiva/preventiva exige apontamento, sujeito às verificações operacionais.

**Efeito:** um Gestor ou Encarregado consegue pausar, mas pode ficar impedido de retomar uma reforma cuja reserva já esteja pronta. Na interface de usuários, esses perfis não recebem a permissão de programação.

**Avaliação:** alterar datas, equipe, reserva fixada ou programação de várias etapas deve continuar controlado. Confirmar a execução de uma reserva válida é uma responsabilidade operacional diferente de reconstruir essa reserva.

**Recomendação:** permitir a confirmação de uma reserva ainda válida a quem tem a autorização operacional correspondente. Quando o retorno exigir novo cálculo ou alterações na programação, apresentar o impacto e encaminhar a ação ao responsável por programar.

**Onde:** [static/app.js](../static/app.js), `runStageQuick`; [operational_agenda.py](../operational_agenda.py), `handle`; [agenda_lifecycle.py](../agenda_lifecycle.py), `resume`; comparação com [routine_lifecycle.py](../routine_lifecycle.py), `change`.

### 2.3. Reabrir uma etapa de rotina fica escondido sem acesso à Programação

**Regra atual:** a interface mostra **Reabrir etapa** somente quando o usuário tem apontamento e acesso à Programação semanal. O servidor permite a operação nas telas operacionais e verifica apontamento, motivo e dependências posteriores.

**Efeito:** um usuário autorizado no servidor pode não encontrar a ação ao trabalhar somente pela tela Frotas.

**Avaliação:** esta é uma restrição adicional da interface, sem equivalência na regra de operação do servidor.

**Recomendação:** oferecer a ação nos pontos operacionais em que ela já é autorizada. Preservar a justificativa, o avanço anterior, o histórico e o bloqueio quando uma sucessora já começou.

**Onde:** [static/app.js](../static/app.js), `openMaintenance`; [routine_maintenance.py](../routine_maintenance.py), ação `reopen`; [access.py](../access.py), autorização de operações de rotina.

### 2.4. A aprovação do planejamento também controla exceções técnicas

**Regra atual:** proteger ou liberar a avaliação de dependências, autorizar antecipação e registrar independência técnica para execução paralela dependem de `approve`. Essa é a mesma permissão apresentada como aprovação do planejamento.

**Efeito:** a autoridade para uma avaliação técnica de oficina fica vinculada à aprovação geral, que a interface concentra no Administrador. Um Gestor não recebe essas atribuições apenas por ser responsável pelo grupo.

**Avaliação:** a necessidade de avaliação técnica e justificativa é adequada. O agrupamento com aprovação geral dificulta delegar somente a responsabilidade necessária.

**Recomendação:** estudar uma autorização específica para exceções técnicas, concedida por usuário e limitada às frotas permitidas. Ela deve preservar o controle por predecessora, a proteção de vínculos obrigatórios e todas as verificações de box e equipe. **Autorizar entrada excepcional não concede essa autorização técnica.**

**Onde:** [app.py](../app.py), `_write_actual` no ramo `exception_action`; [static/app.js](../static/app.js), `exceptionFields` e `bindExceptionEditor`; [precedence_exception.py](../precedence_exception.py).

### 2.5. Corrigir uma O.S. válida já executada depende da aprovação geral

**Regra atual:** substituir uma O.S. válida vinculada a trabalho iniciado exige apontamento e aprovação. Regularizar uma O.S. histórica ausente ou inválida já pode ser feito com apontamento e justificativa.

**Efeito:** um erro de digitação em uma O.S. válida pode exigir intervenção do Administrador, mesmo quando o Gestor tem competência para revisar o vínculo da sua frota.

**Avaliação:** uma O.S. pode afetar custos e indicadores; a correção precisa continuar explícita e auditável. A permissão de aprovar todo o planejamento é mais ampla que essa responsabilidade.

**Recomendação:** considerar uma permissão específica para corrigir O.S. executada, mantendo a prévia de impacto, a confirmação da O.S. anterior, o motivo e o histórico. Os impedimentos por lançamentos financeiros pendentes de conciliação continuam necessários.

**Onde:** [operational_integrity.py](../operational_integrity.py), `order_change` e `correct_order`; [app.py](../app.py), `_write_actual` no ramo `correct_os`; [order_review.py](../order_review.py), `preview` e `verify_impact`; [static/app.js](../static/app.js), `actualEditorFields`.

### 2.6. Revisar uma sobreposição histórica depende da aprovação geral

**Regra atual:** registrar ou corrigir histórico sem conflito pode ser feito com apontamento, intenção explícita e justificativa. Quando há sobreposição de intervalos, a confirmação exige `approve` e uma prévia atualizada dos conflitos.

**Efeito:** quem aponta pode corrigir um horário simples, mas precisa de aprovação para confirmar uma sobreposição que pode resultar de registros consolidados, pausas ou dados legados.

**Avaliação:** revisar sobreposições é necessário. O ponto a melhorar é delegar essa revisão sem conceder poderes sobre todo o planejamento e explicar claramente por que apenas aquela correção exige outra autorização.

**Recomendação:** estudar a permissão **Revisar conflitos de histórico**, mantendo o detalhamento dos intervalos, o motivo, a verificação de que a prévia não mudou e a proteção das informações de frotas fora do escopo.

**Onde:** [historical_execution.py](../historical_execution.py), `evaluate`; [static/app.js](../static/app.js), chamadas a `withHistoricalReview`.

### 2.7. Retirar da fila, cancelar reserva e reprogramar estão agrupados

**Regra atual:** retirar ou suspender uma reserva de reforma passa pela autorização de programação; a suspensão também exige apontamento quando interrompe execução. Na rotina, cancelar ordem, cancelar etapa e sucessoras ou reprogramar exige `plan`.

**Efeito:** Gestor e Encarregado com apontamento podem registrar a situação real, mas dependem de quem programa para retirar a reserva da fila. Isso explica parte da dificuldade de encontrar uma ação operacional de “retirar da fila”.

**Avaliação:** cancelar ou mover compromissos altera a capacidade futura e precisa de controle. Suspender temporariamente a demanda, mantendo serviço e histórico, pode justificar uma autorização mais específica.

**Recomendação:** separar conceitualmente **suspender atendimento**, **retirar reserva** e **reprogramar**. Uma eventual delegação deve exigir motivo, preservar o serviço e a baseline e tratar a saída física em separado. A retirada da programação não deve liberar a vaga enquanto o equipamento continuar no box.

**Onde:** [operational_agenda.py](../operational_agenda.py), `handle`; [agenda_lifecycle.py](../agenda_lifecycle.py), `withdraw`; [routine_maintenance.py](../routine_maintenance.py), ações `save` e `cancel`; [routine_lifecycle.py](../routine_lifecycle.py), `change`; [static/app.js](../static/app.js), `openMaintenance`.

## 3. Alterações efetivamente incluídas nesta versão

### Autorização específica de entrada — aprovada pelo usuário

A nova permissão **Autorizar entrada excepcional** (`entry_approve`) pode ser concedida pelo Administrador a um Gestor, junto com **Registrar apontamentos e posições**. Ela começa desativada e não é aplicada automaticamente às contas existentes.

Ela permite registrar uma entrada física excepcional com justificativa. Não inicia a execução, não reserva uma equipe inexistente, não autoriza antecipação técnica, não corrige uma O.S. executada e não concede aprovação do planejamento. Capacidade física, compatibilidade do box, consistência da posição e escopo da frota continuam verificados.

As correções da entrada normal também passam a considerar a etapa escolhida e os executantes selecionados no apontamento. Um histórico de preparação sem box não consome a primeira entrada física da reforma. A baseline continua preservada.

### TV pareada — correção de uma inconsistência existente

A auditoria encontrou um problema concreto: o pareamento verificava o nome do perfil Gestor, mas não verificava se aquela conta tinha permissões de operação. Uma sessão de dispositivo podia, assim, herdar direitos de uma conta de Gestor autorizada a apontar.

A correção exige uma conta sem permissões de operação para emitir e resgatar o código de pareamento. Sessões antigas de dispositivos também passam a receber somente consulta, mesmo se a conta ganhar operações posteriormente. A sessão pessoal do mesmo usuário continua sujeita às permissões normalmente concedidas.

As leituras de painéis e relatórios, inclusive as consultas que usam POST, e a saída da sessão continuam disponíveis. O cadastro de TV deve usar uma conta de consulta; o Gestor que aponta ou autoriza entra pela sua sessão pessoal.

**Onde:** [account_lifecycle.py](../account_lifecycle.py), `new_pairing` e `redeem_pairing`; [storage.py](../storage.py), `session_user`; [access.py](../access.py), `DEVICE_READ_POST` e `authorize`.

## 4. Verificações específicas

Foram executados **14 testes HTTP do fluxo de entrada** e **5 testes de TV e permissões**, todos aprovados, além dos 11 testes existentes de contas usados nesta verificação dirigida. Os casos incluem:

- entrada após preparação sem box, com baseline futura preservada;
- reserva da etapa escolhida e da equipe real, sem substituição silenciosa;
- recusa sem gravação parcial por dependência, ocupação, posição desatualizada ou falta de confirmação;
- Gestor com apontamento operando somente nas frotas permitidas;
- autorização específica registrando somente presença física, inclusive quando a equipe ainda não foi definida;
- autorização de entrada sem liberar a execução de uma etapa com predecessora pendente;
- TV antiga permanecendo somente leitura após mudança de permissões da conta;
- sessão pessoal do Gestor mantendo suas operações e TV mantendo as consultas.

**Arquivos de teste:** [test_entry_workflow_http.py](../tests/test_entry_workflow_http.py), [test_device_readonly.py](../tests/test_device_readonly.py) e [test_v126_accounts.py](../tests/test_v126_accounts.py).

Os sete pontos da seção 2 são recomendações para uma próxima revisão de responsabilidades. Esta entrega não amplia essas outras permissões nem remove funcionalidades.
