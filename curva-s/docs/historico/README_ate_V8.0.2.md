> **Documento histórico.** Este arquivo foi o `README.md` do projeto até a V8.0.7 e está aqui sem alterações de conteúdo. Na V8.0.8 os documentos foram reorganizados: os arquivos que ele cita (`RESULTADOS_TESTES_*`, `SEGURANCA_E_MONITORAMENTO_*`, `CORPORATE_SERVER_*`, `MANUAL_PCM_V7.23.5.*`) agora estão em `docs/` — o mapa completo está em `docs/README.md` — e os links relativos abaixo valem a partir da raiz do projeto, não desta pasta.

> **V8.0.2 — pacote consolidado, pré-homologação.** Leia `MANUAL_GERAL_PCM.html` e `RESULTADOS_TESTES_V8.0.2.txt`. Inclui PCM_Server.exe, PCM_Diagnostico.exe e PCM_Parar.exe.

> **V8.0.0 — pré-homologação.** Leia primeiro `MANUAL_GERAL_PCM.html` (seção 11) e `RESULTADOS_TESTES_V8.0.0.txt`. O restante deste README é histórico de versões.

# PCM - Planejamento e Controle da Manutenção

Oficina Agrícola - Maity · Reforma Safra 26/27 · V7.21.3 · Resumo Geral simplificado

Em **Curva S → Fila por box**, cada frota liberada mostra a posição de entrada e a duração da espera. A cor muda na metade do prazo de fila alta e ao atingir esse prazo, definido em **Metas e tolerâncias**. Frotas pendentes de liberação mostram o motivo. Na planta 3D, a identificação do box inclui a quantidade de frotas liberadas em fila. Selecione o box para consultar a sequência e o motivo da espera. A TV destaca a maior espera com origem conhecida. Na TV, o painel apresenta a quantidade de equipamentos e a espera média atual por box e na oficina. Na Curva S acumulada, os percentuais aparecem sobre as linhas na data de hoje e acompanham o período consultado.

Ao atualizar o planejamento atual, o cenário usa os dias úteis, feriados, turnos, passo de cálculo e deslocamento entre boxes do calendário cadastrado. Uma alteração apenas no calendário já permite recalcular a mesma sequência.

Na formação de uma equipe, o motor distingue classe principal explícita, atendimento herdado da equipe e apoio. Para prever a liberação do apoio, considera as etapas pendentes ligadas por término para início, inclusive as de outras especialidades. No cenário, a sequência por grupo mostra os intervalos úteis com tentativas de entrada impedidas. A duração apresentada conta uma só vez cada intervalo com restrições simultâneas. O resumo do cálculo informa os segundos no motor e o número de passagens.

## Transferir a configuração

Em **Administração → Cadastros e administração → Importação e manutenção → Transferir configuração**, exporte o arquivo JSON na origem. No destino, escolha o arquivo, use **Analisar pacote**, confira inclusões, alterações e retiradas e confirme **Aplicar configuração**. O pacote leva o estado atual dos cadastros, as atividades do escopo, a árvore de manutenção, a planta e a aparência da oficina, as metas e as prioridades. Usuários, credenciais, e-mails, custos, apontamentos, planos aprovados e histórico pertencem à instalação. A aplicação faz um backup antes de gravar mudanças.

## Prioridade de executantes e espera por recursos

O motor tenta as atividades principais viáveis antes de liberar executantes para apoio. A preparação em andamento permite estimar a próxima entrada e comparar com as horas restantes de apoio na especialidade. O executante que já começou segue as regras de continuidade. Na disputa pela mesma vaga, o motor considera a disponibilidade para a etapa com menor cobertura de mão de obra. A sequência por grupo mostra a entrada no box e o início dessa especialidade.

No resultado do cenário, consulte **Folga das classes até o prazo** e **Espera por capacidade simultânea da equipe**. A folga é uma estimativa de mão de obra baseada nas alocações simuladas. As semanas de destino das frotas sem execução e o critério de prazo são herdados do plano aprovado.

## Cadastro de recursos e plano vigente

Depois de salvar mudanças em boxes, equipes, executantes ou ausências, abra **Planejamento → Sequência por grupo → Atualizar planejamento atual**. A opção fica disponível mesmo quando a ordem das frotas permanece igual. O cenário usa a capacidade e a cobertura atuais. O plano vigente só recebe as novas datas quando você aprova o cenário. O cálculo preserva as etapas concluídas e mantém os responsáveis já vinculados à especialidade na frota.

## Primeira abertura no Windows

1. Extraia todo o ZIP em uma pasta nova com permissão de gravação. Use Python 3.11 ou superior.
2. Abra `Iniciar_Gestao_Oficina.cmd`. O comando equivalente é `py -3 iniciar.py --open-browser`.
3. Crie o primeiro usuário administrador no Prompt. A senha deve ter ao menos 12 caracteres.
4. Entre no [PCM](http://127.0.0.1:8081). Mantenha o Prompt aberto. Para encerrar, pressione **Ctrl+C**.

A primeira abertura cria `dados/oficina.sqlite3` com cadastros, apontamentos e histórico de planejamento vazios. Ao atualizar esta instalação, feche o iniciador e preserve a pasta `dados` com o SQLite existente.

Para instalar na rede interna, a TI pode usar o [guia do piloto com IIS](iis/GUIA_IIS.md). O pacote inclui `Servidor_Oficina.cmd` para iniciar pelo Agendador de Tarefas e `iis/web.config` para configurar o repasse do site HTTPS.

O cadastro de cada usuário define as telas e utilidades disponíveis. Os perfis sugerem uma seleção inicial.

## Integridade de dados

A retirada total exige uma base sem custos, datas prometidas, apontamentos ou trocas. A padronização dos nomes leva a prioridade salva junto ao grupo e mostra conflitos entre prioridades antes de gravar.

Envios offline ficam associados à conta e à base em que foram feitos. Pendências antigas aparecem em **Envios para conferir**. Revise a atividade na base correta antes de lançar novamente. Uma restauração pelo PCM ou uma retirada total inicia uma nova identificação para isolar os envios anteriores.

## Painéis de planejamento e operação

- **Sequência por grupo** oferece **Por prioridade**, com os cartões na ordem configurada, e **Por semana**, com as colunas do cronograma.
- **Fluxo do box** mostra ocupação, etapa de liberação e frotas prontas para entrar em três colunas nas telas largas. O modo TV apresenta a mesma ordem de leitura.
- **Curva S** destaca até três grupos com o maior impacto negativo no desvio do recorte. Abra **Ver frotas** para consultar os equipamentos com impacto negativo no grupo.

## Prioridade dos equipamentos por grupo

Em **Planejamento → Sequência por grupo**, organize os cartões e use **Salvar prioridade do grupo**. A prioridade salva é aplicada às próximas simulações e permanece disponível depois de atualizar os cadastros. Frotas novas entram após as que já têm posição salva. A tela indica frotas novas e frotas que saíram do escopo ou mudaram de grupo.

Os cartões exibem a posição na prioridade e a posição de entrada prevista no box principal. Frotas elegíveis podem começar antes quando outras aguardam janela, predecessoras ou recursos. A tela mostra os motivos que o cálculo observou; nos demais casos, indica que o motivo não foi identificado. A revisão de aprovação compara as duas ordens, as frotas fora do prazo e o término por grupo.

## Atualização visual da operação

- **Fluxo do box** mostra primeiro as frotas que podem entrar. Em cada box, a última etapa e a situação da saída ficam junto à frota ocupante.
- **Frotas** destaca um aviso por cartão, com prioridade para impedimento informado, início vencido e etapas vencidas. Os cartões alinham a próxima etapa e o avanço.
- **Curva S** mostra o desvio junto aos valores e sombreia a diferença entre as curvas acumuladas até o dia de operação.
- **Planta da oficina no Modo TV** usa placas maiores. Uma linha indica o box quando a placa precisa mudar de posição.
- **Manutenções finalizadas** encaixa grupos pequenos lado a lado em telas largas. Os cartões exibem as duas datas e o tempo de atraso, com dias completos para atrasos de 24 h ou mais.

## Fila de manutenção

Em **Oficina 3D → Fluxo do box**, cada box separa frotas que podem entrar, frotas aguardando vaga e frotas aguardando liberação. Toda entrada exige confirmação manual. O quadro usa a ordem de liberação e o início planejado para indicar quem pode entrar. A data de liberação vem da visita planejada no box. Se ela já venceu ou não estiver disponível, o painel informa **Saída a confirmar**. No Modo TV, os cartões destacam a ocupação, a próxima frota e a etapa associada à liberação do box.

## Enquadramento da Oficina no Modo TV

A tela **Planta da oficina** usa um quadro da rotação, com altura reservada para o mapa. Use **Enquadrar boxes** para voltar à vista geral ou **Vista de cima** para conferir a posição dos boxes. Se a cena 3D falhar durante a apresentação, o PCM mostra a planta 2D.

## Vínculos de box na importação

Classes com etapas vinculadas exclusivamente a boxes específicos deixam de determinar o tipo do box associado ao grupo. Vínculos ao gerar o escopo usam o identificador cadastrado mesmo quando maiúsculas e acentos diferem. Para atividades que exigem o box principal do grupo, cadastre um box principal compatível com a classe.

## Ícones e figuras da vinhaça e da área de vivência

O catálogo de equipamentos e classes oferece ícone e formato 3D para Área de vivência, Aplicador de vinhaça Nonino e Tanque de vinhaça. Na edição da planta, selecionar **Área de vivência** como ícone da área também mostra o abrigo 3D quando a posição está livre. Os formatos são esquemáticos, sem escala técnica.

## Manutenções finalizadas

Em **Operação → Manutenções finalizadas**, o **Painel de entregas** agrupa os cartões por grupo de equipamentos e mostra primeiro as entregas mais recentes de cada grupo. Uma frota aparece quando todas as suas etapas ativas têm encerramento real registrado. O término é a data real da última etapa. Use os filtros por grupo, período de término ou busca por frota, equipamento e OS.

Em **Layout e aparência → Modo TV → Telas da apresentação**, marque **Manutenções finalizadas** e salve o layout para incluir o painel na rotação.

## Início planejado nos cartões de frota

O cartão e o detalhe em **Operação → Frotas** mostram o início junto ao grupo e ao setor da etapa em destaque. O indicador também aparece nos cartões do **Modo TV**. Até o início real, ele mostra a data aprovada e quantos dias corridos faltam ou quanto o início atrasou. Após o primeiro apontamento de início, destaca a data real e conserva a previsão como referência.

## Manutenção de cadastros na V7.8.3

Em **Cadastros e administração → Importação e manutenção**, marque as partes do Excel que deseja importar e clique em **Analisar seleção**. É possível carregar equipes e executantes juntos ou em cargas distintas. Executantes precisam de uma equipe habitual cadastrada. A importação de frotas usa o grupo da classe no cadastro ou da aba PLANEJAMENTO quando ela também estiver selecionada.

Para retirar por partes, marque os tipos de cadastro e clique em **Revisar retirada**. A revisão mostra as quantidades e os vínculos que impedem a operação. O sistema cria uma cópia do banco antes de gravar. Frotas e atividades retiradas por partes são arquivadas. A opção **Retirar todos os cadastros** mantém o fluxo separado para reiniciar a base.

## Planejamento na V7.8.2

- Em **Planejamento**, escolha **Prioridade da Borracharia → Liberar boxes e concluir frotas** para simular essa ordem de despacho. A continuidade do executante e os limites do box continuam valendo. O cenário precisa de aprovação para entrar no plano oficial.
- Use **Validar dados** para verificar déficit de horas nas equipes com etapas de cobertura exclusiva. A conta desconta feriados, ausências e folgas cadastradas.
- No quadro **Sequência por grupo**, abra a indicação de box sem vaga para ver as frotas ocupantes, a última etapa no box e a liberação prevista. O resultado da simulação compara os prazos por grupo com o plano aprovado.

## Navegação

A barra superior reúne **Painéis**, **Operação**, **Planejamento** e **Administração**. A faixa seguinte mostra as abas do módulo aberto. Em telas estreitas, use o botão de menu.

- **Painéis** reúne Curva S, Gantt, Oficina 3D e **Painel de custos**.
- **Administração → Custos e materiais** tem três partes: **Lançamentos**, **Custo planejado** e **Importar planilha** (V6.9.9). É ali que se cadastra o custo planejado e se importa a planilha de custos realizados; o Painel de custos só analisa.
- **Operação** reúne Frotas (antes *Ações e pendências*) e Cronograma. O Encarregado abre em Frotas quando liberada. Os demais perfis usam a Curva S como primeira opção. A primeira tela autorizada é usada quando a tela inicial do perfil está desmarcada.

## Fluxo operacional

1. Em **Cadastros e administração**, configure frotas, estrutura de manutenção por classe, equipes, matrículas, boxes e calendário. Use **Períodos de planejamento por classe** para cadastrar as janelas do cálculo. A jornada inicial é de segunda a sexta, das 07h30 às 11h30 e das 12h30 às 16h30.
2. Em **Planejamento**, use **Montar escopo a partir do cadastro**. Em **Criar faltantes e atualizar existentes**, o PCM aplica setor, duração, backlog, quantidade de executantes, vínculo de box, predecessoras e suas regras, e preparação de entrada. O modo **Só criar atividades faltantes** mantém as etapas existentes. Escolha uma classe ou todas e, se precisar, inclua as etapas opcionais. A revisão mostra as diferenças antes da gravação. Atividades com apontamento ou data prometida, O.S., janelas específicas e o plano aprovado são preservados. Rode **Gerar planejamento** após aplicar.
3. Em **Sequência por grupo**, escolha o grupo. Use **Ordem de entrada** (**Crescente** ou **Decrescente**) para reordenar de uma vez as frotas do grupo pelo número da frota; o botão fica marcado quando o grupo já está nessa ordem e a mudança só vale depois de **Atualizar planejamento atual**. Arraste pela alça para inserir uma frota antes ou depois de outra ou soltá-la em outra semana. Para mover várias, use **Ctrl + clique** nos cartões ou marque **Selecionar**. Arraste um dos cartões selecionados ou use **Mover para semana**. O lote mantém a ordem relativa e é inserido depois das frotas que já estão na semana de destino. A movimentação entre semanas vale para frotas sem apontamento de execução. **Adicionar semana de destino** abre uma coluna para a data escolhida.
4. Use **Gerar planejamento** para calcular o escopo selecionado. Quando já há uma programação aprovada, **Atualizar planejamento atual** recalcula as etapas pendentes do plano com os recursos atuais, a ordem e as semanas de destino. Se o motor não encontrar horário, equipe ou box compatível naquela semana, o cenário mostra o impedimento. Compare os cartões e use **Revisar e aprovar planejamento** para aplicar as datas. O cálculo conserva as etapas já concluídas.
5. O Administrador pode usar **Excluir todo o planejamento** e digitar a confirmação. A exclusão retira a programação vigente e os cenários salvos. As versões anteriores ficam no histórico, e os cadastros, as posições de box e os apontamentos continuam disponíveis.
6. Em **Operação → Frotas**, use os cartões para consultar avanço, etapa atual, localização e prioridade. Abra **Etapas** para apontar percentual e observações, corrigir o registro ou consultar as demais atividades. Use **Pendências críticas**, **Vencidas**, **Em execução**, **Sem apontamento** e **Na fila** para priorizar.
7. No **Cronograma**, acompanhe as datas e horas do plano aprovado por dia, executante ou semana. Cada cartão mostra a frota, o horário, a etapa e o status escrito (**Não iniciada**, **Em andamento**, **Encerrada** ou **Atrasada**), com a cor só na faixa lateral e no indicador. Em **Por dia**, cada coluna traz a quantidade de atividades, quantas estão em atraso e a marca **Hoje**. A ocupação semanal aparece em um anel com o percentual e, por setor, em cartões com faixa verde, âmbar (acima de 90%) ou vermelha (acima de 100%). No modo por executante, a ocupação semanal compara as horas programadas com a capacidade do setor e do executante. Use **Imprimir aba** para imprimir ou salvar em PDF.

### Acompanhamento na Curva S e no Gantt

A **Curva S** concentra a comparação até hoje. Frotas programadas contam pela data planejada da última atividade da frota. Uma frota fica concluída quando todas as suas atividades do plano estão encerradas. Atividades planejadas contam pela data de término e as realizadas pelo encerramento. Passe o mouse ou clique no total de frotas concluídas para abrir a grade. O desvio é o realizado menos o planejado.

O **Pódio dos responsáveis** aparece abaixo do resumo da Curva S com as opções **Por grupo** e **Por equipe**. Exibe até quatro posições em cada visão e acompanha os filtros da tela. Os grupos precisam ter responsável cadastrado em **Cadastros e administração → Responsáveis por grupo**. Em **Responsáveis por equipe**, cadastre o responsável e, se quiser, personalize o nome exibido no pódio. O resultado de cada etapa é atribuído à equipe alocada no plano aprovado. Assim, duas equipes do mesmo setor aparecem separadamente. A classificação usa o desvio até a data de corte, calculado como realizado menos planejado e arredondado a uma casa em pontos percentuais. Em empate, vale o maior número de atividades concluídas.

No **Modo TV**, **Pódio por equipe** e **Pódio por grupo** são telas da rotação e acompanham os filtros da TV. As duas são incluídas em programações anteriores que já exibiam a Curva S. Para mudar a ordem ou a seleção, acesse **Layout e aparência → Modo TV → Telas da apresentação**.

No gráfico, a linha azul mostra o avanço planejado em horas de backlog e a verde, o realizado. O realizado acumula os apontamentos nas respectivas datas. O desvio físico é expresso em pontos percentuais. Em **Atrasos por equipe**, cada equipe do plano aprovado é um cartão, com o nome cadastrado no pódio, do mais atrasado ao mais adiantado, com a faixa lateral vermelha (atividades vencidas), âmbar (abaixo do previsto) ou verde (em dia). Os três números do topo são o percentual realizado, o previsto até hoje e o desvio em horas. As barras mostram o backlog em horas e as atividades; a marca azul indica o previsto até hoje. Se houver atividades vencidas, clique na quantidade para ver o detalhe.

**Atrasos por grupo** vem logo abaixo do gráfico e responde "qual grupo de equipamentos mais pesa no atraso da Curva S". Os grupos aparecem do **maior ao menor impacto**. Cada linha mostra o grupo e o responsável, o **atraso** (atividades vencidas, horas restantes e frotas atrasadas), o **avanço do grupo** (realizado e previsto sobre o backlog do próprio grupo, com o desvio em pontos percentuais) e o **impacto na Curva S**: realizado menos previsto do grupo, dividido pelo backlog total, em pontos percentuais, com a fatia que ele representa do **desvio do geral**. A soma dos impactos é o desvio do geral mostrado no topo da lista. Os mesmos filtros da página valem para o ranking. **Frotas (N)** abre, logo abaixo do grupo, as frotas dele do que mais pesa ao que menos pesa, com atraso, realizado e previsto, desvio da frota e impacto na Curva S (a soma fecha com o do grupo); **Ver atividades** abre as atividades vencidas da frota e o botão de atraso do grupo abre as de todo o grupo. A lista aberta é lembrada ao atualizar os dados.

No **Gantt**, **Equipamento** é o agrupamento padrão. Cada frota tem uma linha que cobre o período das suas atividades. Todos os filtros valem para as atividades: com um setor escolhido (Mecânica, por exemplo), a barra da frota cobre só as atividades desse setor e as frotas sem atividade nele saem da lista; sem filtro, ela volta ao período integral. **Atividade** abre as faixas de etapas dentro da frota, com fundos alternados. Em ambos os níveis, passe o mouse na barra planejada para consultar as atividades do dia. As barras azuis representam o planejado e as verdes, o realizado.

Em **Ações e pendências**, o comparativo de frotas, atividades e avanço físico aparece no topo, seguido de **Atrasos por equipe**, **Atrasos por grupo** (com as frotas e o apontamento), as causas do atraso, a cobrança de prazos, as frotas em atraso e as posições nos boxes. O gráfico de evolução física fica na Curva S e na TV. Os indicadores usam o mesmo cálculo da Curva S e os filtros aplicados em Ações e pendências.

No formulário **Editar atividade**, arraste a barra de **Percentual realizado**, use as setas do teclado ou digite o valor. A barra e o campo numérico acompanham o preenchimento. Use **Salvar apontamento** para registrar o valor com o status e as datas reais.

O formulário é um só, com um único botão de salvar, dividido em quatro grupos: **Execução** (início real, fim real, percentual e observações), **Impedimento**, **Executantes** e **Responsável**. O grupo Responsável só mostra quem responde pela frota: é o responsável do grupo de equipamentos, definido em Cadastros, e não se digita a cada apontamento. O apontamento de horas de mão de obra foi retirado na V6.9.0: o sistema não pedia nem comparava essas horas com o plano, então não valia o esforço de quem aponta. Apontamentos antigos mantêm o resto dos dados. Logo abaixo das datas planejadas, um bloco colorido mostra o prazo: **Atrasada há …** (em vermelho, com o tempo de atraso), **Perto do prazo** ou **No prazo** (com os dias que faltam) e, para etapas concluídas, **Concluída com … de atraso** ou **Concluída dentro do prazo**. Se a etapa já devia ter começado e não tem início real, o bloco avisa há quanto tempo. Para registrar um impedimento, ligue **Há impedimento nesta etapa** e escolha o **motivo na lista** (peça ou material, box ocupado, mão de obra, ausência etc.; a lista é de Cadastros → Metas, tolerâncias e prazos). Ele passa a ser obrigatório e um detalhe em texto é opcional. Ao salvar, a frota entra em **Pontos de atenção** na Oficina 3D e o box fica vermelho no mapa. Desligar a chave limpa o motivo e retira o alerta.

**Tempo nos boxes.** Em **Operação → Frotas**, abra **Etapas** no cartão. Acima da lista de etapas, o painel compara a permanência prevista no plano aprovado e a registrada em cada box. O box atual fica primeiro, com o acumulado **Até agora**. A lista geral mostra um resumo do box atual com entrada registrada.

A comparação usa os turnos, os feriados e os dias úteis do calendário aprovado. Um dia útil equivale à soma das horas dos turnos. O planejado soma os horários e as reservas do box sem duplicar intervalos. O realizado soma as visitas registradas, com a hora atual como fim da visita aberta. Uma transferência encerra a visita anterior. A fila fora do box fica fora da permanência. Boxes apenas sugeridos precisam de entrada confirmada para iniciar a contagem. Sem plano aprovado, o realizado usa o calendário atual da oficina.

## Perfis, permissões e acesso por frotas

| Perfil | O que usa |
| --- | --- |
| Administrador | Pode receber todas as telas, incluindo Histórico, Custos e Painel de custos. Aprovação, gestão de usuários, padronização de nomes, retirada do cadastro e exclusão dos custos importados ficam neste perfil. |
| Planejador | Pode receber as telas de Painéis (incluindo o Painel de custos), Operação, Planejamento e Cadastros. As utilidades de **Alterar cadastros** e **Simular e alterar sequência** liberam as operações correspondentes. |
| Encarregado | Pode receber as telas de Painéis e Operação. Registra execução, box e substituições quando a utilidade está marcada. |
| Gestor e TV | Recebem as telas de Painéis e Operação selecionadas. A configuração inicial é para consulta. O Gestor e a TV podem receber acesso explícito ao Painel de custos para consultar as frotas do seu escopo. |

Em **Usuários e permissões**, marque as telas e, em **Utilidades e operações**, o que o usuário pode fazer. A lista de telas controla o menu, os endereços diretos e as operações associadas no servidor. **Exibir Modo TV** usa as telas autorizadas e **Imprimir abas** controla o botão de impressão do sistema. As contas existentes mantêm seus acessos de perfil até a primeira edição. A mudança de acesso registra os valores anteriores e novos no histórico e encerra as sessões da conta.

Cada conta tem o **login** (não muda; é o que a pessoa digita para entrar e o que o histórico grava) e um **nome de exibição** opcional, como "Maria Souza". Informe os dois em **Cadastrar usuário** ou edite o nome depois. O nome aparece no topo, na tabela de usuários e nos autores dos apontamentos. Qualquer pessoa edita o próprio nome clicando no avatar do topo (ou em **Editar meu nome**, na tabela); deixar vazio volta a mostrar o login.

### Acesso restrito a frotas

Em **Cadastros e administração → Usuários e permissões**, o Administrador pode restringir um **Encarregado** ou **Gestor** a algumas frotas. O escopo soma frotas avulsas, grupos e classes inteiras. O usuário restrito vê somente essas frotas em todas as telas (indicadores, Curva S, Cronograma, Ações e pendências e Oficina 3D) e só consegue apontar, mover box, substituir e pedir replanejamento nelas. Um aviso no alto de cada tela mostra o escopo. A restrição vale no servidor: os dados já saem filtrados e as gravações em outras frotas são recusadas.

- Administrador e Planejador nunca ficam restritos.
- No cadastro, quem tem acesso restrito só recebe a permissão Apontamento: cadastros e planejamento valem para a oficina inteira.
- O escopo vale ao criar ou editar o usuário. Ao editar, a senha pode ficar em branco para ser mantida.
- A carga das equipes depende da oficina inteira. Perfis restritos consultam as programações autorizadas.
- As alterações de escopo ficam no Histórico de alterações.

## Planta da Oficina 3D

Abra **Painéis → Oficina 3D**. Desde a V6.9.9 a página é **uma tela só**, sem as três visões separadas (Ocupação, Avanço por frota e Fluxo do box). Ela traz:

- **Cinco indicadores**: **Boxes ocupados** (de quantos, com as vagas livres), **Frotas esperando box** (com a maior espera e as horas por fazer), **Boxes com fila alta**, **Avanço geral da reforma** e **Pontos de atenção** (frota com impedimento ou box fora de vigência).
- **Planta 3D ou 2D em largura total** (V6.9.11), logo abaixo dos indicadores, com os controles de câmera, os blocos A, B e C e o botão **Nomes**. **Colorir por** escolhe a cor dos boxes: **Fila** (abre primeiro; vermelho = entrada em atraso, âmbar = entrada prevista), **Ocupação** (livre, ocupado, lotado ou acima do limite) ou **Avanço** (abaixo do plano, no plano ou adiantado, livre). A escolha fica lembrada neste navegador e a legenda conta os mesmos boxes que a planta pinta. Antes da V6.9.11 a planta ficava espremida ao lado do quadro e as placas se sobrepunham; agora ela tem a largura da página e a altura se ajusta à tela.
- **Quantas frotas esperam entrada, por quê e há quanto tempo** (V6.9.11), no alto do *Fluxo do box*: *“6 frotas esperam entrada · 1 pode entrar agora (vaga livre) · 5 esperam o box ser liberado · maior espera 18 d 3 h”*. Logo abaixo, **Onde atuar primeiro**: um item por box com fila, dizendo **quem segura o box** (a frota no box, o prazo da etapa e há quanto tempo está sem apontamento) e quantas esperam, ou **“há vaga livre e a frota X espera: registre a entrada”**, com o botão **Entrar**; nos demais, **Ver na planta**. Em cada frota da fila, a linha **Por quê** explica a espera: *há vaga livre, pode entrar agora*; *o box está cheio: R100 (prazo da etapa vencido há 20 d 21 h · sem apontamento há 117 h úteis)*; ou *na vez depois de R1953 · box ocupado por R100*. O tempo é *liberada há…* (desde que a etapa anterior terminou) ou *atrasada há…* (desde o início planejado). Quem espera a etapa anterior fica em **Aguardando liberação**, com a etapa que falta concluir. A planta traz a dica de **onde atuar**: na cor *Fila*, o box vermelho tem frota esperando entrada em atraso.
- **Fluxo do box**, em **um cartão por box** (V6.9.11, no lugar da tabela de quatro colunas). O cartão traz o nome do box, a situação (**Fila alta**, **Com fila**, **Sem fila** ou **Indisponível**), as vagas, e dois blocos: **No box** (cada frota com **o que está em execução**, a barra do **realizado**, as contagens **realizadas · pendentes (vencidas)** como links para Frotas, o prazo e **Registrar saída**) e **Fila** (quem espera, na ordem, com **Entrar** na primeira quando há vaga). O box **sem frota, sem fila e sem impedimento** não ganha cartão: vai para a faixa **Boxes livres, sem fila** logo abaixo, com a quantidade de vagas, para não encher a tela de cartões vazios. Clicar no nome do box (ou na faixa) **abre os detalhes dentro do cartão** e marca o box na planta. Os cartões se ajustam à largura (três, dois ou um por linha) e continuam aceitando arrastar a frota da fila até o box. Também dá para localizar o box ou a frota pelos seletores do quadro.
- **Detalhamento por box e ativo** (recolhido, abre ao clicar): uma linha por frota, com avanço, responsáveis e os processos de cada disciplina. Abaixo, os **Alertas de ocupação** quando existirem.

A **Ficha da frota** e a tabela **Ocupação e próximas entradas** deixaram de existir: o que elas mostravam está no quadro de fluxo, nos detalhes do box e no detalhe da frota em **Frotas**.

No **Modo TV**, a Oficina apresenta três seções: **Planta da oficina** (os cinco indicadores em uma linha e a planta em largura total), **Fluxo do box** (os cartões e a faixa dos boxes livres) e **Detalhamento por box e ativo**. A TV não tem os controles de edição: sem arrastar, sem *Entrar* nem *Registrar saída*, sem filtros e sem os seletores de box e frota. A lista *Fila de entrada* e a tela *Entradas e gargalos* saíram, porque o quadro do fluxo mostra a mesma fila com o que está em execução em cada box.

A placa no mapa mostra o número da frota e o avanço realizado. Selecione a frota para ver o planejado e o desvio.

A planta mostra a posição atual das frotas por box. Uma atividade em execução pode sugerir a posição. Use **Confirmar entrada** quando a frota estiver no box indicado. Use **Movimentar frota** para registrar uma entrada em outro box ou dar saída. Cada movimentação fica no histórico com usuário, data e hora.

### Editar a planta (Administração → Planta 3D)

Quem tem permissão de Cadastros ou o perfil Planejador edita o desenho da oficina sem mexer em arquivos. Cada área é um retângulo livre na grade de 0,25 coluna. A planta aceita até 80 áreas, 40 colunas e 8 fileiras.

- **Mover e redimensionar**: arraste a área ou as alças. Com a área selecionada, as setas movem 0,25 por vez (**Shift** move 1) e **Alt** com as setas muda a largura e a profundidade.
- **Repartir**: divida a área em 2 ou mais partes iguais, na horizontal ou na vertical (cada parte tem no mínimo meia unidade). **Duplicar** (Ctrl+D) e **Excluir** (Delete) também ficam à mão.
- **Tipo da área**: piso livre, rampa de lubrificação, bancada, cabine de pintura, borracharia, área indisponível e prédio. Cada área pode ter nome, cor própria, tamanho do texto e opção de ocultar o nome.
- **Vincular box**: as áreas de trabalho escolhem o box do cadastro que ocupam. Áreas sem box ficam como **Sem frota**. Área indisponível e prédio não recebem vínculo.
- **Blocos**: defina os nomes e a faixa de colunas de cada bloco. Eles viram os atalhos de câmera da Oficina 3D.
- **Texto**: fonte (sem serifa, serifada, condensada, monoespaçada e outras), peso e tamanho dos nomes pintados no piso.
- **Cores gerais**: paleta de base e cores do fundo da cena, da base da planta, do piso das áreas, do prédio, das rampas e bancadas e da área indisponível. **Automática** segue a paleta; a prévia 3D e o mapa 2D mostram a escolha antes de salvar e **Voltar às cores automáticas** desfaz tudo. As cores das situações (concluído, em andamento…) ficam em Layout e aparência.
- **Desfazer e refazer** (Ctrl+Z, Ctrl+Y), **Descartar alterações** e **Restaurar planta padrão** (pede uma segunda confirmação).

O servidor valida sobreposição, limites e vínculos. A gravação usa o número da revisão: se outra pessoa salvar antes, o sistema avisa em vez de sobrescrever. Cada mudança entra no Histórico de alterações. A planta padrão vem de `oficina-planta.json`.

### Ícones e formatos 3D dos equipamentos (Administração → Cadastros e administração → Ícones e formatos 3D)

A tabela lista as classes de equipamento do cadastro. Para cada uma, escolha o **ícone** (usado nas listas, nos painéis e na Oficina) e o **formato 3D** (a silhueta do equipamento na planta). A coluna **Formato** mostra uma prévia na hora. Os formatos são: Trator, Caminhão carroceria, Caminhão tanque, Reboque, Pá carregadeira, Colhedora, Motobomba, Carretel irrigador, Veículo leve, Motocicleta e Equipamento genérico. Enquanto o ícone ou o formato estiver em **Automático**, o sistema escolhe pelo nome do equipamento e da classe. **Salvar**, **Voltar tudo ao automático** e **Descartar alterações** só gravam quando você confirma; o servidor valida a lista e registra a mudança no Histórico.

A escolha de uma frota vale mais que a da classe. Em **Editar equipamento** (e em **Oficina 3D → Ícone da frota**), o campo **Formato 3D** vale só para aquela frota. A ordem de decisão é: escolha da frota, formato sugerido pelo ícone da frota, escolha da classe, formato sugerido pelo ícone da classe e, por último, o automático. A importação do Excel preserva ícone e formato.

### Tolerância e cobrança de prazos


**Metas, tolerâncias e prazos** (Administração → Cadastros). Quem tem a permissão de Cadastros define o **início da safra**, a **tolerância** do semáforo (padrão: **Atenção** a partir de 2 pp e **Crítico** acima de 5 pp), o **aviso de apontamento** (padrão: 16 horas úteis, ou dois dias de 8 h), a **janela do ritmo** (14 dias) e a **lista de motivos** de impedimento e atraso (de 2 a 20, um por linha). Mudar a tolerância não altera nenhum dado: só muda a cor e a classificação. Os demais perfis veem os valores.

**Semáforo com tolerância.** O desvio físico de um grupo ou do geral só deixa de ser verde quando passa da tolerância. Um atraso de 0,1 pp não pinta mais nada de vermelho. Quando o atraso só passa da tolerância por causa de etapas que ninguém apontou há tempo, a situação é **Verificar apontamento** (cinza), não vermelho: o painel não afirma que a oficina está atrasada quando o que falta pode ser registro. A faixa do ranking diz quantos pontos do desvio vêm dessas etapas.

**Etapa sem apontamento recente.** É a etapa aberta, com início planejado já vencido, que está há pelo menos o limite de horas úteis sem apontamento (conta do último apontamento ou, se não houver, do início planejado, só no horário de trabalho do calendário). Etapa com **nova data prometida** em vigor não entra. A lista aparece em **Ações e pendências** (aviso com botão **Apontar**), na **Curva S** e na cobrança por e-mail. É uma regra de tempo, não uma prova: ela aponta onde conferir.


**Causas do atraso (Pareto).** Cada etapa atrasada e aberta entra com o motivo que o responsável informou (nova data prometida ou impedimento) e é somada em **horas pendentes**. O Pareto mostra a parte e o acumulado de cada causa. O que ninguém explicou aparece como causa própria: **Sem apontamento recente**, **Sem motivo informado** ou **Impedimento sem categoria**. Clique na causa para ver as etapas dela.

**Cobrança de prazos.** O painel é **por equipamento**: um cartão por frota, no mesmo desenho dos cartões de Ações e pendências, com o grupo e o responsável, quantas etapas estão **sem nova data prometida** e quantas **datas prometidas venceram**, o **maior atraso** e as horas pendentes. Uma segunda lista, **Sem apontamento recente**, também é por frota. **Ver etapas** abre a tabela das etapas daquela frota, com **Nova data prometida** e **Apontar** (para quem tem permissão de edição); sem o clique, a tela fica curta. O aviso de etapas sem apontamento no topo de Ações e pendências também tem uma linha por frota. Em **Nova data prometida**, quem tem permissão de edição escolhe a data, o motivo na lista e um detalhe. A data prometida **não altera o plano aprovado**: fica registrada (cada troca guarda a anterior), aparece no relatório e passa a contar como cumprida ou furada. Os registros não são apagados.

**E-mails e relatórios** (Administração → Cadastros → E-mails e relatórios; só para quem tem Cadastros). Informe o servidor SMTP (porta, STARTTLS, SSL/TLS ou nenhuma segurança só para rede interna), o remetente e, por destinatário, **quais grupos** ele recebe (nenhum marcado = todos) e **o quê**: o **relatório semanal** (PDF com Curva S, ranking dos grupos, causas e datas prometidas) e/ou a **cobrança diária** (atrasos sem nova data, datas vencidas e etapas sem apontamento; se não houver nada a cobrar, não envia). Defina o dia e a hora do semanal, a hora da cobrança e se ela vale só em dias úteis. **Teste** envia uma mensagem de teste ao destinatário; **Enviar relatório semanal agora** e **Enviar cobrança agora** disparam na hora; **Baixar PDF** gera o mesmo PDF sem e-mail (também no botão **Relatório semanal (PDF)** da Curva S). O **Registro de envios** mostra enviado, falhou (com o motivo) ou sem pendências. Cada pessoa recebe só os grupos marcados para ela.

- A **senha do SMTP** fica no servidor e nunca volta para a tela. Para não gravá-la no banco (e nas cópias de segurança), defina a variável de ambiente `PCM_SMTP_PASSWORD` no serviço que roda o servidor; ela tem prioridade sobre a senha gravada.
- O envio automático roda no próprio servidor: uma verificação a cada 30 segundos, com **recuperação no mesmo dia** (se o servidor estava desligado na hora marcada, envia quando voltar naquele dia) e até 4 tentativas, 15 minutos uma da outra, após falha. **Não há recuperação de dias passados**: o semanal só sai no dia da semana escolhido. É um envio por período e por tipo; reiniciar não duplica. Ao ligar o envio automático depois do horário de hoje, não sai um envio retroativo: o primeiro vem no próximo agendamento.
- Contas com **acesso restrito a frotas** não geram nem baixam o PDF: o relatório é do escopo inteiro.
- Os e-mails dos destinatários são dados pessoais: só aparecem para quem tem a permissão de Cadastros. Cada alteração entra no Histórico de alterações; a senha aparece só como "(definida)".

**Fila de envio sem conexão.** Quando a rede da oficina cai no meio de um apontamento ou de uma nova data, o envio fica **guardado no aparelho** (por usuário) e um aviso **N envios pendentes** aparece no topo; a lista abre em **Envios guardados neste aparelho**. Quando a conexão volta, os envios seguem em ordem. Cada envio leva um identificador, então um reenvio depois de uma resposta perdida **não duplica** o apontamento nem a data. Se o servidor recusar um envio (a etapa mudou, validação), ele sai da fila e fica em **Recusados pelo servidor**, com o motivo, para ser refeito com os dados atuais. A tela mostra o que o aparelho já registrou com a marca **Aguardando envio**.

Limites que valem conhecer:
- A fila cobre **o envio** (apontamento e nova data). Abrir o PCM sem rede não é coberto: a página e os dados precisam ter sido carregados antes.
- O envio por e-mail foi testado com um servidor SMTP de teste local, não com o servidor real da empresa. Faça o **Teste** de um destinatário antes de confiar no automático.
- O percentual realizado continua sendo uma estimativa de quem aponta; a V6.9.0 reduz o risco de o atraso ser só registro esquecido, mas não mede o avanço de outra forma.

### Apontamento: predecessoras, expediente e executantes (V6.9.3)

**Horário das predecessoras e do último apontamento.** Acima das datas, o editor lista cada **predecessora** com a regra (término → início ou início → início, com a defasagem em minutos), o **horário real** que ela registrou, **quando e por quem** foi apontada e a frase **Esta etapa pode começar a partir de…**. Com mais de uma predecessora, vale o limite mais tardio. Predecessora que ainda não terminou aparece como pendente. Ao mexer na data ou na hora do início real, um aviso ao vivo diz quando o início fica **antes do horário aceito**. A mensagem de erro do servidor também traz o horário da predecessora e o primeiro início aceito, por exemplo `D|1 (término real 18/11/2026 10:00; aceito a partir de 18/11/2026 10:30)`.

**Conferência com o expediente.** O início e o fim reais **com hora** são comparados com **Turnos e dias úteis da oficina** (Cadastros → calendário): turnos, dias da semana de trabalho e feriados. Fora disso, o sistema **avisa e pede confirmação** (**Sim, confirmar** grava; **Não, revisar** volta ao formulário como estava), porque hora extra e apontamento atrasado existem. O aviso aparece ao vivo sob as datas e de novo na confirmação, com o motivo (antes do turno, depois do turno, intervalo entre turnos, fim de semana ou feriado). Valem estas regras: só se conferem os horários **alterados nesta gravação** (reabrir e salvar sem mexer nas horas não repete a pergunta); data **sem hora** nunca é conferida; e o início ou fim "agora" tirado do relógio do servidor na tela Hoje não é conferido. A escala e a folga de cada técnico e as ausências **não** entram nessa conferência.

**Trocar o executante.** O grupo **Executantes** mostra o programado e permite **incluir** (lista com a equipe da etapa primeiro) e **retirar** pessoas do cadastro de executantes. A troca fica gravada no apontamento e **vale no lugar do programado** nas telas que mostram o executante da etapa. **Voltar ao programado** desfaz a troca; escolher exatamente o programado também a desfaz. Só aceita matrículas do cadastro (até 20). Um apontamento que não traz o campo, como o da tela Hoje, **mantém** a troca já feita. A carga aprovada por técnico (Cronograma, Recursos) continua calculada pelo planejamento: a troca muda quem aparece como executante, não refaz o plano.

**Sem rolagem horizontal.** Nenhuma tela exige arrastar a barra horizontal: as células das tabelas quebram linha, as abas do topo e o índice dos cadastros passam para a linha de baixo, os quadros por semana e por dia viram linhas e a planta e a linha do tempo se ajustam à largura. A tabela que, mesmo assim, não cabe na largura (e toda tabela no celular) vira uma **lista de cartões**, com o nome da coluna ao lado de cada valor. O aviso de gravação (toast) também deixou de cobrir o botão Salvar: ele não captura mais cliques.

Limites que valem conhecer:
- A confirmação de horário fora do expediente **não vale para envios guardados sem conexão**: se o servidor pedir confirmação quando a fila reenviar, o envio é recusado com o motivo e precisa ser refeito na tela.
- Data sem hora não é conferida com o expediente nem com o limite da predecessora em horas.
- O plano aprovado e a carga por técnico seguem como foram aprovados; trocar o executante no apontamento não os recalcula.

### Painel de custos (Painéis → Painel de custos, V6.9.4)

Compara o **custo realizado** de cada equipamento com o **custo planejado** e mostra onde está o desvio. Tem três partes: o custo planejado digitado por equipamento, a leitura da planilha de custos realizados e os painéis.

**Onde cadastrar (V6.9.9).** O cadastro saiu do fim do Painel de custos e fica em **Administração → Custos e materiais**, nas abas **Custo planejado** e **Importar planilha**. Uma faixa mostra quanto já está feito (equipamentos com planejado, linhas importadas, códigos sem frota, última importação) e leva ao painel. Os botões **Importar planilha** e **Informar planejado** do painel levam a essas abas. Quem vê o Painel de custos mas não vê Custos e materiais (o Planejador, por exemplo) continua com os formulários no fim do painel.

**1. Custo planejado por equipamento.** Em **Custo planejado** (para quem tem Cadastros), digite em reais o valor previsto de cada frota: `20000`, `20.000,50` ou `R$ 20.000,50`. Campo vazio = sem planejado; apagar um valor o retira. Só os valores alterados são enviados e cada alteração fica no **Histórico** (entidade *Custo planejado*). A busca da tela localiza o equipamento.

**2. Planilha de custos realizados.** Em **Importar planilha** escolha o arquivo `.xlsx` ou `.xlsm` (até 12 MB) com as colunas **Código (EQP/AGD/C.CUSTO)**, **O.S.**, **Cod.Peça/Cod.Fornec./Cod.Func.**, **Desc.Peça/Dsc.Fornec./Dsc.Func**, **Dsc.Sistema**, **Qtde. Peça Estoq.** e **Total Peça Estoq. (R$)**. O sistema acha o cabeçalho (nas primeiras 15 linhas de qualquer aba) e mostra uma **prévia sem gravar**: linhas, ordens, total, quanto se associa a frotas do PCM, quanto é datado pela O.S. e quanto é estimado, estornos, códigos sem frota e o que será substituído. Só **Importar custos** (com confirmação) grava, e se a base mudou entre a prévia e a confirmação a gravação é recusada para você conferir de novo. Cada importação é **um evento** no Histórico (*Importação de custos*), sem uma linha de histórico por item.

- **Reimportar não duplica:** a chave é **código + O.S. normalizados**. Quando uma mesma O.S. aparece com grafias diferentes no mesmo arquivo, a prévia pede correção. Grafias equivalentes em lotes antigos ficam disponíveis para conferência e o total considera o lote mais recente do par. As linhas de uma O.S. que voltam na planilha **substituem** as que estavam guardadas; O.S. que não vieram continuam como estavam. Pode-se importar a planilha completa de novo ou só um período.
- **Estornos** (valores negativos) abatem o total, como na planilha.
- **Como o código vira frota:** compara-se ignorando espaços, hífens e maiúsculas (`qa 207` = `QA-207`). Um código só de números (`345`) também vale quando existe **uma única** frota com esse número (`TR-0345`); esses casos aparecem na prévia como *associados só pelo número* para você conferir. Dois equipamentos com o mesmo número: nenhum palpite.
- **Códigos sem frota no PCM** (centro de custo, agenda, equipamento fora da reforma) ficam guardados e aparecem em **Qualidade dos dados**, e entram na curva quando houver vínculo com uma frota, uma O.S. e atividades aprovadas com carga diária. Só quem enxerga todas as frotas os vê.
- **Excluir custos importados** (só Administrador, com confirmação) apaga as linhas importadas e **mantém** o planejado.

**3. Apropriação pela baseline.** O PCM vincula o realizado por frota e O.S. às etapas aprovadas e divide o valor igualmente entre elas. Em cada etapa, o valor segue as horas planejadas de cada dia. Valores sem O.S. vinculada ou sem carga diária continuam no total da frota em **Sem apropriação**, até que o vínculo esteja completo. A data da importação permanece disponível no histórico.

**Painéis.** Filtros de Grupo, Classe, Pesquisa e Visualização (diária ou semanal acumulada, ou por período). KPIs: custo planejado, custo realizado, desvio, equipamentos acima do planejado, equipamentos sem planejado e parcela de datas estimadas. Gráficos:
- **Custos por período**: Curva S em reais (acumulado), com o planejado seguindo as **horas do cronograma aprovado** (o valor do equipamento é distribuído pelas horas planejadas de cada dia) e o realizado entrando na data deduzida. Havendo planejado no recorte, a curva compara só os equipamentos que têm planejado; o custo dos demais é informado na nota abaixo do gráfico.
- **Top 10 maiores custos**, por *itens* (peças, fornecedores e funcionários, somando o mesmo código em todas as O.S.) ou por *equipamentos*.
- **Planejado × realizado**: por padrão o realizado como **% do planejado** de cada equipamento (traço azul em 100%), o que permite comparar equipamentos de portes muito diferentes; a opção *Valores em R$* mostra as duas barras na mesma escala. Situação: **Dentro do planejado** até 90%, **Perto do limite** de 90% a 100% e **Acima do planejado** acima de 100%, sempre com texto além da cor.
- **Pareto dos sistemas mais caros**: participação de cada sistema e acumulado no mesmo eixo (% do custo total), com os oito maiores e os demais agrupados; a linha pontilhada marca 80%. *Ver tabela dos sistemas* traz todos.
- **Detalhamento por equipamento** e **Qualidade dos dados** (parcela estimada, equipamentos sem planejado e códigos sem frota).

Limites que valem conhecer:
- As datas por O.S. dependem de a O.S. real estar cadastrada na atividade. Sem isso, quase todo o custo é distribuído de forma uniforme no período do equipamento e a curva por período é uma **estimativa**, não a data em que a peça foi consumida.
- O custo planejado é **um valor por equipamento**; não há planejado por etapa ou por sistema, então o Pareto e o Top 10 não têm referência de planejado.
- A associação por número (sem o prefixo) e a regra de O.S. foram testadas com o formato da planilha enviada (1.247 linhas, total R$ 436.830,26), mas não com um fechamento contábil da empresa: confira a prévia da primeira importação.
- O Gestor vê só as frotas do seu escopo; ele não importa nem altera valores.

### Realizado, horas e Estrutura de manutenção (V6.9.4)

**Realizado conta mais.** Antes, só entrava no avanço da frota a etapa aprovada no plano. Agora uma etapa **apontada com início real e percentual acima de zero conta no realizado e no total (backlog) da frota mesmo fora do plano aprovado** (por exemplo, uma etapa cadastrada depois da aprovação). Os avisos dizem quantas etapas e horas são essas. Quem tem acesso por frotas vê só as suas, como antes.

**Percentual com horas.** Ao informar **50%** em uma etapa, o editor mostra **x h realizadas de y h estimadas**, e os cartões de etapa e o detalhe do box mostram o mesmo por etapa, setor e equipamento. No box, o quadro **Acumulado do equipamento** soma as horas realizadas de todas as etapas e boxes da frota, não só as do box em que ela está.

**Correção de data do mesmo percentual.** Se o apontamento só corrige a data real (mesmo percentual de antes), o ponto da curva se move para a data corrigida em vez de aparecer duas vezes.

**Cadastros mais curtos.** *Estrutura de manutenção* e *Equipes e executantes* usam o mesmo desenho de **Atrasos por grupo**: um cartão por classe (ou equipe) com os números principais e botões **Frotas** e **Etapas** (ou **Executantes**) que abrem a lista dentro do cartão, sem repetir a classe em cada linha. Escolher uma classe no filtro abre o cartão. Os botões de cadastro (Período, Editar, Adicionar) continuam no cartão.

**Sair da conta.** O botão **Sair** respondia erro do servidor (a sessão fechava, mas a tela não saía). Foi corrigido.

### Fila por box e cartões com realizadas e pendentes (V6.9.5)

**Realizadas, pendentes e vencidas nos cartões.** Os cartões de **Atrasos por grupo** e de **Atrasos por equipe** mostram, junto das atividades vencidas, quantas já foram **realizadas** e quantas estão **pendentes**, em texto e em uma barra fina (verde, cinza e vermelho). Pendente é toda atividade ainda aberta, e as **vencidas** são as pendentes cujo prazo aprovado já passou: por isso realizadas + pendentes fecham com o total do plano. A conta usa o plano aprovado e os filtros da tela.

**Fila por box.** Painel novo na **Curva S** (e uma tela própria no Modo TV). Entra aqui a frota que **já pode entrar no box** (predecessoras cumpridas) e ainda não entrou, atrasada sobre o início planejado ou **liberada antes do planejado**. Frota que ainda espera predecessora não pesa na fila. Cada box mostra:

- o **nível**: *Fila alta*, *Com fila* ou *Vaga livre*. Fila alta quando a quantidade de frotas liberadas chega ao limite, ou quando a mais antiga espera tantos dias (padrão: **3 frotas** ou **5 dias**; mude em Cadastros → Metas, tolerâncias e prazos). *Vaga livre* é box com vaga sobrando: a frota não está barrada pelo box, falta **registrar a entrada**;
- **frotas esperando**, **maior espera** e **horas paradas** (o que falta fazer nessas frotas: sem o box, as etapas seguintes também não andam);
- quem **ocupa** o box e o que ele está fazendo: *sem apontamento há N h úteis*, *parada aguardando predecessora* ou *sem atividade em andamento*. É o que explica por que a fila não anda;
- cada frota da fila, com **Liberada há N d** (a espera conta desde que a última predecessora liberou a etapa; sem predecessoras, *Atrasada há N d*), o atraso sobre o início planejado e, quando for o caso, **antecipada · início previsto dd/mm**.

**Frota antecipada.** Quando outro setor adianta uma frota (a lavagem, por exemplo) e a etapa seguinte fica liberada antes do início planejado, o cartão da frota em **Ações e pendências** deixa de dizer *Programada*. Passa a mostrar **Liberada · antecipada**, **Liberada para o Box X há N d** e o botão **Editar atividade**, para apontar. A fila da oficina marca a linha como **Antecipada** e a ficha da frota mostra a liberação. A frota antecipada **não fura a fila**: a indicação de entrada continua na ordem do início planejado, então ela entra quando houver vaga depois das frotas previstas antes dela. O indicador **Boxes com fila alta** também aparece em Oficina 3D → Fila.

**Limites.** O tempo de liberação vem do término (ou início, nas regras início–início) da última predecessora apontada. O nível de fila alta é um critério simples por quantidade e por dias de espera, ajustável nas metas. **Pular uma predecessora** para a frota não ficar parada por causa do box ainda não existe: é uma regra de execução e depende de decisão da oficina (quem autoriza, com que motivo e o que acontece com a predecessora).

### Curva S e fluxo do box

A Curva S exibe **Frotas atrasadas**, **Frotas em execução**, **Horas vencidas**, **Maior atraso** e **Boxes com fila alta**. A evolução física ocupa a largura da tela, seguida dos comparativos de entregas. **Onde está o atraso** permite alternar entre **Setor**, **Grupo** e **Causa**. A faixa **Fluxo do box** mostra os três boxes com maior pressão e leva à Oficina 3D.

**Oficina 3D → Fluxo do box** (antes *Fila e gargalos*): um cartão por box com o **ocupante** (e o que ele faz), a **fila** na ordem do início planejado (atrasadas primeiro), quem **aguarda liberação** (predecessora) e a ação certa em cada caso: **Entrar** (só para a primeira da fila, com vaga livre), **Registrar saída** e **Mover para o Box X** (frota no box Principal com a próxima etapa liberada). Boxes sem fila ficam recolhidos em uma lista.

**Regras do fluxo do box** (cobertas por `tests/test_box_flow.py` e `tests/test_box_exit.py`):
1. só entra no box a frota com atividade **liberada** (predecessoras cumpridas);
2. a capacidade conta as posições **registradas e as inferidas** pela atividade em andamento: com o box cheio, a entrada manual é recusada e diz quem ocupa;
3. **mesmo box, mesma visita**: se a próxima atividade liberada usa o box onde a frota já está, ela não sai e volta;
4. no box **Principal**, a frota fica reservada até concluir todas as etapas que dependem dele. A tela mostra *Reservado até a etapa N · próxima: etapa M em Box X* e a saída é feita pelo botão **Mover para o Box X**, nunca sozinha;
5. cada frota aparece na fila de **um só box**: o da sua próxima atividade liberada. Sem nenhuma liberada, fica em *Aguardando liberação* no box da primeira pendente.

**Decisões assumidas** (podem ser mudadas): a ordem da fila e da indicação de entrada continua sendo o início planejado; o atraso é medido em dias corridos e horas; a liberação "com ressalva" (entrar sem cumprir todas as predecessoras) **não foi implementada**, por depender de quem autoriza e com que motivo.

**Fora desta versão**: Cadastros em uma seção por vez (a navegação por atalhos continua como era) e o botão *Enviar cobrança*, desenhado na revisão. A **Versão B** (navegação por tarefas) não foi iniciada.

### Apontamento em cartões e Modo TV (V7.0)

- **Iniciar, Pausar, Retomar e Concluir** gravam diretamente. A pausa preserva o início, o percentual e o box. Concluir registra 100% e aplica as regras de saída, permanência e entrada de box. Os horários das ações rápidas são registrados pelo servidor ao receber o apontamento. Durante a espera por conexão, o cartão indica **Aguardando envio**.
- Em **Etapas**, cada atividade tem seu cartão com executantes, prazo, percentual e situação. Use **Apontar avanço** para atualizar percentual e observações. Use **Editar registro** para alterar O.S., executantes, datas reais ou motivo de impedimento.
- **Pendências críticas** reúne frotas com atividades vencidas, sem atualização recente, pausadas ou impedidas. **Onde está o atraso** mostra o setor com mais horas vencidas, o grupo com mais etapas vencidas e a principal causa por horas. Clique em um indicador para filtrar as frotas vencidas.
- **Curva S** tem o gráfico de ponta a ponta e mostra o planejado, o realizado e o desvio. No **Modo TV**, a primeira tela é dedicada ao gráfico, seguida da tela de entregas e dos recortes operacionais.
- O tema escuro é o padrão para novos acessos. O seletor da barra superior mantém a escolha de cada operador neste navegador.

**Boxes** (Oficina 3D → *Fluxo do box*):
- **Quadro de fluxo**: um cartão por box (V6.9.11; na V6.9.7 era uma tabela de quatro colunas). A fila alta aparece primeiro. Dentro do cartão, a frota no box mostra a reserva no Principal ou o prazo da etapa em curso (*Prazo aprovado* ou *Prazo da etapa vencido há…*) e as ações *Registrar saída*, *Confirmar entrada* e *Mover para o Box X*. Boxes sem frota, sem fila e sem impedimento ficam na faixa **Boxes livres, sem fila**. O botão **Só boxes com fila ou pendência** esconde os boxes sem nada a fazer.
- **Planta e quadro com a mesma seleção** (V6.9.11: a planta passou a ocupar a largura toda, acima do quadro, e não fica mais ao lado): escolher o box no quadro, na planta ou na lista **seleciona o mesmo box nos três**, e clicar de novo limpa. A planta 3D e a 2D continuam como antes.
- **Arrastar para registrar a entrada**: arraste a frota da fila até o box. Só o **box da fila dela** aceita a soltura, e só com **vaga livre**; os outros boxes ficam esmaecidos e uma frase diz o que fazer. A entrada **pede confirmação** e recusar não grava. Se a frota arrastada não é a primeira da fila, a confirmação avisa quem está na frente. As regras do servidor continuam valendo (liberação, capacidade, mesma visita e reserva do Principal). O botão **Entrar** continua como alternativa, só para a primeira da fila.

### Responsáveis por grupo (Administração → Cadastros → Responsáveis por grupo)

A tabela lista os grupos de equipamentos do cadastro. Para cada um, informe o **responsável** e, se quiser, um **substituto**. O campo aceita nome livre (gerente, supervisor, quem não usa o sistema) e sugere as pessoas do cadastro de executantes e os nomes de exibição dos usuários. O substituto exige um responsável e precisa ser outra pessoa; grupo sem responsável não é gravado. Os nomes aparecem em **Atrasos por grupo** (Curva S e TV), nos cartões de **Frotas**, na **Ficha da frota** da Oficina 3D, na cobrança de prazos (Modo TV), nos detalhes e no editor da atividade, para saber quem cobrar. **O responsável de uma frota é o do grupo dela** (por exemplo, Motobombas → Wellygton) e vale para todas as etapas, fixo até o Cadastro mudar. O campo Responsável deixou de existir no apontamento; o que já estava gravado nas etapas antigas continua no banco, mas a tela passou a mostrar o responsável do grupo. Um grupo sem responsável mostra "Sem responsável no grupo" e onde definir. Quem tem permissão de Cadastros edita; os demais perfis apenas veem os nomes. A gravação usa o número da revisão (outra pessoa pode ter salvo antes) e cada mudança entra no Histórico de alterações, com a lista antes e depois. Os nomes são texto: se uma pessoa for renomeada no cadastro, ajuste também aqui. Se um grupo deixar de existir no cadastro de equipamentos, o responsável dele sai na próxima gravação.

### Layout e aparência (Administração → Layout e aparência)

Cores do sistema e das cinco situações de avanço, fonte e escala de texto (inclusive a da TV), peso dos títulos, tamanho, traço e cantos dos ícones, densidade, raio dos cantos, sombras, paleta da planta o **tempo de atualização dos dados** (10 a 300 s, padrão de 30 s, vale para todas as telas e para a TV) e as regras do Modo TV (tempo por tela, retomada após uso manual, relógio e barra de progresso). A configuração fica no SQLite, vale para todos e só aceita valores previstos na lista de `layout.py`. O tema claro ou escuro continua sendo escolha de cada pessoa. Os ícones seguem um único conjunto, com o mesmo traço e tamanho em todas as telas.

### Saída automática e fila de entrada

O box acompanha o andamento real. Ao encerrar uma atividade que usa o box onde a frota está, o sistema registra a saída sozinho e avisa na tela. Não há liberação manual a fazer. Nos boxes comuns, a conclusão de uma etapa já encerra a visita. No box do tipo **Principal**, a frota fica até concluir todas as etapas que dependem dele. Uma atividade ainda em andamento para o mesmo box mantém a frota. A saída entra no histórico como **Saída automática do box**, com a atividade que a causou, e aparece na posição da frota como movimentação do sistema. A conclusão só dá saída na visita correspondente. Um término futuro confirmado libera a vaga a partir do horário informado. Na abertura, o sistema confere as visitas antigas cujas conclusões já se efetivaram. Toda frota **entre etapas** aguarda na fila da próxima atividade liberada, mesmo se houver vaga. O sistema nunca registra automaticamente a entrada em outro box, nem na abertura nem na rotina de 30 segundos. Use **Entrar** na fila ou confirme uma movimentação na Oficina; capacidade, classe e permissões continuam validadas. Se a próxima etapa pertence à mesma visita, a frota permanece no box. As posições anteriores e seus históricos não são apagados. A planta continua distinguindo entradas sugeridas por atividade em andamento de entradas registradas. A fila na Curva S tem linhas compactas com acesso direto ao apontamento. O fluxo tem visão resumida e detalhamento ao selecionar um box.

Cada box mostra a **Fila de entrada**: as frotas com atividade planejada para ele que ainda não estão lá, com as atrasadas primeiro, da mais antiga para a mais recente. Frotas que aguardam uma predecessora ou sua defasagem de tempo aparecem marcadas, e as já em outro box mostram onde estão. Em **Ocupação e próximas entradas**, veja a próxima frota de cada box. Os detalhes do box exibem a fila. **Dar saída** continua disponível para casos que o andamento não cobre.

A planta representa as duas fileiras do estudo enviado, com o prédio do PCM, as rampas de lubrificação, os setores e as duas áreas indisponíveis. As proporções são ilustrativas. Os nomes dos boxes e dos blocos aparecem pintados no piso. O box selecionado mostra quem está nele e a próxima entrada planejada. A frota selecionada mostra sua posição, o avanço e as atividades. Os seletores **Localizar box** e **Localizar frota** abrem os mesmos detalhes.

A planta traz o nome de cada posição do croqui. Cadastros existentes e importados recebem um nome padrão quando o nome de exibição está em branco. O vínculo automático usa nomes reconhecidos e posições livres. Posições escolhidas manualmente têm prioridade. Selecione uma posição sem vínculo para usar **Vincular box** ou **Cadastrar box**. O novo cadastro sugere o nome, o tipo e a posição. Informe a capacidade conforme a oficina.

Com permissão de Cadastros, selecione um box e use **Editar aparência do box** para mudar o nome e o ícone. O nome aparece no piso e nos painéis. Em uma baia vazia selecionada, o ícone aparece no piso. Ao selecionar uma frota, use **Ícone da frota** para escolher a ilustração e a família do modelo 3D. **Automático** volta à identificação pelo cadastro. As escolhas ficam no SQLite, com o usuário no histórico, e são preservadas na importação pelo Excel. Os vínculos das atividades e a programação aprovada conservam os identificadores.

Em **Cadastros e administração → Boxes e capacidade**, o formulário também disponibiliza o nome, o ícone e as **Posições na planta**. O mesmo box pode ocupar mais de uma posição física. Cada posição pertence a apenas um box. Boxes sem posição aparecem no seletor e nas tabelas. A paleta do piso (**Tema do sistema**, **Azul**, **Areia** ou **Grafite**) é escolhida em **Layout e aparência** e vale para todos.

### Blocos e animação da planta

A **Visão geral** mostra as três áreas. O **Bloco A** fica à esquerda do prédio PCM, o **Bloco B** fica na faixa central depois do prédio e o **Bloco C** fica no extremo direito. Com o mapa em foco, use **0** para a vista geral e **1**, **2** ou **3** para os blocos A, B e C. O leitor de tela anuncia a área e a quantidade de equipamentos ao mudar de vista.

As placas mostram a frota, o avanço realizado e a quantidade de técnicos atribuídos. **Sem técnico** sinaliza a falta de executante em uma frota em andamento. Passe o ponteiro sobre a máquina, o boneco ou a placa para ver só os nomes da frota apontada. A placa some visualmente e ainda pode receber clique. Cada rótulo curto oferece a matrícula e o nome completo ao passar o ponteiro. Ao sair, a placa reaparece após cerca de 150 ms.

Use **Tab** para consultar os nomes com a placa visível. Pressione **Enter**, clique ou toque uma vez para selecionar a frota. Use dois cliques sobre a máquina ou a placa para abrir a atividade, ou escolha **Editar atividade** nos detalhes. A seleção mantém a placa destacada e os nomes à vista. Clique no fundo da planta, clique novamente no item selecionado, pressione **Esc** ou use **Limpar seleção** para desmarcar. O botão **Nomes** fixa os rótulos de todos os técnicos e começa desativado. No **Modo TV**, o título da vista aparece no canto superior e a apresentação padrão usa só as placas.

A planta respeita a preferência por movimento reduzido. Em computadores sem WebGL, o desenho em Canvas mantém a seleção e a consulta de técnicos por ponteiro, com a placa mudando sem transição.

O giroflex fica vermelho quando o avanço da frota está abaixo do planejamento aprovado e amarelo nos demais casos. Na TV, a planta redesenha sob demanda, com limite de 20 quadros por segundo.

### Verificar a Oficina 3D

Em Linux ou WSL com Node.js 22.19 ou superior, rode o cenário fictício em Chromium. Os pacotes de teste ficam em uma pasta temporária. Na pasta da aplicação, execute:

~~~bash
office_qa_dir="$(mktemp -d)"
npm install --prefix "$office_qa_dir" puppeteer-core@25.18.1 @sparticuz/chromium@153.0.0
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_office.mjs --captures "$office_qa_dir/capturas"
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_plant_editor.mjs  # editor da planta: mover, redimensionar, repartir, excluir e salvar
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_662.mjs  # ordem de entrada, cores da planta, atualização dos dados, setores e Cronograma
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_user_names.mjs  # nomes de exibição dos usuários
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_663.mjs  # filtro de setor do Gantt, avanço físico nas ações, ícones e formatos 3D
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_670.mjs  # Oficina 3D em uma tela: indicadores, quadro de fluxo, cor da planta, detalhes do box e Modo TV
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_680.mjs  # Atrasos por grupo, responsáveis por grupo e filtros do modo TV
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_693.mjs  # horário da predecessora, expediente com confirmação, troca de executantes e telas sem rolagem horizontal
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_round_694.mjs  # cadastros em cartões, horas realizadas no editor e no box
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_costs.mjs  # Painel de custos: planejado, importação com prévia, gráficos, exclusão e telas sem rolagem
node tests/check_costs_logic.mjs  # cálculos do painel de custos (totais, desvio, Pareto, curva); sem navegador
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_box_queue.mjs  # Fila por box, realizadas e pendentes nos cartões, frota antecipada e metas da fila
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_frotas_cartoes.mjs  # cartões, ações diretas, Curva S, Modo TV e responsividade
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_box_drag.mjs  # arrastar com o mouse e atualização automática durante o arrastar (~100 s)
node tests/check_box_queue_logic.mjs  # cálculos da fila por box (espera, nível, totais); sem navegador
node tests/check_fleet_stages_logic.mjs  # etapas da frota (visões, contagens, ordem, horas feitas e por fazer); sem navegador
node tests/check_follow_up.mjs  # regras de follow-up.js iguais às do Python (semáforo, Pareto) e fila offline; sem navegador
~~~

Os roteiros com nomes de versões anteriores documentam a interface daquela entrega. Para o fluxo de apontamento da V7.0, use `tests/check_frotas_cartoes.mjs`.

### Verificar a Curva S e o planejamento

Os testes usam dados fictícios, com separação por perfil. Confirme os comparativos, a grade de concluídas, o arraste para outra semana, o cálculo, a aprovação, a exclusão da programação e a navegação.

~~~bash
OFFICE_QA_DEPS="$office_qa_dir" node tests/check_nav.mjs
~~~

Com o Chromium instalado, informe `CHROME_PATH=/caminho/do/chrome`.

## Painéis e modo TV

- Na **Curva S**, consulte os valores por data com o mouse, por toque ou com as setas após focar o gráfico. No **Gantt**, passe o mouse na barra do planejado ou navegue com o teclado para consultar as atividades e os horários aprovados do dia.
- Em **Recursos e gargalos → Carga por executante**, a coluna **Equipe no período** acompanha as vigências e as cessões do planejamento aprovado.
  As cessões aparecem apenas ao consultar planos antigos que as continham.
- Os painéis consultam os dados a cada 30 segundos por padrão. O Administrador muda esse intervalo em **Administração → Layout e aparência → Atualização dos dados** (10 a 300 s). A atualização reaproveita a visualização quando o servidor indica que os dados são os mesmos. Formulários em edição têm prioridade até serem fechados ou salvos.
- Abra **Modo TV** para ver os painéis ampliados com a hora da última consulta. Cada painel vira uma **sequência de páginas**. A apresentação calcula quantas linhas inteiras de cartões cabem antes de avançar e mostra a parte atual no cabeçalho. Use os botões de navegação ou Page Up e Page Down para avançar páginas. O mouse e o toque também permitem rolar para explorar detalhes. A primeira página da Curva S reúne os indicadores de atraso e operação, o gráfico de evolução física e os comparativos de frotas, atividades e avanço. As páginas seguintes mostram os atrasos por grupo (com a situação por tolerância e as frotas que mais pesam em cada grupo), as causas do atraso, a cobrança de prazos, as frotas em atraso, os atrasos por setor e os equipamentos nos boxes. A Oficina 3D abre o mapa, o fluxo resumido por box e o detalhamento de ativos. Detalhes abertos que excedam a altura da tela podem ser explorados pela rolagem.
- O botão **Filtros** da TV abre o painel com Grupo, Classe, Setor, Frota e Pesquisa. Os filtros valem para a **Curva S**, **Frotas** e **Cronograma semanal**. O **Painel de custos** usa Grupo, Classe, Frota e Pesquisa. A TV começa com os filtros da tela de onde foi ligada. Um aviso **Filtros ativos** fica no topo e o botão mostra quantos filtros estão em uso; **Limpar filtros** volta a mostrar tudo. A **Oficina 3D** mostra sempre todas as frotas, porque exibe a ocupação real dos boxes. Os filtros da TV não alteram os das telas normais. O painel segura a rotação automática enquanto está aberto.
- A rotação automática avança sozinha, usa o tempo por tela definido em **Layout e aparência** e passa por todos os painéis. Ao rolar, clicar ou usar o teclado, ela fica retida por um tempo e o contador no cabeçalho mostra quando volta. Use **Pausar rotação** para fixar a tela, **Tela anterior** e **Próxima tela** para navegar, ou os pontos para ir direto a uma tela. A preferência de reduzir movimento inicia a apresentação pausada. Ligar a TV a partir de qualquer tela abre a primeira seção autorizada da programação. Crie a conta da TV com o perfil **TV / somente leitura**. Na TV os painéis respondem ao clique como na tela normal: **Frotas (N)** de cada grupo, as atividades vencidas do grupo e da frota, o detalhe de cada causa do atraso e **Ver etapas** na cobrança. Cada clique retém a rotação pelo tempo de retenção; a conta somente leitura não vê **Nova data prometida** nem **Apontar**.

**Programação da TV.** Em **Administração → Layout e aparência → Modo TV**, marque as telas que quer incluir e use as setas para ordenar. Salve o layout para aplicar a programação a todos. A apresentação começa pela primeira tela autorizada e respeita as permissões da conta de TV. A lista pode intercalar telas da Curva S, da Oficina 3D, de Frotas, do Cronograma semanal e do Painel de custos. Ative as novas opções na lista para incluí-las na programação. O Cronograma exibe as atividades e os horários aprovados da semana atual. O Painel de custos exibe valores planejados e realizados, desvio e as frotas com maior custo realizado. Em **Usuários e permissões**, marque **Painel de custos** na conta que vai exibir os valores.

**Estrutura do galpão.** A vista 3D inclui pilares, bases, treliças, fechamento traseiro, laterais baixas, cobertura parcial e fachada do PCM. Use **Estrutura do galpão** para alternar a vista neste navegador. A estrutura é esquemática e acompanha o contorno da planta cadastrada.

### Verificar o Modo TV

O cenário de validação confere a primeira página completa e os cartões de altura variável em 1345 × 631, 1280 × 720, 1366 × 768 e 1920 × 1080. Inclui navegação manual, avanço automático, tela cheia e a apresentação do fluxo do box. O roteiro `tests/check_tv.mjs` registra a interface de TV anterior.

~~~bash
CHROME_PATH=/caminho/do/chrome OFFICE_QA_DEPS="$office_qa_dir" node tests/check_tv_pages.mjs
~~~

### TV em outro computador na rede privada

No computador da oficina, use um certificado confiável para o nome interno do servidor. Substitua o IP, o nome e os arquivos PEM pelos valores definidos pela equipe de TI.

```bat
py -3 app.py serve --db dados\oficina.sqlite3 --bind 192.168.1.10 --port 8081 --tls-cert certificados\oficina.pem --tls-key certificados\oficina-chave.pem
```

Na TV, abra o endereço HTTPS do nome interno do certificado na porta 8081. O certificado e o acesso à porta devem ser configurados na rede da empresa. Cadastre uma conta de TV e outro administrador autorizado para recuperação de acesso. **Alterar minha senha** fica no menu da sessão. Administradores podem desativar e reativar contas em **Usuários e permissões**.

## Atualização por Excel

Em **Cadastros e administração**, use **Baixar modelo de cadastros**. O sistema aceita o modelo e as abas de cadastro correspondentes de uma planilha já usada pela oficina. Na importação você pode preencher só as abas e os registros que quer atualizar. Confira os novos registros e as alterações antes de gravar.

| Aba de entrada | Cadastro |
| --- | --- |
| FROTA_MANUTENÇÃO | Identificação, modelo e classe da frota |
| ESTRUTURA_MANUTENÇÃO | Etapas por classe, predecessoras, duração e necessidade de recursos |
| PLANEJAMENTO | Grupo e, quando informados, janela e prioridade da classe |
| PADRONIZAÇÕES_OFICINA | Equipe habitual e matrículas. Use uma equipe por matrícula. |
| BOX SIMULTANEO | Capacidade e vigências dos boxes |
| FERIADOS | Datas bloqueantes do calendário |

Frotas, etapas e recursos usam suas chaves de cadastro para localizar o registro a atualizar. Registros ausentes da planilha continuam no site. Atualizar uma estrutura prepara os próximos escopos. Edite as atividades existentes no Planejamento se a mudança também precisar valer para elas. As versões aprovadas ficam disponíveis na aba **Planejamento aprovado**.

A importação aceita cabeçalhos equivalentes como **Início**, **Início da manutenção** e **Data de início**. É possível informar **Preparação** e **Vínculo do box** na estrutura e **Tipo de box** em **BOX SIMULTANEO**. Marque **N** em um feriado para retirar o bloqueio dessa data. A prévia informa as retiradas antes de importar.

O modelo traz listas **S/N**, formatos de data e número, limites de tamanho e uma orientação em cada coluna. O Excel recusa valores fora do padrão. As colunas opcionais **Preparação**, **Vínculo do box** e **Tipo de box** já estão no modelo. Os nomes das abas e os títulos que o importador lê não mudaram, então planilhas preenchidas no modelo antigo continuam válidas.

**Retirar todos os cadastros** exibe as quantidades, exige confirmação e gera uma cópia do SQLite. A opção retira o cadastro ativo e os cenários de trabalho. Versões aprovadas seguem no histórico. Vínculos de execução, custos, trocas ou ocupação real impedem a retirada em lote.

## Padrões de cadastro

O mesmo nome tem uma única grafia no sistema, venha ele de um formulário, da configuração ou do Excel. O sistema trata maiúsculas, acentos e espaços repetidos como o mesmo nome. Se o nome já existe, ele guarda a grafia cadastrada. Se é novo, usa a grafia mais frequente na planilha e aplica o padrão de caixa descrito em [Padronização de nomes](#padronização-de-nomes).

| Campo | Padrão |
| --- | --- |
| Frota, ID de etapa, equipe, box, matrícula | Até 40 caracteres, sem `\|`, `,`, `;`, `[` e `]`. A frota é gravada em maiúsculas. Duas frotas que só diferem por caixa ou acento são recusadas. |
| Equipamento, sistema, atividade | Até 160 caracteres, com espaços repetidos removidos. Um texto todo em maiúsculas ou todo em minúsculas é ajustado: equipamento em Title Case, sistema e atividade com só a primeira letra maiúscula. |
| Grupo, classe, setor, tipo de recurso, nome de box | Até 80 caracteres. Segue a grafia já cadastrada. Um nome novo entra em Title Case: `CALDEIRARIA` vira `Caldeiraria`. |
| Datas | Digite **DD/MM/AAAA**. O sistema grava AAAA-MM-DD e unifica datas repetidas. |
| Turnos | Digite `07:30-11:30`, uma linha por turno. `7h30 às 11h30` também vale. Horas de 00:00 a 23:59. |
| Executantes | Matrícula separada do nome. O nome é exibido em maiúsculas. |
| Escala | `NxM`, com N dias de trabalho e M de folga, de 1 a 30 cada. `5 X 1` vira `5x1`. Exige o primeiro dia de trabalho do ciclo. |
| Ausências | Executante, tipo (Férias, Atestado médico, Licença, Folga compensatória, Treinamento ou Outro) e período fechado. Duas ausências do mesmo executante não podem ter dias em comum. |

Os formulários mostram um exemplo e o limite de cada campo. Os botões indicam a ação, como **Cadastrar equipamento** ou **Salvar calendário**.

## Padronização de nomes

Setor, grupo, classe, tipo de recurso, equipamento, sistema, atividade e nome de box seguem uma única regra de caixa. Os nomes novos já entram nela, e os nomes antigos mudam quando você pede, em **Cadastros e administração → Padronização de nomes → Revisar nomes**.

**A regra**

- Title Case, com conectivos em minúsculas: `Equipe de Caldeiraria`, `Estrutural/Caldeiraria`, `Pintura e Lubrificação`.
- Siglas de até três letras, códigos com números e marcas já escritas com caixa mista ficam como estão: `CCS`, `TP-02`, `Case IH`, `John Deere`.
- Sistema e atividade usam só a primeira letra maiúscula: `Revisão geral`.
- Em equipamento, sistema e atividade, só um texto todo em maiúsculas ou todo em minúsculas é ajustado. Um texto de caixa mista fica como foi digitado.
- Siglas com quatro letras ou mais, escritas em maiúsculas, são lidas como palavra (`PTAX` vira `Ptax`). A revisão mostra cada troca antes de gravar.

**O que a ação faz**

1. **Prévia.** Mostra cada troca (`CALDEIRARIA` → `Caldeiraria`) com a quantidade de ocorrências e as grafias que passam a ser um só nome, como `MECANICA` e `Mecânica`. Nada é gravado.
2. **Confirmação.** Grava uma cópia do banco na pasta `backups`, ajusta setores, grupos, classes e tipos de recurso em equipamentos, atividades, estrutura de manutenção, equipes, boxes, janelas por classe e cenários salvos, e confere o resultado antes de concluir. Qualquer falha desfaz tudo. Cada alteração entra no **Histórico de alterações**.
3. **Planejamentos aprovados.** Não são alterados. Depois da ação, são lidos já no padrão (o painel **Atrasos por equipe** deixa de mostrar `CALDEIRARIA` ao lado de `Caldeiraria`).

**O que nunca muda**

Frota, matrícula, ID de etapa, ID de equipe e ID de box continuam como estão, porque planejamentos aprovados, apontamentos e histórico se apoiam neles. Equipes e boxes aparecem na tela no mesmo padrão (`EQUIPE MECÂNICA` aparece como `Equipe Mecânica`), sem alterar o cadastro. Nomes de executantes continuam em maiúsculas na tela, no formato `matrícula - NOME`.

**Atenção ao unificar**

Duas grafias do mesmo nome valiam, antes, como nomes diferentes para o motor. `Colheita` e `COLHEITA` nunca se atendiam. Depois de padronizar, passam a se atender, e o planejamento pode ficar diferente. Recalcule o planejamento depois da ação.

A ação é recusada, sem gravar nada, quando há um cálculo em andamento, uma etapa duplicada entre classes que viram a mesma (por exemplo, `REBOQUES` e `Reboques`, ambas com a etapa 1) ou janelas de classe diferentes para a mesma classe. A mensagem diz o que ajustar. Rodar a ação de novo, sem nada novo, não faz nada.

## Ausências e escalas dos executantes

Em **Cadastros e administração → Ausências e férias**, registre o executante, o tipo e o primeiro e o último dia fora. O primeiro e o último dia contam como ausência. Em **Executantes e escalas**, informe a escala de revezamento e o primeiro dia de trabalho do ciclo.

- O executante ausente ou de folga não recebe atividades e não soma horas disponíveis. Uma atividade em andamento pausa nesses dias e continua quando ele volta. Uma dupla só trabalha quando os dois estão presentes.
- A escala conta dias corridos a partir do primeiro dia de trabalho do ciclo. Com `4x2` iniciando numa segunda-feira, o executante trabalha de segunda a quinta e folga na sexta e no sábado. O ciclo seguinte começa no domingo. A regra vale também para datas anteriores ao início.
- O calendário da oficina continua mandando. A escala só retira dias do executante e nunca cria um dia de trabalho. Para escalas que incluem sábado ou domingo, marque esses dias em **Calendário e feriados**. Quem trabalha só de segunda a sexta nesse caso usa `5x2` com início numa segunda-feira. Para dia sim, dia não, use `1x1`.
- A escala vale para todas as datas do cálculo. Para mudar de escala em uma data, ajuste o cadastro antes de recalcular.
- Sem escala, o executante segue o calendário da oficina.
- Os dois cálculos usam os boxes, equipes, executantes, ausências e escalas dos cadastros atuais. Para aplicar mudanças nas definições das etapas, sincronize o escopo e use **Gerar planejamento**. Cada plano aprovado guarda os recursos usados no cálculo.
- No **Cronograma** e em **Recursos e gargalos**, as horas disponíveis por executante e por equipe descontam ausências e folgas de escala. Essas telas leem o plano aprovado, então uma ausência nova aparece depois que o plano é recalculado e aprovado.
- A importação por Excel não traz ausências nem escalas. Elas são cadastradas no site.

## Diagnóstico do cálculo

Antes de gerar o planejamento, o sistema confere o escopo e informa o que o impede de começar. Cada aviso traz o motivo e o caminho para corrigir.

- Ciclos de precedência e predecessoras que não existem no escopo
- Etapas sem equipe habilitada no setor, no grupo ou no período
- Etapas que pedem mais executantes do que qualquer equipe tem
- Empréstimos de equipe com datas ou equipes inválidas
- Frotas sem box compatível com a classe

O motor foi verificado com testes de invariantes: nenhuma equipe, pessoa ou box excede a capacidade, e as precedências e os turnos são respeitados. O resultado do cálculo é idêntico ao da versão anterior para os mesmos dados, e o cálculo ficou cerca de 35 % mais rápido.

## Revisão de conceitos

| Antes | Decisão da reconstrução |
| --- | --- |
| Carga HF04 distribuída com o instalador e modo demonstração com conta fixa | Banco vazio no primeiro uso. Cadastro e usuário são criados na instalação. |
| Dois caminhos de persistência no mesmo pacote, SQLite e PostgreSQL, com guias e scripts próprios | SQLite como único banco. Configuração, transações e backup centralizados. |
| Leitura do planejamento e da Curva S do Excel e rota de exportação sem interface | Excel recebe somente cadastros. Cenários, aprovações, execução e comparativos nascem no sistema. |
| Início e fim preenchidos para cada cenário | O cálculo usa os períodos cadastrados e mostra as datas que conseguiu alocar. |
| Alocação repetia os primeiros nomes de equipes aptas | Entre opções viáveis, o motor prioriza menor utilização planejada sobre disponibilidade. O box também usa ocupação relativa. Prioridades operacionais e restrições físicas continuam sendo respeitadas. |
| O mesmo equipamento podia iniciar atividades simultâneas em dois boxes físicos | As alocações de uma frota usam no máximo um box físico por intervalo. O box principal pode permanecer reservado entre etapas. |

**Backlog físico** é o peso do avanço. **Duração produtiva** é o tempo necessário para programar a etapa. **Esforço programado** multiplica a duração pelo número de executantes. O histórico registra usuário, data e valores antes e depois de uma alteração.

No cadastro da estrutura, informe a duração produtiva em horas. Por exemplo, 0,5 h corresponde a 30 minutos. O modelo Excel indica a unidade de duração no cabeçalho. Os valores da coluna **Duração (dias)** são convertidos pela jornada cadastrada. Com uma jornada de 8 h, 0,5 dia corresponde a 4 h.

Em **Cadastros e administração → Equipes, boxes e calendário → Equipes e executantes**, edite os grupos, as especialidades, as classes aceitas e os **Limites simultâneos por classe** da equipe. Uma equipe pode atender Reboques e Transbordos com a mesma capacidade total. Na planilha, escreva esses grupos na mesma célula, separados por ponto e vírgula. Use `DIVERSOS` para permitir qualquer grupo compatível. Equipes com pessoas e capacidades próprias precisam de identificadores distintos.

No cadastro de cada executante, classifique as classes atendidas como **Principal** ou **Apoio**. Ao escolher o executante de uma etapa, o motor prefere o pessoal principal disponível e usa o apoio se necessário. Se nenhuma classe for marcada, a pessoa segue a cobertura da equipe. Cada matrícula tem uma agenda e pode trabalhar em classes diferentes em horários distintos. A seleção de classes e os limites são preservados na reimportação do mesmo cadastro.

No cadastro de equipes e executantes, as opções incluem o **Setor de origem** das etapas da **Árvore de Estruturas de Manutenção**, as especialidades padrão e as cadastradas na oficina. A especialidade de origem da equipe segue valendo quando está na cobertura da equipe. Um eletricista com Ar-condicionado no cadastro individual, por exemplo, pode executar Elétrica e Ar-condicionado. Com o campo individual em branco, valem todas as especialidades da equipe. Uma classe marcada como **Principal** ou **Apoio** no executante também pode ser atendida fora do grupo habitual da equipe. Permanecem válidos os limites simultâneos e a lista de classes atendidas quando configurada na equipe. A reimportação mantém as especialidades cadastradas.

Na lista de especialidades, **Borracharia** aparece como **Rodante/Borracharia** e **Caldeiraria** como **Estrutural/Caldeiraria**. A simulação reconhece as duas grafias dos cadastros existentes.

A vigência de recurso fica nos **boxes**. O motor usa a equipe habitual e a capacidade nominal cadastradas, respeitando escala e ausências do executante. Vínculos antigos por vigência continuam consultáveis nas versões já aprovadas. Se uma matrícula aparecia em equipes diferentes, revise a equipe habitual antes de simular. Para aplicar a cobertura atual de equipes e executantes, gere uma nova simulação de planejamento e revise antes de aprovar. Os cartões de etapas indicam se o executante veio do plano aprovado ou do apontamento.

O cálculo faz escolhas sucessivas conforme capacidade, especialidade, cobertura de grupo e classe, precedência e prioridade. O executante ou a dupla que inicia uma especialidade em uma frota fica vinculado a ela até terminar todas as etapas da especialidade, inclusive quando há uma etapa de outro setor no intervalo. Na Lubrificação, os executantes continuam vinculados nominalmente à frota e podem atender outras frotas entre as etapas, respeitando as vagas dos boxes e os horários já alocados. Se uma etapa exigir mais pessoas, o motor complementa a formação. Quando houver vaga no box e pessoal disponível, outra frota pode ser atendida em paralelo. No recálculo do saldo, a formação é recuperada dos executantes registrados no apontamento, ou do plano vigente quando o apontamento não informa executantes.

Antes de iniciar a permanência no box principal, o motor exige um box em comum entre as etapas principais da frota. Ao formar a equipe, a escolha considera a disponibilidade nas janelas das etapas seguintes da especialidade. Se uma redução futura de capacidade do box coincidir com ocupação acima do novo limite, o motor tenta novamente com admissão reduzida antes da vigência. Se as frotas já estiverem no box e o excesso persistir, o cenário informa a data e as frotas envolvidas e fica impedido de aprovação.

## Backup e recuperação

Em **Administração → Cadastros → Manutenção da base**, use **Ver armazenamento** para conferir o tamanho do banco, backups e logs desta instalação. Marque backups gerados pelo PCM ou logs rotacionados e clique em **Revisar arquivos selecionados** para conferir nomes e tamanho antes da exclusão. A cópia mais recente de cada tipo, o log em uso e arquivos de origem desconhecida ficam protegidos. A exclusão é registrada no Histórico.

A aplicação cria uma cópia verificada por dia em `dados/backups` enquanto o servidor roda. Mantém 14 cópias diárias por banco. Use `--backup-retention` para configurar a quantidade e `--backup-replica` para indicar uma pasta autorizada em outro disco ou servidor. Mantenha o banco principal em disco local. Confira o sucesso da cópia no arquivo `dados/logs/pcm.log`. O backup diário preserva os dados até o momento da cópia e a fila offline de cada navegador ainda precisa ser enviada ao servidor.

Para criar uma cópia manual ou restaurar uma cópia em outro banco, use os comandos abaixo.

```bat
mkdir copias
py -3 app.py backup --db dados\oficina.sqlite3 --file copias\oficina-copia.sqlite3
py -3 app.py restore --file copias\oficina-copia.sqlite3 --db dados\oficina-restaurada.sqlite3
py -3 app.py serve --db dados\oficina-restaurada.sqlite3 --port 8090
```

Conferência da cópia em [localhost na porta 8090](http://127.0.0.1:8090). Após uma queda de energia, abra o iniciador na mesma pasta e confira o último registro. Cenários interrompidos podem ser recalculados.

Antes de atualizar o aplicativo, reimportar a estrutura da reforma ou limpar o planejamento, crie uma cópia em outro disco e teste a restauração em um banco separado. Confira a safra, a versão aprovada e os últimos apontamentos. Use o comando de backup para copiar o banco em uso, pois uma parte das gravações pode ainda estar no arquivo WAL.

## Tempos reais para a próxima reforma

Em **Administração → Cadastros → Tempos reais por atividade**, use **Baixar tempos reais (Excel)**. O arquivo reúne o último apontamento gravado por etapa, incluindo cadastros arquivados, e mostra a amostra, média e mediana por grupo, classe, etapa e setor. O acesso exige a permissão de Cadastros.

A duração corrida mede o intervalo entre início e fim, incluindo pausas, noites e esperas. A duração aprovada usa horas produtivas do planejamento. Registros em aberto, futuros ou sem horário completo ficam sem duração calculada. Para corrigir um horário, abra **Operação → Frotas**, escolha a frota e a etapa e use **Editar registro**. Depois de salvar, baixe o Excel novamente.

Para rodar os testes do pacote, execute `py -3 -m unittest discover -s tests` na pasta `curva-s`. `tests/test_standards.py` cobre os padrões de cadastro e `tests/test_engine.py` cobre o diagnóstico e as invariantes do motor. `tests/test_followup.py` cobre a tolerância, o apontamento esquecido, as datas prometidas e o Pareto; `tests/test_mail.py` cobre o PDF, o envio por SMTP (servidor de teste local), o agendamento e a senha que não sai do servidor.


### V7.10.7 — Refinamento visual e operacional
- Fila compacta sem miniaturas ou descrições de etapa; edição direta e entrada manual quando elegível. Bloqueadas são identificadas sem integrar a contagem de espera.
- Modo TV exibe a mesma lista completa e todos os boxes, com total, média e maior espera; ações ocultas.
- Detalhamento por box e ativo: atividades encerradas / total da frota, barras segmentadas e descrição da etapa do box; disciplinas também por quantidade.
- Curva física sem preenchimento do desvio ou da área futura; percentuais atuais e cálculo ponderado preservados.
- Nenhuma alteração no servidor, motor, baseline, planta ou banco de dados.

### V7.10.8 — Fila real e ícones proporcionais

- Curva S e Modo TV mostram somente boxes com frotas liberadas esperando entrada. Atividades bloqueadas por predecessoras permanecem no fluxo detalhado, não na fila visível.
- Ícones de frota restaurados usando o cadastro existente; proporção preservada por object-fit: contain. Cartões responsivos, ações sem quebra e nomes longos truncados com título completo.
- Entrada manual, permissões, baseline e cálculo de avanço preservados.

### V7.11.0 — Permanência e liberação de boxes
- Painel de permanência na Oficina 3D e no Modo TV (Detalhamento por box e ativo): dias úteis da visita atual, tempo planejado e excedente. Entradas inferidas e visitas sem referência comparável ficam explicitamente sem medição/meta.
- Fila real com média, maior espera, contagem de atividades e alerta de entrada disponível. Sem mudança da ordem de admissão ou da baseline.
- Saída planejada exibida somente quando a referência existente está vigente e não há atividade vencida; caso contrário, saída a confirmar. Não é uma previsão recalculada.
- Ordenação visual da fila por maior espera ou ordem de entrada: as posições originais e a elegibilidade de entrada não mudam.

## V7.22.0 — Desempenho e segurança

Novo painel administrativo em Administração → Desempenho do servidor. Consulte `SEGURANCA_E_MONITORAMENTO_V7.22.0.md` para métricas, permissões, instalação HTTPS, proteção de dados e backups. Sem alteração do esquema do banco. A criptografia de armazenamento deve ser configurada pela TI; a aplicação não ativa nem verifica BitLocker.

## V7.23.4 — Ciclo de vida TLS
Consulte `CORPORATE_SERVER_V7.23.4.md` para renovação de certificados locais e orientações de atualização.

## V7.23.5 — Instalação limpa e configuração persistente

Coloque a base operacional em `dados/oficina.sqlite3` e execute `PCM_Server.exe` ou `py -3 pcm_install.py`. Consulte `MANUAL_PCM_V7.23.5.html` para a instalação, recuperação automática e migração Direct/IIS. Não distribui banco de demonstração nem configuração ativa.

## V7.24.0 — Central de segurança e continuidade Windows

- Consulte `MANUAL_GERAL_PCM.html` (manual geral completo). Instalação a partir de uma única base PCM em `dados/`.
- `PCM_Server.exe`: iniciador gráfico Windows x64 sem janela CMD, preservando logs. Compatível com pasta local, Área de Trabalho e OneDrive; banco fora da sincronização.
- `py -3 pcm_install.py ativar-inicio` registra a tarefa visível de início após login. `status-inicio` consulta e `desativar-inicio` remove. O início antes de login exige infraestrutura gerenciada, descrita no manual; não instala serviço.
- Administração → Central de segurança: tráfego HTTP de aplicação, sessões, revogação, eventos, exportação e política CIDR opcional. Não monitora outros computadores ou aplicações. Banco operacional e esquema preservados; eventos em SQLite separado.

## V7.24.1 — Instalação limpa e recuperação explícita

`PCM_Server.exe` → Gerenciar instalação, ou `py -3 pcm_install.py reinstalar --confirmar --iniciar`. O banco operacional permanece, sessões são revogadas e configuração de infraestrutura é criada novamente. Configurações anteriores são arquivadas, não restauradas automaticamente. Consulte `MANUAL_GERAL_PCM.html` (seção 9). Logs e política de segurança são preservados; a desinstalação lógica não remove IIS externo, banco, arquivos do projeto ou certificados corporativos.
