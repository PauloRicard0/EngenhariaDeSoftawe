# Histórico de versões

## 16.4.3 — Painel de Layout e Modo TV

- A Administração divide o painel de Layout em **Modo TV**, **Aparência** e **Telas e blocos**.
- O editor do Modo TV prioriza a sequência e a prévia, com seleção de perfil e busca no catálogo. Tempos, seções, limites e acompanhamento de TVs ficam disponíveis sob demanda.
- Ao sair da prévia, o administrador retorna ao editor do perfil com o rascunho preservado.
- Na apresentação, a barra mostra o título do quadro, a navegação e a pausa. Filtros aplicáveis, tela cheia, atalhos, estado dos dados e saída ficam em **Opções**.


## 16.4.2 — Custos e Confiabilidade no Modo TV

- O Painel de custos mostra a Curva S financeira, Grupos e desvios e Equipamentos mais caros no mesmo quadro. A comparação usa o orçamento aprovado do período geral. As opções de visibilidade valem dentro do quadro.
- Confiabilidade reúne Disponibilidade, MTBF e MTTR em um quadro. As programações existentes convergem para uma única entrada de Confiabilidade, com preservação da posição na sequência e dos horários especiais.

## 16.4.1 — Controle do PCM Server e fila lateral

- PCM Server e PCM_Parar reconhecem a instância vinculada à inicialização agendada do Windows. A parada cooperativa aguarda a cópia de encerramento e confirma a saída do supervisor.
- A visão geral mostra o tempo online e o estado do serviço web. O diagnóstico distingue a identificação da instância do teste de disponibilidade da porta.
- A fila por box pode ser recolhida e reaberta na lateral da Planta 3D, na web e na TV.
- Esquema SQLite 22 e protocolo de atualização 1.

## 16.4.0 — Consolidação operacional e entrega final

- Corrige a programação que reativava o atendimento sem reativar sua fila. Suspensão permanece explícita; reativação reconcilia estados legados inconsistentes.
- Retomada/troca de equipe de rotina e centro de custo validam recursos reais sem reprogramar a reserva implicitamente. Reformas continuam independentes das datas da previsão.
- Fila recebe prioridade auditada sem exigir reserva, relógios de episódio/destino/suspensão/impedimento e alternativas de box por capacidade observada. Aptidão individual não é apresentada como admissão simultânea.
- HH de reforma usa turno individual e snapshots por sessão, com fronteira histórica quando calendário, escala ou ausências mudam. Legados sem jornada comprovada continuam identificados como estimativa.
- Curva S principal usa escopo aprovado fixo; extras e consolidado operacional permanecem disponíveis. Desvio financeiro compara somente escopo com referência, separando realizado sem orçamento e conciliação pendente.
- Referência financeira pode ser independente da baseline física, com distribuição explícita e justificativa. Referências aprovadas mantêm imutabilidade e rastreabilidade.
- Confiabilidade explicita população da cobertura, eventos de falha vinculados, coorte do MTTR, metas por grupo/vigência e conciliação com os encerramentos do PCM. Fonte importada e critérios anteriores permanecem disponíveis.
- Permissões exibem delegação e direitos herdados. Novas exceções técnicas têm validade e revisão de dependências; autorizações legadas são preservadas e identificadas.
- Corrige rota do catálogo visual; diagnóstico de carregamento usa inventário derivado das referências locais. Contexto, ações e confirmação de gravação ficam mais claros, sem remover navegações, temas ou funcionalidades.
- Esquema SQLite 22; versão comercial 0.9.0; canal `entrega-final`. Executáveis Windows conservados, sem recompilação. ZIP com raiz `curva-s/`, SHA-256 e manual específico do PCM SERVER.
- **Testes não executados por solicitação do usuário.** Não há relatório de aprovação funcional da V16.4.0. Relatórios anteriores continuam históricos.
- Atualização 21 → 22 pelo Gerenciador de versões com migração em cópia. ZIP sem assinatura corporativa; Central automática exige assinatura e mesmo esquema. Política de assinatura ativa também bloqueia ativação direta e requer procedimento da TI.
- Escopo e limites em [V16.4.0-ENTREGA-FINAL.md](docs/V16.4.0-ENTREGA-FINAL.md); procedimento em [ATUALIZACAO_PCM_SERVER_V16.4.0.html](docs/ATUALIZACAO_PCM_SERVER_V16.4.0.html).

## 16.3.5 — Fila operacional de reformas independente da programação

- Registro próprio da demanda de atendimento por frota, etapa e box, com horário da espera, origem, versão e histórico.
- Inclusão e retirada da fila pelas telas operacionais, sem exigir programação ou alterar presença, apontamento e baseline.
- Integração do retorno após pausa e das transições de etapas, com impedimentos visíveis e entrada física confirmada.
- Exibição e contagens compartilhadas entre Oficina, Frotas e TV; relógio da espera registrado separado das referências da agenda.
- Esquema SQLite 21, com migração da cópia anterior e preservação dos dados existentes; versão comercial 0.8.5.
- Contratos, testes e limites de homologação em `docs/V16.3.5-FILA-OPERACIONAL.md`.

## 16.3.4 — Reformas independentes da programação e gestão operacional

- A programação deixa de bloquear a execução real das reformas por ausência de reserva, janela futura/vencida, reserva retirada ou box apenas previsto. Tarefas cadastradas podem operar mesmo sem baseline. Capacidade física, box técnico obrigatório, presença, dependências, impedimentos, habilitação/jornada e exclusividade real da equipe continuam verificados.
- Retomada com apontamento passa a validar a execução sem recalcular a agenda. Confirmar retorno, suspender/reativar atendimento, retirar reserva, reprogramar e registrar saída física têm responsabilidades e efeitos distintos. A baseline é preservada e nenhuma movimentação ocorre pela simples retirada da previsão.
- Autorizações individuais, inicialmente desativadas, para exceções técnicas, correção de O.S. executada, revisão de conflitos históricos e gestão de atendimento/reservas. Os poderes anteriores de aprovação/programação continuam compatíveis; usuários não são promovidos automaticamente. Escopo e TV somente leitura preservados.
- Ações consistentes nas telas operacionais, reabertura de rotina sem exigir Programação, revisão de equipe acessível, indicação plano/reserva/real e confirmação de impacto no arraste semanal. Componentes, formulários, botões e ações recebem padronização responsiva sobre o design system existente.
- Curva S ganha rastreabilidade por corte/frota/O.S. e conciliação; confiabilidade explicita população, cobertura, exclusões e registros que sustentam os indicadores. Mantida a metodologia de calendário de 24 horas, sem inventar horímetro.
- Diagnóstico PCM Server identifica a instalação, base e estado efetivos e distingue backup de ensaio de recuperação. Telemetria limitada à aba mede API, carregamento, renderização e atualização sem armazenar payloads ou credenciais; ferramenta de medição concorrente usa somente base sintética descartável.
- Esquema SQLite 20 mantido, versão comercial 0.8.4. Executáveis Windows fornecidos preservados. Testes e limites de homologação em `docs/V16.3.4-OPERACAO-E-MELHORIAS.md` e `docs/ACEITE_OPERACIONAL_V16.3.4.md`.

## 16.3.3 — Entrada da etapa selecionada e autorização por usuário

- Corrige a primeira entrada física quando a frota possui execução anterior sem uso de box. A data de referência da baseline permanece separada da programação operacional; reservas explícitas, retiradas, dependências e recursos continuam sendo verificados.
- A confirmação no apontamento informa a etapa e os executantes escolhidos. A admissão não substitui silenciosamente a etapa nem a equipe e devolve motivos concretos quando a entrada não é elegível.
- O editor completo passa a usar a confirmação conjunta de entrada e início, conforme a política operacional. A entrada separada conserva os campos em edição e atualiza a posição confirmada; o salvamento conjunto confere o identificador da posição capturado no formulário.
- Acrescenta **Autorizar entrada excepcional** como permissão individual, desativada por padrão. Administrador pode concedê-la a Gestor com apontamento, mantendo escopo de frotas, justificativa e auditoria. Planejamento, dependências, correção de O.S. executada e sobreposição histórica conservam suas permissões atuais.
- Documenta as restrições por perfil e as propostas de redução de atrito, sem aplicar concessões adicionais às contas existentes.
- TV pareada passa a exigir conta sem permissões operacionais. Sessões de dispositivos conservam somente leitura, inclusive quando uma conta antiga possui permissões de apontamento; a sessão pessoal do gestor mantém seus direitos.
- Esquema SQLite 20 mantido; versão comercial 0.8.3. Consulte `docs/V16.3.3-ENTRADA-E-PERMISSOES.md`, `docs/DIAGNOSTICO_PERFIS_V16.3.3.md` e o relatório canônico de testes. Executáveis Windows originais preservados.

## 16.3.2 — Auditoria, presença física e padronização operacional

- Retirada do box disponível após a pausa e após conclusão com permanência, com explicação de bloqueios por atividades paralelas, presença divergente ou acesso. Execução, posição e programação aparecem separadamente nos pontos de gestão.
- Reforma: validação física compartilhada por movimentação, pausa com saída, suspensão da agenda e substituição. Atividades de recurso genérico sem box fixo também impedem retirada quando em execução; posição antiga e confirmação ausente são recusadas sem gravação parcial.
- Rotina: confirmação de entrada independente do início, ocupação preservada antes do trabalho e saída posterior à pausa sem repetir o impedimento. Etapas paralelas compartilham uma visita; retomada no mesmo box conserva a chegada. Reprogramação/cancelamento não apagam presença física confirmada.
- Interface: confirmação comum com frota, origem, destino e consequência; captura da versão da posição antes do diálogo. Escala explícita de espaçamentos e controles, alvo de toque e legendas cromáticas sem confundir avanço acima de 90% com encerramento.
- Diagnóstico de carregamento atualizado para os módulos locais atuais. Cadastro de turnos, Curva S financeira, conciliação e indicadores de disponibilidade/MTBF/MTTR preservados.
- Navegação: rótulo padrão “Reformas finalizadas” alinhado ao escopo da tela, sem alterar rotas, filtros ou exportações. Prévia de equipes compatível com a confirmação obrigatória do início, sem gravar movimentos ou mudar o payload real.
- Auditoria: inventário integral do pacote de origem, mapa de arquitetura/dependências, diagnóstico por área, plano de ação, design system e sugestões de remoção separadas para aprovação. Nenhuma funcionalidade removida nesta revisão.
- Esquema SQLite 20 mantido, versão comercial 0.8.2. Código e testes novos no pacote; executáveis Windows originais preservados. Validação em navegador/Windows reais continua pendente. Consulte `docs/V16.3.2-FLUXO-FISICO.md` e `docs/auditoria-v1632/AUDITORIA_E_PLANO.md`.

## 16.3.1 — Cadastro de turnos e clareza das dependências

- Administração: nova aba Turnos, com nome, períodos de trabalho, total diário, situação e colaboradores vinculados. Edição central atualiza os horários efetivos dos vínculos; o motor mantém o formato de calendário existente.
- Executantes: seleção de turno cadastrado e prévia de horários, sem repetir a digitação em cada pessoa. Escala, início do ciclo, folgas e ausências continuam separados. Jornadas legadas são preservadas até escolha explícita, e podem ser agrupadas em cadastro com prévia.
- Proteção de dados: IDs estáveis, inativação sem retirar vínculos atuais, recusa de novos vínculos a turnos inativos, preservação do vínculo na importação de executantes e transferência de configuração com catálogo.
- Concorrência: cadastro de pessoas e catálogo de turnos verificam suas revisões em conjunto. O formulário não usa uma impressão digital nova para confirmar uma edição antiga. Reservas afetadas por horários alterados continuam sujeitas à revisão existente.
- Dependências: proteção e liberação apresentadas separadamente, predecessoras por nome e ID e ações de proteção disponíveis conforme seleção. Nenhuma alteração da baseline ou dos critérios de capacidade, posição física e exclusividade de executantes.
- Esquema SQLite 20 preservado. A candidata mantém as correções e os painéis da V16.3.0. Resultados e limites em `docs/V16.3.1-TURNOS-E-DEPENDENCIAS.md`.

## 16.3.0 — Curvas, indicadores da oficina e consolidação

- Custos: Curva S financeira principal, planejado e realizado acumulados no mesmo corte, desvio em R$ e %, orçamento e saldo, comparação por grupo e detalhamento secundário. Conciliação versionada de custos manuais; mudança na importação da mesma frota/O.S. exige revisão e evita soma silenciosa em duplicidade.
- Confiabilidade: disponibilidade, meta, desvio em pontos percentuais, MTBF e MTTR no primeiro nível; comparação por grupo, séries temporais, classificação configurável de motivos e metodologia/cobertura visíveis. Período padrão de 90 dias compartilhado com TV e paginação integral da disponibilidade por frota.
- Interface: tokens de cor/medidas, botões compactos de 36 px e padrão de 40 px, alvos de toque de 44 px, foco e estados, cartões, campos e detalhes consistentes. Rótulos de navegação e títulos em registro compartilhado. Exportações rasterizadas identificadas como imagem.
- Operação: calendário de serviço separado da permanência física, proteção do histórico de equipe, catálogo de causas com código estável, dependências explícitas e paralelismo condicionado aos recursos e à presença única da frota. Apontamento/correção histórica explícitos, com justificativa e revisão de sobreposição. Busca de alternativas com calendário e limites informados.
- Servidor: backup associa o marcador à cópia efetiva; revisões no mesmo intervalo preservam cópias anteriores; recuperação e status consideram a geração da base. Cópia remota separada do supervisor, com prazo finito. Parada e reinício acompanham o progresso do worker.
- Acesso e desempenho: escolhas explícitas de telas respeitadas; estado com cache curto, isolado por base e conta, invalidado por transações e reautenticado na mesma leitura. Removidas importações e atribuição sem uso apontadas pela análise estática.
- Esquema 20: novas estruturas de conciliação e revisão de estado; migração em cópia e verificação de conteúdo crítico. Versão comercial 0.8.0. Executáveis Windows fornecidos mantidos, sem recompilação. Candidata sem assinatura oficial; validação visual em navegador real e Windows permanece necessária.

Consulte [o escopo, a matriz e os limites](docs/V16.3.0-CONSOLIDACAO.md). Resultados canônicos em `docs/resultados/RESULTADOS_TESTES_V16.3.0.txt`.

## 16.2.0 — Integridade operacional (candidata incremental)

- Correção de O.S. auditada, projeção operacional compartilhada, sugestões de equipe, movimentos de rotina na auditoria e ajuste de permissões. Esquema SQLite 18 preservado. Consulte docs/V16.2.0-INTEGRIDADE-OPERACIONAL.md.

## 16.1.1 — Histórico financeiro automático (candidata incremental)

- Reconhecimento do formato de saldo acumulado em três colunas, sem datas ou IDs de lançamento.
- SQLite 18: observações por lote e frota/O.S.; saldo inicial, diferenças, ausências e reimportação sem duplicar saldo.
- Curva realizada observada, histórico por O.S., adequação dos rankings e instruções de configuração.
- Importação da base real verificada em ambiente isolado, migração e recuperação testadas.
- Suíte integral e homologação Windows/ERP ainda pendentes.

## 16.1.0 — Integração financeira e rastreabilidade por O.S. (candidata incremental)

- Esquema SQLite 17: metadados de lançamentos, histórico e referência financeira protegida por versão física.
- Curva de realizado pelas datas financeiras; custos sem data separados da série temporal.
- Conciliação por frota e O.S.; ordens compartilhadas contabilizadas uma vez, sem rateio fictício.
- Importação incremental com identificador estável; snapshot manual explícito; histórico de substituições.
- Validação de O.S. nos caminhos produtivos principais e proteção de vínculos existentes.
- Navegação Financeiro, aprovação de referência, comparação por grupo/etapa e ranking de O.S.
- Regressão direcionada aprovada; suíte integral, navegador, Windows e base real ainda pendentes.

## 16.0.0 — Núcleo operacional (candidata incremental)

- Consulta compartilhada de ocupação, exclusividade e reservas; capacidade na resolução de impedimentos.
- Reabertura de baixa sem impedimento fictício; retorno após impedimento real continua condicionado à liberação.
- Calendário operacional compartilhado e projeção de posições centralizada sem mudar o esquema.
- Prioridades de grupo e compromisso no lote de reformas; impacto de alternativas no servidor.
- Navegação em seis módulos, ações de programação visíveis e exceções operacionais.
- Ensaio de recuperação antes da atualização e diagnóstico local.
- Limites e homologação em `docs/V16-NUCLEO-OPERACIONAL.md`.

# Histórico

## 15.3.1 — 2026-12-01 — Prioridades operacionais (candidata)

- Ordem lexicográfica na admissão integrada e fila: emergência, continuidade, prioridade da classe, compromisso semanal, atendimento principal, espera, apoio.
- A ordem não cancela reservas vigentes, não interrompe serviços ativos e não altera a baseline. A programação futura e o motor de planejamento continuam com seus critérios próprios.
- Ranking recalculado após alocação de equipe; ordem apresentada em Administração e na fila. Prioridades manuais por frota e níveis não emergenciais de rotina são desempates finais.

## 15.3.0 — 2026-12-01 — Consolidação e Integridade Operacional (candidata)

- Primeira entrada de reforma elegível sem reserva semanal; precedências e recursos reais permanecem obrigatórios.
- Capacidade simultânea por equipe e classe no motor de admissão e nos apontamentos; reservas de outras modalidades consideradas.
- Reserva de entrada expira em 30 minutos por padrão (configurável de 5 a 240), sem expulsar a frota do box.
- Retorno de corretiva/preventiva retirada exige resolução explícita do impedimento. Pausar, liberar e retomar exige apontamento, não planejamento.
- Confirmação física e primeiro início em uma única transação quando habilitada e o box for conhecido.
- Administração > Política operacional; configuração exportável; SQLite esquema 16 e baseline mantidos.
- Candidata com validação direcionada, sem assinatura oficial e sem homologação completa no Windows/IIS/navegador.

# 15.2.3 — Cadastro contextual, fila e revisão da aprovação

# 15.2.2 — Programação semanal

Ações visíveis na barra superior e seleção do destino ao adicionar manutenção.

## 15.2.1 — Correção de baixa de rotina

O painel de corretivas e preventivas permite desfazer o encerramento com motivo. A etapa recupera o avanço anterior em pausa e preserva a situação física registrada. Consulte etapas encerradas em Mais ações da Programação Semanal.

## 15.2.0 — Três leituras da confiabilidade

Balanço de horas, Investigação de falhas e Perfil das manutenções na página e no catálogo da TV. Critérios passa a permitir nomes de exibição das categorias de O.S.

## 15.1.2 — Pausadas e reprogramação e quadros compartilhados na TV

Nova aba na Programação Semanal para suspensões e retiradas. A TV utiliza a lista do dia, grade por executante, mapa de ocupação por equipe e quadro semanal da agenda.

## 15.1.1 — Edição das corretivas e preventivas

Em Gerenciar manutenção, o planejador pode revisar equipe, horários e backlog em HH e confirmar o impacto nas sucessoras. A retirada mantém a trilha de auditoria. Etapas em execução admitem pausa, reprogramação do saldo e retomada.

## 15.1.0 — Programação na TV e gráficos de confiabilidade

Layout e Modo TV permite selecionar programação por dia, executante, equipe e quadro semanal, além de ocupação. Confiabilidade inclui gráficos mensais de colunas, página conjunta de MTBF e MTTR, Top 10 de menor disponibilidade, mapa mensal ponderado por grupo e comparação ordenável de equipamentos. As telas são selecionáveis no padrão global e por perfil.

## 15.0.0 — Reengenharia e Consolidação Corporativa (candidata)

A Administração identifica intervalos de executantes abertos após o encerramento e exibe a etapa afetada. A comparação por grupo mostra entregas pendentes junto ao saldo. Antes da primeira carga ou realização, a matriz semanal exibe um travessão. Na Confiabilidade, o último filtro solicitado prevalece. O ensaio de recuperação também confere centros de custo, serviços e correções de movimentação quando presentes.

Consulte [a auditoria e o roteiro de homologação](docs/AUDITORIA-V15.md).

## 14.3.0 — Qualidade e pré-produção (candidata, não homologada)

- MTTR por coorte de falhas iniciadas no período e encerradas até o corte; backlog permanece consulta atual. Composição de O.S. explicitamente distinta da indisponibilidade sem dupla contagem.
- Referência de início/término por grupo exige cobertura integral das atividades no recorte.
- Gantt gerencial por grupo: janela aprovada e período observado de execução, sem alterar agenda ou baseline; matriz semanal de desvio físico e capacidade útil vs reservas vigentes.
- Perdas registradas com participação acumulada; classificação visual compartilhada e estilos de impressão dos novos gráficos.
- Justificativa de correção histórica não substitui autorização específica de antecipação no primeiro início da reforma.
- Testes adicionais de revisão concorrente, exclusividade e recuperação de cópia sintética. Esquema SQLite 16 mantido. Homologação real pendente.

## 14.2.0 — 2026-11-30 — Fechamento geral (candidata)

- Resumo Geral: planejamento e desvios por grupo substitui conclusão por grupo, sem criar navegação redundante. Datas da baseline, quantidades planejadas e reais até o corte, pendências específicas e avanço físico da API da Curva S.
- Modo TV: paginação responsiva dos grupos, preservando o controle de visibilidade do administrador.
- Confiabilidade: componentes, cores, hierarquia, gráficos e exportação PDF alinhados ao restante da interface; sem mudança de fórmulas.
- Narrativa visual: resultado, tendência, explicação e detalhe; gráfico divergente por grupo, composição de horas, utilização de recursos e revisão das prioridades dos KPIs.
- Checklist de aceite em docs/V14.2.0-FECHAMENTO.md; esquema 16 preservado. Homologação em produção pendente.

## 14.1.2 — 2026-11-30 — Navegação direta (candidata)

- Todas as páginas autorizadas são links diretos no menu, sem Mais opções; abas quebram linha.
- Administrador controla a visibilidade global das páginas; Administração e Layout ficam protegidos contra ocultação. Ocultar não revoga acesso direto nem modifica a TV. Preferências anteriores preservadas.
- Regras de confirmação e substituição de executantes mantidas. SQLite 16, executáveis preservados.

## 14.1.1 — 2026-11-30 — Refinamento de interface (candidata)

- Apontamentos de reforma, corretiva e preventiva sem saldo manual, observações, conferência de HH e bloco de responsável. Registros existentes permanecem; as classificações e autorizações de dependência continuam no fluxo específico, com justificativa obrigatória. O campo genérico de justificativa de correção histórica deixa de aparecer no apontamento comum.
- Mais opções com ícone, indicador de expansão e sem contador.
- TV: eventos passivos de mouse/roda/toque não renovam a pausa temporária. Botões de controle e navegação explícita permanecem. Atualização normal não pausa por filtros comuns ou painel de consulta sem edição; mantém proteção durante alteração de formulário, arraste e gravação.
- Ranking de confiabilidade com cartões próprios no painel interativo, responsividade por largura, destaque do indicador selecionado e zeros distintos de ausência de dados. TV mantém ranking paginado.
- SQLite 16, versão comercial e executáveis preservados; candidata não assinada, homologação integrada pendente.

## 14.1.0 — 2026-11-30 — Consolidação operacional (candidata)

- Registro compartilhado de ocupação real dos executantes e validação de conflitos entre reforma, rotina e centro de custo; preservadas as demais validações transacionais.
- Dependências de reforma: proteção obrigatória por vínculo, antecipação flexível e paralelismo aprovado com justificativa e auditoria. Mantidas as regras início-início e defasagens; a baseline não muda. Não classifica automaticamente riscos técnicos.
- Painel comum Gerenciar manutenção com resumo e comandos por modalidade/estado; integrado a programação, frotas e oficina. Editores transacionais existentes são reutilizados.
- Diagnóstico somente leitura: conflitos de recursos, cronologia, encerramento, saldo, impedimento, escala e divergência física.
- SQLite 16, executáveis preservados. Sem assinatura corporativa; homologação integrada pendente.

## 14.0.1 — 2026-11-30 — Correções operacionais (candidata)

- Modo TV de confiabilidade: sem redução global de zoom; indicadores, grupos, ranking e séries em blocos pagináveis.
- Programação: apontamento de reforma usa o escopo operacional, inclusive atividades sem reserva na semana.
- Corretivas/preventivas: acesso à edição cadastral em qualquer estado não cancelado, com auditoria e preservação dos apontamentos.
- Reforma: acesso explícito à liberação excepcional de predecessoras, com justificativa, autorização e confirmação da equipe; baseline e restrições de segurança mantidas.

## 14.0.0 — 2026-11-30 — Consolidação técnica, fase 1 (candidata)

- Corrigido: validação cronológica comum de execução e encerramento; dados históricos somente com data continuam aceitos.
- Corrigido: enquadramento HTTP rejeita comprimentos ausentes, duplicados ou ambíguos e Transfer-Encoding não suportado; fecha conexões inválidas.
- Corrigido: integridade referencial exigida na verificação de backup/restauração.
- Alterado: cópia por cliente do cache fora da trava; classificação explícita de operações de consulta e simulação com rollback.
- Atualizado: manual de programação, versão e documentação de homologação.
- Limites: consolidação parcial, sem reescrita completa dos motores e telas, sem mudança de esquema, sem homologação em Windows/IIS, navegador e base real. Executáveis preservados, ZIP sem assinatura corporativa. Consulte o relatório direcionado.

## 13.2.1 — Correções da auditoria operacional

No quadro semanal, corretivas e preventivas podem ser reprogramadas por arraste ou por data. Reformas em espera passam a ter linha de grupo mesmo antes da primeira reserva. No celular, a agenda abre no dia do turno. Use Mais ações para exportar ou programar lote. No Resumo, abra o grupo em atraso para consultar as frotas. O menu da conta permite conferir arquivos de recuperação por identificador de envio.

## 13.2.0 — Evolução integrada (candidata)

- Fila IndexedDB transacional, migração preservando a origem e exportação de recuperação.
- Validação compartilhada de avanço e encerramento também em centro de custo.
- Indicadores de decisão, cobertura e sensibilidade de previsão, inspeção de box e operação móvel.
- Destaque de destino do arraste, suspensão de atualização automática durante interação e comparação de horários.
- Otimização de indexação da projeção e proteção de fechamento SQLite.
- Esquema 16 mantido. Candidata, não homologada. Ver documentação para limitações.

## 13.1.3 — Estabilização, integridade e segurança (candidata)

- Fila offline: migração compatível para um único registro atômico, sem descarte automático dos recusados; falhas de armazenamento e sessão preservam os dados. Confirmação de descarte e indicação de fila corrompida. Web Locks em navegadores compatíveis.
- Backlog: filtros por escopo na consulta e na amostra; conflitos de reserva não exibem identificadores de frotas concorrentes nos caminhos revisados.
- Reprogramação: token de prévia obrigatório na API de rotina e na reserva convencional de reforma. Mantém versão/revisão e validação transacional.
- Validação da ocupação física em reservas que abrangem o dia corrente, mesmo iniciadas anteriormente; conclusão técnica antecipada considerada na predecessora de rotina.
- HTTPS obrigatório para API remota de produção; HTTP local de diagnóstico e homologação isolada explícita continuam disponíveis.
- Central de atualizações exige chave Ed25519 confiável externa e assinatura válida. O ZIP candidato não tem assinatura corporativa.
- Quadro semanal distingue quantidade de atividades concluídas de avanço físico; testes de agenda e TV atualizados. Adicionado teste integrado de arraste para homologação.
- Esquema 16, executáveis Windows originais e baseline preservados. Comercial 0.5.3. Consulte docs/V13.1.3-ESTABILIZACAO.md para limites e procedimentos.

## 13.1.2 — Correção de datas no arraste da programação

- Arrastar uma etapa usa a data exata da coluna e a identidade da etapa, não a data inicial de toda a frota ou ordem.
- Prévia validada e confirmação explícita; etapas sucessoras podem ser ajustadas conforme dependências.
- Bloqueio de datas anteriores a hoje, continuação de etapa e troca indevida de grupo.
- Sem migração de banco.

## 13.1.1 — Apontamento de rotinas e quadro por grupo

- Editor de apontamento de corretivas/preventivas com identificação, progresso, saldo, impedimento e conclusão com confirmação física.
- Quadro semanal e TV: grupos de frota nas linhas, datas nas colunas, preservando cartões recolhíveis e exportação da página.
- Confiabilidade: tendências de disponibilidade, MTBF e MTTR, distribuição e ranking reunidos no painel.
- Sem migração de banco.

## 13.1.0 — Inteligência operacional (candidata)

- Busca de alternativas na reprogramação de etapas de reforma e rotina, com prévia e confirmação.
- Previsão de entrega por frota e grupo, baseada na projeção de reservas vigentes, sem alterar a baseline.
- Estimativa condicional da primeira vaga por box e diagnóstico de inconsistências para administração.
- Validação compartilhada de avanço e encerramento; serviços de persistência permanecem separados.

## 13.0.3 — Quadro recolhível e exportação da página (candidata)

- Cartões por frota e dia recolhidos inicialmente; expansão individual e preservação de abertura na atualização da agenda.
- PDF e PowerPoint capturam a visualização vigente, com filtros, indicadores e detalhes abertos, sem modelo corporativo pré-definido.
- Exportação local visual paginada, com repetição dos cabeçalhos; os arquivos são imagens, não objetos de edição.
- CSP permite imagens data: exclusivamente na diretiva img-src; demais restrições preservadas.
- Corrigida faixa de responsividade da TV de 720 para 700 px, conforme padrão do projeto.

## 13.0.2 — Quadro semanal por dia e frota (candidata)

- Exportação PDF/PowerPoint em menu compacto com ícones.
- Quadro operacional agrupado por dia e frota, atividades em ordem de horário, ações individuais mantidas.
- Modo TV: quadro semanal por dia, somente leitura; reaproveita a tela de cronograma já configurada.
- SQLite 16 sem migração.

## 13.0.1 — Consolidação operacional (candidata)

- Editor de avanço compartilhado, retomada de etapas compatíveis, prévia de cascata, módulos opcionais e série mensal de disponibilidade.
- Validações físicas compartilhadas e atualização localizada da agenda em interações compatíveis.

## 12.6.27 — Exportação PDF da programação semanal

## 13.0.0 — 2026-11-30 — Simplificação operacional (candidata)

- Retomada de rotina sem reserva prévia, com validação ao horário real e preservação do compromisso.
- Retomada de uma etapa de reforma suspensa com cálculo automático do saldo quando necessário, encerramento explícito do impedimento e confirmação da entrada.
- Reprogramação de rotina com cálculo de término e cascata consentida; retirada de reserva fixada com confirmação.
- Equipe de reforma preenchida por referência, mantendo confirmação e validação real.
- 12 rotas prioritárias; demais rotas autorizadas acessíveis em Mais opções. Três camadas prioritárias na oficina; demais preservadas.
- Resumo executivo sem rosca redundante na operação; análises complementares recolhíveis. Distribuição de confiabilidade em barras.
- Exportações PDF e PowerPoint mantidas em menu único; SQLite esquema 16 preservado.
- Escopo parcial: ver docs/V13-SIMPLIFICACAO.md para limites e homologação pendente.

- PDF A3 paisagem da semana selecionada, com filtros da agenda, equipe, executantes, horários, O.S., modalidade, situação, folgas e HH; aderência por grupo e setor. Sem dependências adicionais.
- PowerPoint preservado. SQLite 16 sem migração.
- Validação direcionada com cópia do backup real, sem alteração do original; candidata à homologação.

## 12.6.26 — Execução operacional de corretivas e preventivas

- Horário programado ultrapassado não impede início por si só: validação no instante real, fila, box, escala, habilitação, reservas e exclusividade. Compromisso original preservado e saldo projetado.
- Apontamento de avanço, saldo e impedimento em um único diálogo; conclusão com escolha de permanência ou saída. Edição de atividade/O.S. em andamento sem alterar datas, recursos ou avanço registrado.
- Fila de rotinas utiliza a mesma estrutura visual da reforma e permite iniciar diretamente após confirmação, quando admitida. Permanência usa previsão operacional quando disponível.
- Preserva rolagem da programação, da grade e do painel; evita atualização automática durante edição e diálogos. Menos ações simultaneamente visíveis.
- SQLite 16, sem migração nova. Candidata para homologação: testes direcionados, sem base operacional real nem suíte completa.

## 12.6.25 — Disponibilidade da frota ativa

- Cobertura de importação confirmada e vigência individual para calcular disponibilidade registrada.

## 12.6.24 — Fila dos boxes

- Organização dos cartões de corretiva e preventiva em colunas estreitas.

## 12.6.23 — Apoio à decisão na oficina

- Comparação de janelas, conferência de recursos e passagem de turno com dados do escopo do usuário.

## 12.6.22 — Recursos e programação da oficina

- Revalidação da execução, retirada de frota na programação, troca da fonte de importação e diagnóstico do processo de planejamento.

## 12.6.21 — Fontes de confiabilidade na Administração

- Administração → Integrações → Confiabilidade: importação manual de O.S., critérios e configuração da fonte automática com frequência de busca. A consulta administrativa carrega apenas os metadados.

## 12.6.20 — Ranking único de confiabilidade na TV

- O Top 10 aparece na tela dedicada da TV. O resumo exibe os indicadores, a disponibilidade por grupo e a distribuição das manutenções.

## 12.6.19 — Desempenho da programação e grade móvel

- Índices locais por executante e dia na programação e na ocupação. Colunas fixas compactas em celulares e foco de teclado na grade semanal.

- Entrega de arquivos estáticos com menos consultas ao sistema de arquivos por requisição.

## 12.6.18 — Exportação única, HH por equipe e aderência

- PowerPoint corporativo único; remove atalhos de CSV/Excel da programação. Cada matriz contém uma equipe, HH e ocupação da equipe inteira. Aderência por grupo/setor, motivos e desvios com prazo original.
- Confiabilidade: tipografia, cores e textos compactos; cálculo preservado.
- Candidata à homologação; SQLite 16 preservado.

## 12.6.17 — Confiabilidade e exportação corporativa

- Confiabilidade: períodos 7/15 dias, filtros de exclusão por grupo no painel e na sessão TV, falhas, MTBF/MTTR em horas, rosca por horas de O.S., ranking com divisórias e ajuste ao quadro TV.
- PowerPoint corporativo: HH disponíveis, ocupadas e livres acima da matriz; cabeçalho diário com ocupação; colunas equipe e executante; reservas fora do filtro não aparecem como livres.
- SQLite, reservas e motor de planejamento preservados. Candidata a homologação.

## 12.6.16 — PowerPoint corporativo por executante

Terceiro modelo de exportação, com matriz por equipe e semana civil, ocupação individual no recorte, folgas, reservas por janela e paginação de descrições longas. Mantém os modelos existentes, os filtros e o esquema SQLite 16.

## 12.6.15 — Exportação PowerPoint da programação semanal

Exportação local em PPTX 16:9, com seleção de período (semana selecionada, próxima semana ou até 62 dias), conteúdo, filtros e modelos gerencial e operacional. Gráficos e tabelas editáveis, paginação automática; não altera dados nem esquema SQLite. Capacidade, compromissos originais e conflitos de horário usam projeções da agenda.

## 12.6.14 — Confiabilidade gerencial

Modelo 01 de confiabilidade: quatro KPIs, disponibilidade por grupo de cadastro, Top 10 alternável (menor disponibilidade, menor MTBF, maior MTTR), distribuição por quantidade de O.S. e histórico individual no recorte. Somente frotas cadastradas com evidência no período entram no cálculo; O.S. externas são preservadas. Sem migração do SQLite. Modo TV usa o painel executivo.

## 12.6.13 — Programação semanal

Consulta da oficina ao vivo acima dos indicadores nas três visões. Percentuais por equipe na escala do texto da grade.

## 12.6.12 — Confiabilidade

Top 10 de disponibilidade por equipamento no período filtrado, com meta e parada acumulada.

## 12.6.11 — 2026-11-29 — Oficina e programação

Programação semanal com detalhe de conflitos por frota, ocupação de HH, legibilidade de equipe, destinatários e retirada física. Histórico periódico em horas e retenção diária em cópias.

## 12.6.10 — 2026-11-29 — Reservas e execução entre modalidades

Controle de técnicos ativos em centros de custo, rotina, admissão e reforma. Início de CC dentro da janela produtiva. A grade mostra a origem das reservas quando o aprovado ainda é usado. Revisão de jornadas, documentação e códigos de recuperação. Esquema SQLite 16.

## 12.6.9 — 2026-11-29 — Jornada individual dos executantes

Em Administração → Executantes, edite a matrícula e informe os períodos produtivos da jornada, um por linha. Deixar a jornada vazia aplica os horários da oficina. Almoço e descanso são as lacunas entre períodos do mesmo dia. A escala 5x1 precisa do primeiro dia trabalhado. Dias fechados, feriados e ausências bloqueiam reservas. Uma dupla só trabalha na interseção das jornadas. Revise reservas futuras e recalcule o planejamento após alterar uma jornada.

## 12.6.8 — 2026-11-29 — Programação e painel de frotas

Na programação, selecione uma reforma e use Abrir frota no painel. Em Frotas, consulte a ficha pelo passaporte e registre a liberação na seção de prontidão. A aderência compara atividades devidas no prazo original. A ocupação mede intervalos produtivos, limita vagas simultâneas e sinaliza o excesso. A escala individual define os dias do ciclo dentro do calendário da oficina. Os intervalos horários são comuns aos executantes.

## 12.6.7 — 2026-11-29 — Retificação de datas, cronograma e relatórios (candidata)

- Compara os efeitos da retificação antes de gravar, revalida a confirmação e atualiza o saldo operacional quando há janela válida. Registra divergências para o PCM e conserva a referência aprovada.
- Exibe plano aprovado, agenda vigente e realizado no Gantt. Oferece consulta das reservas em lista por toque e teclado.
- Configura sete relatórios por destinatário, função, equipe e abrangência. Suprime as assinaturas legadas sem escopo explícito e controla repetição por edição e destinatário.
- Guarda a senha SMTP fora do SQLite. Migra a configuração existente na primeira abertura sob a conta do serviço.

## 12.6.6 — 2026-11-29 — Aderência acionável e resumo dos e-mails (candidata)

- Comercial 0.3.6; esquema 16 e protocolo 1 preservados.
- Removido: texto explicativo longo da Aderência (extras, cancelamentos, HH…).
- Adicionado: em cada compromisso da Aderência, "Editar atividade" (reforma) ou "Abrir etapa da ordem" (corretiva/preventiva) e "Ver na programação" (vai à semana do prazo); em E-mails e relatórios, quadro "Quem recebe o quê" com cada destinatário, os envios marcados, dia/hora, grupos e o conteúdo de cada relatório.

## 12.6.5 — 2026-11-29 — Oficina 3D mais limpa e apontamento sem sair da planta (candidata)

- Comercial 0.3.5; esquema 16 e protocolo 1 preservados.
- Adicionado: na frota selecionada da Oficina 3D, "Apontar etapas aqui" abre o painel de etapas ao lado, sem ir para Frotas ("Abrir em Frotas" continua).
- Removido: consulta de trajetória física (Oficina 3D e passaporte); botões de blocos e câmeras da planta (Bloco A/B/C, Operação ao vivo, Isométrica, Superior, Percorrer blocos — atalhos 0–9 continuam); passaporte resumido e sequências geral/no grupo do painel da frota.
- Alterado: "Tempos registrados por atividade e box" e "Mapa de capacidade e liberação" começam ocultos na Oficina 3D (reexibíveis em Layout ou Personalizar esta tela).

## 12.6.4 — 2026-11-29 — Programação da equipe: colunas fixas em verde (candidata)

- Comercial 0.3.4; esquema 16 e protocolo 1 preservados.
- Alterado: cabeçalhos e colunas Equipe/Executante no verde Maity com texto branco (Programação da equipe, Cronograma aprovado e Ocupação por equipe); a carga "0/8 h · 0%" saiu das células e fica só no cabeçalho do dia; cabeçalho da Ocupação por equipe fixo ao rolar, sem sobrepor a primeira linha.

## 12.6.3 — 2026-11-29 — Personalizar esta tela, catálogo completo, Modo TV e impressão revisada (candidata)

- Comercial 0.3.3; SQLite esquema 16 e protocolo 1 preservados (nada novo no banco; layout salvo continua compatível).
- Adicionado: "Personalizar esta tela" (Administrador) — exibir/ocultar, título, largura e ordem dos blocos por perfil direto na página, com "Ver como este perfil"; telas de TV "Confiabilidade", "Equipamentos críticos" e "Ocupação geral da semana"; programação da TV em lista ordenada (arrastar, ↑ ↓, tirar, tempo por tela) e pré-visualização por perfil que preserva o rascunho; verificação automática de catálogo, impressão, edição e TV (`check_layout_print_browser.py`).
- Alterado: catálogo de blocos cobre todas as páginas do menu (Confiabilidade, Programação semanal, Cronograma aprovado, Planejamento, Recursos, Saúde do servidor e outras), com seletores corrigidos ("Términos físicos até hoje", legenda da agenda); Central de segurança incorporada à Saúde do servidor; grade "Programação da equipe" e Cronograma aprovado com equipe e executante no mesmo tamanho e sem listras; eixos dos gráficos de Confiabilidade sem rótulos encavalados.
- Corrigido (impressão): grade da equipe sobrepondo o conteúdo seguinte; cartões da agenda, KPIs clicáveis, alertas de ocupação e frotas da fila sumiam do papel; tabelas quebrando datas e números; "no-print" sem efeito fora da Oficina 3D; gráficos separados do título; marcações do Gantt ilegíveis; listas recolhidas imprimindo páginas de títulos.
- Corrigido: Enter cancelava os diálogos de texto (agora confirma); aviso de alterações não salvas cobria o botão Salvar do Layout; saída da TV podia travar esperando a tela cheia.
- Detalhes em `docs/historico/notas/PCM_V12_6_3.md`.

## 12.6.2 — 2026-11-29 — Fonte automática do OneDrive, centro de custo, dias sem execução e ocupação geral (candidata)

- Comercial 0.3.2; SQLite esquema 16 e protocolo 1 preservados (tabelas aditivas `cost_center`, `cc_service`, `data_source`; sem migração).
- Adicionado: fonte automática das planilhas de O.S. e de custos (pasta sincronizada do OneDrive ou link de compartilhamento; intervalo ou horário diário; importa só quando muda; status, erro orientado e "Buscar agora"); serviços em centro de custo com cadastro de centros, validação de executantes e ciclo iniciar/avanço/concluir/cancelar, refletidos na agenda da rotina e no planejamento da reforma; dias sem execução em etapas de vários dias (manuais ou pelas folgas dos executantes), também no cálculo do término pelo backlog; gráfico "Ocupação geral da semana" com definições; na Confiabilidade, composição do tempo parado por tipo, mapa de criticidade MTBF × MTTR e mapa de calor mensal dos críticos.
- Alterado: disponibilidade, MTBF e MTTR por mês passam a linha com pontos fora da meta destacados; reprogramação de saldo e deslocamento automático descartam pausas antigas (nova janela contínua, pausa original registrada); acentos de "indústria", "prédio", "balança" e "fábrica" na padronização.
- Detalhes, limites e ideias de visuais a partir do PBIX em `docs/historico/notas/PCM_V12_6_2.md`.

## 12.6.1 — 2026-11-29 — Confiabilidade, padronização geral, teste de e-mail e exportação por equipe (candidata)

- Comercial 0.3.1; SQLite esquema 16 e protocolo 1 preservados (tabelas aditivas, sem migração).
- Adicionado: Gestão → Confiabilidade (importação da planilha de O.S.; MTBF, MTTR, disponibilidade com meta, backlog, Pareto de causas e sistemas, ranking e oficinas; critérios configuráveis; O.S. simultâneas sem dupla contagem); teste de e-mail passo a passo com dicas, envio de teste para qualquer endereço e prévia do conteúdo; visão "Por equipe" e exportação Excel da ocupação semanal (uma aba por equipe); backlog (HH) e executantes previstos na etapa com cálculo do término pelos turnos e sugestão pela mediana; ícones próprios (enviar, renomear, trocar, excluir) e formatos 3D próprios (base, cor e proporções); "Retirar" por classe.
- Alterado: padronização de nomes passa a cobrir colaboradores e nome de exibição das equipes, com acentos das palavras conhecidas e exceções lembradas; grade semanal mostra "Equipe" (nome de exibição) no lugar de "Setor"; equipe ganha o campo Nome de exibição.
- Detalhes, respostas sobre corretiva × reforma e limites em `docs/historico/notas/PCM_V12_6_1.md`.

## 12.6.0 — 2026-11-28 — Central de Administração, contas, backup e PCM Server (candidata)

- Comercial 0.3.0; SQLite esquema 16 e protocolo 1 preservados (extensões aditivas, sem migração). Instalável pela Central de atualizações a partir da 12.5.5/12.5.6.
- Corrigido: login diferenciava maiúsculas/espaços; instalação nova sem caminho para o primeiro administrador; sem recuperação de senha; supervisor desistia para sempre após 3 quedas espaçadas; encerramento podia travar; réplica diária trocava a identidade do banco; 17 testes Python e 12 verificações de navegador vermelhos; barra da TV sem cronograma para perfis de consulta.
- Regras: R1 — concluir não move a frota; "Concluídas, aguardando retirada do box" com prazo de alerta (Metas). R2 — baseline com nomes para Administrador, Planejador e Encarregado; sem nomes para Gestor e TV; Planejador vê o Cronograma aprovado.
- Adicionado: Central de Administração (navegação por grupos, endereço por área, Zona de perigo), contas com último acesso, senha temporária com troca obrigatória, códigos de recuperação, TVs pareadas por código, sessão deslizante, bloqueio persistente por conta, Saúde do servidor, Decisão do dia, etiquetas QR por frota, verificação antes de iniciar no PCM Server, contas de administrador no PCM Server, motor de cópias com catálogo, retenção avô-pai-filho, cópia só com alteração e ensaio de restauração semanal, snapshot antes de migração no próprio arquivo, cadastros por seção, histórico de cadastros por diferença.
- Alterado: PCM Server em quatro áreas; menu da conta no topo; verde Maity nos dois temas; sem listras em cartões e tabelas comuns; safra uma vez no topo; barra inferior no celular; Custos e materiais em Gestão; Sistema dentro de Administração.
- Removido: três lançadores .cmd duplicados, rotina de cópia horária sem uso, cópia diária paralela do app sob supervisor, índice duplicado, atalhos "Minha área de trabalho".
- Limites: sem teste em Windows/IIS real; cadastros ainda em documento JSON (sem normalização de esquema); CSS legado não reescrito. Detalhes em `docs/historico/notas/PCM_V12_6_0.md`.

## 12.5.6 — Agenda compacta, ocupação e fluxo de boxes (candidata)

- Comercial 0.2.1; SQLite esquema 16 e protocolo 1 preservados.
- Corrige grade operacional que era transformada em cartões pela responsividade; restaura filtros, limpar filtros e Esc; compacta quadro semanal e cartões.
- Ocupação por executante/dia, HH deduplicadas por intervalo de turno e recorte dos técnicos, com aviso de sobreposição e fora da escala; reservas ocultadas continuam ocupando recursos.
- Fila mostra somente boxes com espera real; permanência compacta, com visitas físicas e serviços separados. Modo TV conserva rolagem automática em excesso de conteúdo e filtros independentes.
- Consulte `docs/historico/notas/PCM_V12_5_6_REVISAO.md` para limites e testes.

## 12.5.5 — Modelo relacional, gêmeo digital, passaporte e filtros TV (candidata)

- Comercial 0.2.0; esquema 16; ativação por migração em cópia separada via Gerenciador de versões.
- 28 projeções relacionais indexadas, módulos HTTP/catálogo separados e consulta de passaporte autorizada por frota.
- Camada operacional de capacidade, fila, previsões e liberação na planta existente.
- Filtros do Modo TV restaurados; mantém a ocupação física completa no escopo permitido.
- Limites e procedimento em `docs/historico/notas/PCM_V12_5_5_EVOLUCAO.md`.

## 12.5.4 — Agenda operacional PDF e atualização HTTP (candidata)

- Comercial 0.1.0; técnica 12.5.4; identidade pcm-maity, esquema 15 e protocolo 1 preservados.
- Corrige verificação Direct HTTP; manifesta versão ativa na central.
- Três visões integradas conforme o PDF: executantes, quadro semanal, central diária. Capacidade, filtros, detalhes em contexto, fila de reforma e intervalos de turno.
- Destaca critérios de alternativas validadas; preserva baseline, validação de reservas, permissões e concorrência existentes.
- Candidata não homologada em Windows/IIS; consulte docs/historico/notas/PCM_V12_5_4_AGENDA_PDF.md.

## 12.5.3 — Agenda em Operação e conclusão exclusiva da reforma

- Agenda operacional transferida para Operação, mantendo permissões e rota.
- Manutenções finalizadas exclui ordens de rotina explicitamente.
- Diagnóstico da fila e da Curva S com backup real, sem mudar a metodologia da Curva S.

## 12.5.2 — TV separada e conclusão por grupo (pré-homologação)

- Fila por box e Permanência por box voltam a ser duas telas independentes no Modo TV, com duração e seleção próprias. Cada tela usa toda a largura, sem subdivisão em páginas; listas longas têm rolagem interna.
- Conclusão por grupo redesenhada na Web e na TV: percentual destacado, total concluído/escopo, barra de situação e contagens explícitas. Grade responsiva.
- Preservados o hotfix de compatibilidade de boxes, regras operacionais e esquema SQLite 15. Nenhum banco real acompanha o pacote.
- Consulte docs/historico/notas/PCM_V12_5_2_TV.md para testes e limites.

## 12.5.1 — Admissão integrada e correções (pré-homologação)

- Fila de admissão compartilhada por reformas, corretivas e preventivas; disputa por vaga e mão de obra no servidor, retomada após retirada, prioridades comuns.
- Prévia transacional de ordens de rotina sem gravação, confirmação e revalidação final.
- Abertura contextual da manutenção na agenda pela fila e Oficina 3D; TV unificada preservada.
- Endpoint de rotina extraído e alocações nominais da baseline limitadas ao administrador. Ocupação da agenda alinhada aos vínculos atuais e ao filtro individual.
- Esquema 15 mantido. Consulte docs/historico/notas/PCM_V12_5_1_CORRECOES.md para limitações, testes e roteiro de homologação.

## 12.5.0 — Estabilidade operacional e TV unificada (pré-homologação)

- Conclusão de reforma não produz saída física automática. Movimentação registrada separadamente.
- Saldo produtivo estimado revisável, sem alteração do peso ou das datas da baseline.
- Prioridade de reforma respeitada na disputa por executantes; ordem da fila preserva classificação do servidor.
- Ações da agenda usam diálogos não bloqueantes; horário livre preenche contexto do executante.
- Fila e permanência lado a lado em uma única tela TV, com rolagem das colunas e sem paginação adicional. Mesmo renderizador de cartões da operação.
- Identificação de modalidade nas placas 3D, também em título acessível.
- Aderência por atividade e HH de compromissos auditados, corte automático no primeiro turno útil; extras separados, sem mover referência original.
- Restrição administrativa para versão de baseline/cronograma aprovado, redução de alocações nominais em perfis operacionais; cache de projeção somente de leitura.
- Módulos de saldo, cache e diálogos isolados; handler de rotina separado. Sem mudança de esquema SQLite (15).
- Consulte docs/historico/notas/PCM_V12_5_ESTABILIDADE.md antes da homologação. Refatoração e isolamento de dados ainda parciais.

## 12.4.2 — Cronogramas e programação de manutenções

- Agenda com Por dia, Por executante e Quadro por semana, reaproveitando os componentes visuais do cronograma aprovado.
- Filtros operacionais, ocupação semanal e aderência por grupo e setor abaixo da grade.
- Cronograma aprovado em rota própria de interface e endpoint administrativo; a baseline continua disponível como referência dos indicadores autorizados.
- Correção do cadastro de rotina: filtro de executantes habilitados pelo servidor, validação final de horários e mensagens por etapa.
- Modalidade de manutenção na placa da frota em 3D. SQLite e inicializador HTTPS preservados.

## 12.4.1 — Inicializador HTTPS e rede de homologação

- Elevação UAC restrita às operações de rede; recusa iniciar o servidor com token administrativo.
- Detecção de IPv4, prefixo e interface privada, com revalidação elevada, regra TCP 8081 específica e limpeza agendada com privilégio alto após 24h ou reinicialização.
- ACL de pastas da cópia e certificado temporário; exportação do certificado público e impressão digital SHA-256, sem confiança automática.
- Modo corporativo sem UAC: IP atribuído localmente, DNS exclusivo, caminhos PEM absolutos e validação TLS; confirmação da configuração pela TI.
- Inicializador Windows x64 recompilado; aplicação, agenda, banco e demais executáveis preservados.

## 12.4.0 — Agenda integrada (candidata à homologação)

- Suspensão, saída física, retomada pelo saldo e reprogramação por etapa de corretivas e preventivas.
- Reprogramação seletiva das etapas futuras de reforma, com dependências e validação de recursos.
- Projeção de conflitos entre modalidades; compromissos originais preservados; busca de saldo em até 90 dias.
- Identidade estável das etapas de rotina; correção da fila no catálogo de layout.
- SQLite esquema 15 preservado. Candidata de teste; suíte integral e Windows ainda não homologados.

## 12.3.0 — Gestão operacional e aderência (pré-homologação)

- Suspensão de reforma com opção de liberar box e executantes; retirada de etapas e dependentes, prioridade, retorno por saldo e confirmação física.
- Histórico de compromissos operacionais derivado da auditoria, por setor, equipe e grupo; painel separado da grade e tela TV opcional.
- Reservas sem janela validada não aparecem como ocupação futura; fila e admissão respeitam prioridade.
- Mantém SQLite esquema 15, baseline e realizado. Ver limites e roteiro de homologação nas notas da versão.

## 12.2.0 — Simplificação operacional (pré-homologação)

- Agenda semanal com componente visual compartilhado com o cronograma aprovado, edição operacional e fluxo de inclusão simplificado.
- Projeção do saldo em andamento a partir dos apontamentos, com preservação da baseline, reservas originais e histórico; revalidação das reservas de reforma afetadas.
- Fila por box recuperada na oficina, com distinção entre espera, entradas futuras e presença física; todos os boxes no Modo TV.
- Impedimentos totais preservam ocupação física sem bloquear automaticamente a mão de obra; saída física não é presumida.
- SQLite e esquema 15 preservados. Ver limitações e testes em `docs/historico/notas/PCM_V12_2_AGENDA_SIMPLES.md`. Pacote de teste, não release homologada.

## 12.1.1 — Indicadores confiáveis, release verificável e interface compacta (RC2)

- **Correção de indicador:** o Resumo Geral mostrava "Frotas com atraso: 0" enquanto a Operação mostrava 14. Causa: `rows.filter(overdue)` passava o índice do array como data de corte. As funções de data de corte agora ignoram argumentos que não são datas, as chamadas foram corrigidas e `tests/check_metrics.mjs` impede o padrão. O indicador passa a se chamar "Frotas atrasadas" em todas as telas.
- **Dicionário único de indicadores:** cada cartão de atraso, pendência, fila e impedimento mostra, ao passar o mouse, o método e a fonte, os mesmos do "Dicionário dos indicadores".
- **Suíte verde e release travada:** 7 módulos Python, o ruff e 4 verificações Node falhavam na 12.1.0 (testes desatualizados após o esquema 15 e a nova regra de revisão de recursos). Todos corrigidos; a réplica OneDrive volta a distinguir conflito (ValueError) de indisponibilidade (OSError). O relatório de testes agora traz a impressão digital do código (`release_fingerprint.py`), e o empacotador recusa relatório obsoleto, sem as etapas static/python/node ou com falha.
- **Arquivos estáticos versionados pelo servidor:** todas as referências entre arquivos de `static/` são reescritas com `?v=<build>` (hash do conteúdo) e servidas com cache imutável. Os `?v=` manuais (12100, 10607) foram removidos. Abrir o PCM deixa de revalidar ~70 arquivos; uma atualização troca todos de uma vez.
- **Interface:** cabeçalho de página compacto, com o estado de sincronização dentro dele; Oficina 3D com 4 camadas principais, "Mais camadas" e uma única faixa de controles de câmera; "Excluir todo o planejamento" numa zona de perigo recolhida; ativação da agenda independente recolhida; no celular, preferências, tema e Modo TV vão para o menu lateral e "Imprimir" some; correções de plural.
- **Arquitetura:** a atualização automática recria só o conteúdo da página (menu e cabeçalho são mantidos quando não mudam); breakpoints consolidados de 54 larguras em 7 faixas; tema escuro definido uma única vez; cores de status por token; `write_record` (30 rotas em um `if/elif` de ~800 linhas) virou uma tabela de despacho com uma função por rota; índices de desempenho no SQLite (frota, sessão, custos, saída de box), criados sem migração de esquema.
- **Suíte de navegador reparada: 35 de 35 verificações aprovadas** (na 12.1.0, 20 das 22 em Node falhavam e as 13 em Python não rodavam). Os testes foram atualizados para a interface atual mantendo a intenção, e os defeitos reais que apareceram foram corrigidos: a aba "Cronograma detalhado da reforma" nunca abria; a TV mostrava o cronograma da semana vazio com a agenda independente desativada (agora mostra o plano aprovado); botões de gravação inertes apareciam na TV; a faixa de abas escondia abas no tablet e no celular; os controles do editor da planta ficavam sob o rodapé fixo. Relógio fixo compartilhado entre servidor de teste e navegador (resultado não depende mais da hora da execução) e executor que não trava com servidores de teste órfãos.
- **Quadro de boxes sem fila duplicada:** o cartão do box aberto mostrava a fila na coluna e de novo no painel do box, com dois botões Entrar iguais; agora a fila aparece uma vez só.
- **Oficina 3D dentro do orçamento:** de 535 para 255 chamadas de desenho (limite do projeto: 500), mesclando por material as peças clicáveis de cada máquina e técnico, sem perder clique nem destaque.
- Esquema 15 mantido: atualização pela Central de atualizações, sem migração. Revisão e pendências: `docs/historico/notas/REVISAO_V12.1.1.md`.

## 12.1.0 — SQLite relacional e oficina digital (RC1)

- Esquema 15: agenda relacional, migração verificada, revisão global, auditoria por reserva e proteção contra alterações concorrentes.
- Camada de liberação, inspeção operacional dos boxes e passaporte digital da frota.
- Consulte `docs/historico/notas/PCM_V12_1_SQLITE_GEMEO_DIGITAL.md` para migração, testes e limites.

## 12.0.0 — Central de controle e programação inteligente (pré-homologação)

- Central de controle na agenda: reservas, ocupações confirmadas, vencimentos e impedimentos. Prioridades operacionais mais altas na visão executiva.
- Agenda semanal com cartões por janela, horas e estado; visão diária proporcional, agrupamentos e filtros existentes preservados.
- Comparação de até cinco alternativas distintas validadas pelo servidor, com estratégia de referência ou compactação.
- Reprogramação de saldo futuro com base no percentual físico, etapas concluídas e recursos ativos; confirmação por revisão e fingerprint. Impedimentos ativos impedem recalcular automaticamente o saldo.
- Liberação condicional de boxes com base na reserva vigente e na presença confirmada; casos sem referência ou bloqueados são indeterminados.
- Cenário de extensão de permanência em dias úteis com identificação de conflitos diretos de capacidade do box, sem gravar datas.
- Impedimentos ativos classificados e ordenados por tempo útil conhecido, com acesso aos registros existentes.
- Esquema 14 e baseline preservados. Sem recompilar executáveis Windows.

## 11.5.0 — Fundação operacional (pré-homologação)

- A agenda independente passa a determinar as filas, admissão, riscos de entrada e alocação operacional dos equipamentos; a baseline continua sendo a referência de medição.
- Entradas antecipadas não são liberadas pela agenda independente; exceções continuam exigindo aprovação. Técnicos explicitamente reservados são respeitados na admissão, sem substituição silenciosa.
- Consulta de posição e validação dos apontamentos utilizam as alocações operacionais quando existentes, mantendo fallback para trabalho legado.
- Cronograma por equipe, destaque do dia, ação contextual de programação e filtros ativos visíveis. Célula vazia não constitui garantia de disponibilidade.
- Painel integrado de boxes com causas disponíveis de espera e tempo corrido desde a maior entre data da reserva e liberação conhecida; marcações de 24/48h. Não calcula previsão de saída.
- Esquema 14 e formato de backup mantidos. Alterações restritas à fundação; restante do roadmap documentado em docs/historico/notas/ROADMAP_PCM_V12.md.

## 11.4.0 — Agenda inteligente, integração da oficina e preferências pessoais (RC1)

- Recalcular reforma não iniciada pelo motor finito, com durações, dependências e equipe habilitada; preservar baseline e realizado. Lote de até dez frotas, prévia e confirmação integral, reserva fixada.
- Agenda diária/semanal/mensal, exportação CSV com filtros, alerta de reservas vencidas.
- Painel de ocupação registrada, fila liberada e reserva operacional por box; navegação entre agenda e oficina; alerta de entrada devida com capacidade confirmada ocupada.
- Preferências locais por base e conta (tema, densidade, favoritos e visão da agenda); tabela de integração responsiva.
- Esquema 14 mantido. Sem deslocamento automático de reservas, cálculo de saldo em andamento ou admissão automática.

## 11.3.0 — Redesenho da agenda operacional (RC1)

- Linha do tempo proporcional por dia, três visões da mesma agenda (frota, box e executante), filtros recolhíveis, painel lateral de edição, zoom, tela cheia, arraste por dia com validação e seleção nominal por caixas de seleção.
- Busca da primeira janela compatível para a reforma inteira em até 14 dias, preservando a duração, os técnicos e as esperas da referência; não compacta nem redistribui automaticamente.
- Congelamento de referência semanal, independente da baseline; conferência de conclusões no período, com reconciliação explícita para rotina reprogramada.
- Reservas de rotina separam permanência física contínua de janelas de mão de obra. Cenários pendentes devem ser recalculados.
- Oficina ao vivo compacta; navegação e cabeçalhos da agenda reduzidos. Esquema 14 e baseline preservados. Pré-homologação; veja o manual e relatório.

## 11.2.5 — Inicialização automática com conta Windows (RC1)

- Assistente de inicialização por conta nominal: após login ou ao ligar o computador, com espera e tentativas de reinício configuráveis. Senha solicitada apenas pelo schtasks do Windows; não é armazenada pelo PCM.
- Inicializador sem interface gráfica, vinculado ao diretório da instalação existente, acompanha o ponteiro de versão ativa e bloqueia duplicidade ou atualização pendente. Contingência local opcional para falha de réplica na partida.
- Consulta, teste e remoção de tarefa, log de partida e preservação de tarefas existentes em atualizações. Requer autorização e permissões da TI; não instala serviço nativo. Esquema 14 preservado.

## 11.2.4 — PCM Server simplificado e agenda operacional independente

- Novo painel local com navegação lateral, ações agrupadas e detalhes técnicos sob demanda.
- Agenda semanal com reservas de reforma independentes, ativação explícita, validação de recursos e painel da oficina ao vivo.
- Mantém baseline e apontamentos. Conserva os intervalos do plano de referência; não otimiza as esperas nem vincula integralmente a admissão física à agenda nesta RC.

## 11.2.3 — 2026-11-27 — Painel do servidor responsivo (RC1)

- Mantém resumo e ações administrativas visíveis em janelas compactas; abas com rolagem vertical e navegação por teclado.
- Detalhes e caminhos em janela recuperável, com textos completos de TLS, versão, banco, código, réplica e retorno das operações; permite copiar e atualizar.
- Sem alteração do motor, banco, esquema 14 ou executáveis. Homologação Windows pendente.

## 11.2.2 — 2026-11-27 — Recuperação das janelas de configuração (RC1)

- Assistentes de rede e configuração usam janela independente sem grab nem transient. Clique no painel principal recupera a janela aberta e impede ações concorrentes; Esc cancela.
- Formulário de rede com área rolável e ações sempre no rodapé; geometria inicial limitada à tela. Sem alteração de banco, rede, motor ou esquema 14.
- Testes Tk em Xvfb e regressão direcionada; comportamento da barra de tarefas Windows exige homologação.

## 11.2.1 — 2026-11-27 — Portabilidade e adaptação de rede (RC1)

- Corrige o bloqueio de troca de versão provocado por IPv4 anterior indisponível (WinError 10049). A seleção explícita de rede precede a confirmação da troca e é aplicada à configuração da nova versão; cancelamento e recuperação preservam a base.
- Assistente de rede no Gerenciador de versões e em Rede e hospedagem: seleção de IPv4 privado, porta, perfis locais, destinos de backup e validação de PEM. Perfis não incluem banco nem permissões; a troca não modifica firewall ou IIS.
- Detecção assistida antes da partida do painel, sem seleção silenciosa entre interfaces. Escolha explícita de backup local quando a réplica corporativa não está disponível. Certificados gerados são de teste, sem instalação automática de confiança.
- Esquema 14, motor e interface Web preservados. Ver docs/PORTABILIDADE_REDE.md. Pré-homologação.

## 11.2.0 — 2026-11-27 — Programação integrada e segurança operacional (RC1)

- Inclui reservas de rotina nos cenários da reforma, revalida conflitos e alterações concorrentes; bloqueia publicação integrada com baseline existente para preservar a referência da Curva S.
- Etapas em vários turnos, conclusão com permanência física, saída separada, revisão agregada de recursos e fotografia de cadastro ao início da execução.
- Totais de custos de rotina segregados e diagnóstico de transição de rede no Mobile Check.
- Esquema 14 mantido. Motor alterado. Limitações e testes em docs/historico/notas/INTEGRACAO_V11_2.md e docs/resultados/RESULTADOS_TESTES_V11.2.0.txt. Pré-homologação.

## 11.1.0 — 2026-11-27 — Equipes, escalas e programação integrada (RC1)

- Revisão de alocações futuras com o cadastro atual; confirmação de mudanças que geram incompatibilidades em ordens abertas. Preserva a baseline e histórico.
- Validação de capacidade por classe, continuidade da equipe da reforma e sugestões limitadas de horários e executantes, sem deslocar automaticamente a reforma.
- Programação por executante e dia, capacidade nominal por modalidade, arraste com revisão, reutilização de preventiva, custos manuais segregados, histórico de impedimentos, ocupação de rotina na Oficina Digital e cartões de cronograma TV.
- Esquema 14 preservado. Pré-homologação; limitações e procedimentos no guia docs/historico/notas/EQUIPES_ESCALAS_V11.md.

## 11.0.0 — 2026-11-27 — Programação integrada de manutenção (RC1)

- Esquema 14 aditivo: ordens e etapas corretivas/preventivas em tabela própria, com auditoria e controle de versão. A Curva S e o motor da reforma permanecem isolados.
- Cronograma e programação: agenda semanal com a reforma aprovada e as ordens de rotina, filtros, HH previstas, cadastro manual, reprogramação, cancelamento e apontamentos com confirmação física de entrada e saída.
- Reservas manuais respeitam janelas de trabalho, habilitação, folgas, conflitos de frota, executantes e capacidade de box. A aprovação de novo plano de reforma verifica reservas existentes. Não há reprogramação automática ou priorização integrada nesta RC.
- Fila e permanência Web/TV incluem rotina e identificam modalidade abaixo da frota. A planta 3D, custos e outros indicadores consolidados de rotina ainda não foram integrados.
- Migração assistida em cópia; homologação antes de produção. Veja docs/PROGRAMACAO_INTEGRADA.md.

## 10.6.8 — 2026-11-27 — Permanência física e serviços nos boxes

- Inclui cartões de serviços em andamento (inclusive pausados) nos boxes auxiliares sem entrada física confirmada. Uma frota/box tem um cartão; serviços não ocupam vagas nem entram na média física.
- Identifica presença física, serviço paralelo (com localização registrada) e posição a confirmar. Serviço compara soma de durações de atividades de todas as visitas do box em dias equivalentes de jornada, não dias de ocupação ou HH. Cobertura parcial não gera desvio comparável; impedimentos do serviço são os das atividades correspondentes.
- Aproveita a distribuição adaptativa da TV também em permanência; mantém limites manuais, campos configuráveis, consulta Web e histórico individual. Esquema 13 e motor inalterados.

## 10.6.7 — 2026-11-27 — Fila TV adaptativa e apresentações por perfil

- Fila TV tenta acomodar os boxes com fila em um único quadro, com largura proporcional e cartões em colunas internas. Mantém a paginação quando o espaço não comporta todos. Modo automático padrão; desativável para manter limite manual. Web e permanência preservadas.
- Editor de programação global e por perfil agrupa apresentações em seções recolhíveis por página, com seleção individual e ordem numérica. Resumo executivo antigo mantém expansão até o primeiro salvamento explícito; telas podem ser desativadas individualmente, inclusive seus horários especiais. Perfil personalizado continua substituindo a programação global. Não altera permissões.
- Ajusta o resumo executivo para TVs de altura menor e corrige o título usado para localizar a tela de evolução das entregas.
- Fila distingue motivo automático e impedimento ativo registrado na atividade de entrada, sem atribuir causalidade ou somar períodos de espera.
- Esquema 13, banco operacional e motor de planejamento inalterados. Pré-homologação.

## 10.6.6 — 2026-11-27 — Compatibilidade SQLite com backups de rede UNC

- Corrige URIs SQLite de compartilhamentos Windows: o servidor UNC integra o caminho, não a autoridade da URI. Mantém abertura sem criação de arquivos (mode=ro/rw), escape de caracteres e validação de integridade.
- Banco operacional permanece local. Backup, restauração e migração continuam sujeitos a permissões e disponibilidade do compartilhamento.
- Esquema 13 e motor de planejamento preservados.

## 10.6.5 — 2026-11-27 — Gerenciador de versões e migração

- Ao abrir pacote superior, detecta o registro ativo e o supervisor anterior antes do redirecionamento; exibe versão, esquema e caminhos, sem iniciar a versão anterior silenciosamente.
- Troca explícita: parada cooperativa, reserva de escrita SQLite, backup local obrigatório, verificação de conteúdo, migração em cópia separada do esquema 12 para 13, confirmação do ponteiro ativo e histórico. Configurações de rede, certificados e réplicas preservadas. A versão selecionada fica parada até o operador clicar Iniciar.
- Seleção de outro backup com conferência da origem; recuperação de troca interrompida antes da partida. Permanece bloqueada a troca direta quando a política exige assinatura de releases. Não há reversão automática depois de iniciar produção na nova versão.
- Tarefa de login pode ser recadastrada mediante escolha explícita; não há alteração automática do firewall, atalhos externos ou serviços Windows. Lançadores antigos passam a seguir o ponteiro novo. Reinstalação reconhece a base operacional em caminho não padrão já autorizado.
- Limites: Windows/Agendador, IIS publicado, OneDrive e suíte integral não homologados. Ensaio local real com V8.0.8 e backup fornecido, 15 tabelas verificadas por conteúdo. Esquema 13 e motor preservados.

## 10.6.4 — 2026-11-27 — Fila TV sem boxes vazios

- Modo TV: apenas boxes com equipamentos aguardando entrada; sem fila, uma mensagem geral sem cartões vazios.
- Mantém resumo, ordenação por espera, paginação, limites configuráveis e todos os boxes na consulta Web.
- Esquema 13 e demais funções preservados.

## 10.6.3 — 2026-11-27 — Todos os boxes na fila TV

- Boxes sem fila aparecem primeiro em cartões compactos, distinguindo ativos e inativos e mostrando ocupação confirmada.
- Resumo de cobertura (total, com fila, ativos e inativos sem fila), repetido nos quadros; filas detalhadas preservam ordem e limites.
- Web, permissões, esquema 13, planejamento e servidor preservados.

## 10.6.2 — 2026-11-27 — Central de certificados HTTPS

- Diagnóstico SAN, emissor, validade, par PEM, impressão digital e confiança TLS do endereço publicado, separado da saúde interna.
- Geração/renovação de teste e importação PEM com servidor parado, preservação da configuração anterior, exportação pública e relatório para TI.
- Acesso pelo PCM Server e PCM Connect; IIS apenas diagnóstico publicado, HTTP sem TLS. Sem mudança automática de confiança, firewall ou banco.

## 10.6.1 — 2026-11-27 — Visibilidade da TV e limites de cartões

- Administração > Layout e aparência > Cartões e visibilidade TV: limites independentes de fila/permanência Web (Mostrar mais), máximo por box em cada quadro TV e prévia de ocupação TV.
- Fila e permanência TV exibem todos os registros em quadros sucessivos, respeitando o limite por box e o espaço disponível; navegação Web preserva Mostrar mais.
- Campos opcionais exclusivos da TV na fila e permanência; identificação da frota e situação permanecem. Permissões e escopo independentes, configurações globais dos campos.
- Configurações salvas no layout existente, sem migração do esquema 13. Motor e servidor preservados.

## 10.6.0 — 2026-11-27 — Configurações do PCM Server

- Intervalo periódico configurável, horário diário opcional, retenção ajustada, controles de partida/encerramento e réplica secundária com status por destino.
- Isolamento de snapshots locais de gerações restauradas, sem reutilização de cópia incompatível.
- Seleção e teste de porta, confirmação de caminhos e política, histórico de configurações e espaço livre, limites de reinícios e log do supervisor.
- Esquema incompatível orienta para restauração guiada. Esquema 13 e motor preservados.

## 10.5.5 — 2026-11-27 — Fila TV e seleção explícita da base e backups

- TV: paginação de fichas da fila e permanência por quadro, repetindo cabeçalhos, sem quadros isolados; distribuição horizontal para box único.
- PCM Server: confirmar banco configurado e destino de backups na partida gráfica; opção de trocar base pelo Gerenciador.
- Restauração guiada, reinstalação, seleção operacional e recuperação de configuração solicitam separadamente a pasta de destino das réplicas. Cancelamento interrompe antes da operação; valida pasta existente, escrita e separação do banco. Backups anteriores não são movidos.
- Mantém configuração de hospedagem na restauração existente, arquivo de segurança do banco anterior e esquema 13. Rotinas de CLI mantêm compatibilidade anterior.

## 10.5.4 — 2026-11-27 — Revisão visual transversal

- Folha responsiva compartilhada: painéis, formulários, tabelas, grades, cartões, gráficos e controles da Oficina Digital.
- Oficina: seleção das nove camadas e localização da frota adaptadas à largura.
- TV: filas, ocupação, fluxo e permanência com paginação externa, sem recorte fixo nem rolagem interna forçada.
- Preserva as correções de cabeçalho, filtros e restauração; motor, esquema 13 e executáveis inalterados.

## 10.5.3 — 2026-11-27 — Filtros responsivos

- Custos e materiais: grade de até cinco colunas conforme espaço disponível, com campos de pesquisa e data dimensionados e sem sobreposição.
- Formulários de filtro compartilhados respeitam a largura mínima de datas e pesquisas, com quebra de linha; controles não extrapolam suas células.
- Cabeçalho da V10.5.2, restauração da V10.5.1, motor e esquema 13 preservados.

## 10.5.2 — 2026-11-27 — Cabeçalho responsivo

- Corrige altura fixa e quebra dos atalhos na navegação global; ícones compactos em larguras intermediárias, duas linhas organizadas entre 981 e 1230 px, menu lateral em telas pequenas.
- PCM Mobile com contraste coerente, ícone e nome acessível; nome do usuário limitado com reticências. Submenu rolável horizontalmente em vez de invadir o conteúdo. Modo TV preservado.
- Motor, esquema 13, executáveis e restauração da V10.5.1 preservados.

## 10.5.1 — 2026-11-27 — Hotfix de restauração

- Finaliza WAL/journal remanescentes pelo SQLite, com verificação de integridade, checkpoint TRUNCATE e mudança para journal DELETE antes de arquivar e substituir o banco anterior.
- Mantém bloqueio quando há conexões ativas, checkpoint ocupado, arquivos auxiliares sem banco ou impossibilidade de finalização. Não remove arquivos auxiliares manualmente.
- Mantém locks de instância e servidor durante a substituição. Backup de origem continua independente, esquema 13 e motor preservados.

## 10.4.0 — RC1 — Quatro pilares PCM

- Central de comando no Resumo Geral: ocorrências ordenadas por gravidade, prazos próximos, impedimentos, excesso de permanência, prontidão, revisão de liberação, entradas e saídas a conferir. Não prevê causalidade nem altera agenda.
- Oficina: consulta recolhida de HH registradas e horas-atividade de parada total/parcial por box de atividade, com cobertura e eventos de início histórico desconhecido. Não equivale a tempo improdutivo físico da vaga.
- PCM Mobile: lista de até 12 atividades prioritárias, seleção consultiva de executante no escopo e atalhos aos formulários autorizados; mantém mecanismo de envio existente.
- PCM Server: ensaio de recuperação de backup independente ou ZIP de migração, em cópia temporária, conferindo integridade, identidade, esquema e contagens de tabelas centrais, sem substituir a produção.
- Esquema 13 e motor mantidos; não implementa vagas individualizadas, PWA offline completa, ambientes simultâneos ou previsão causal. RC experimental, homologação integrada pendente.


## 10.5.0 — 2026-11-27 — RC1: consistência e recuperação

- Restauração guiada renova identidade operacional e preserva backup de origem. Filas de envios da identidade anterior ficam para conferência; as réplicas passam a usar a pasta da nova identidade.
- Ensaio compara hashes de conteúdo de tabelas críticas e apresenta contagens e datas internas antes da restauração.
- Reconhecimento de reenvios de apontamentos por histórico auditado, autor e atividade. Navegador sem armazenamento persistente não confirma fila temporária.
- Término físico e liberação técnica aparecem separados; frotas não liberadas permanecem em operação. Perfis de consulta recebem estado técnico resumido, sem evidências ou assinatura.
- Curva S consolidada preservada; referência complementar do escopo aprovado vigente sem adicionais. Preparação pendente muda oportunidade de entrada para conferência, sem bloquear o motor.
- Homologação prepara cópia isolada dos esquemas 12 e 13, com contas antigas desativadas.
- Pendências: entrega física à operação, WIP, admissão obrigatória, horizonte congelado, baseline original separada, calendário histórico, permissões específicas, vagas individuais, testes integrais e carga.

## 10.3.0 — RC1 — Oficina digital interativa

- Camada de prontidão para preparação (escopo, OS, materiais e ferramentas), disponível somente aos perfis que recebem os dados operacionais. Não equivale à liberação técnica.
- Localização de frota presente nos boxes, seleção no mapa 2D e enquadramento 3D; fila contabilizada no mapa 2D.
- Painel lateral compacto: capacidade confirmada, posições sugeridas, saldo cadastral, fila, permanência prevista/real, sequência prevista, atividades e histórico recolhidos.
- Consulta individual da trajetória física por data, com planta atual e identificação de períodos sem registro; não é reprodução histórica integral da oficina.
- Editor: localizar área e ajustar à grade, com desfazer/refazer existente. Camadas analíticas não são ocultadas pela cor manual da área; configuração preservada.
- Esquema 13, baseline e motor preservados. Não cria vagas físicas individuais, áreas fictícias, nem novos registros de movimentação. Homologação visual pendente.

## 10.2.0 — RC1 — Prontidão, liberação e operação móvel

- Prontidão manual por frota, inspeção, teste funcional, liberação administrativa, revisão após mudança de atividade/apontamento, auditoria e controle de versão. Não altera indicadores nem admissão física.
- Esquema 13: restauração explícita de cópia de esquema 12 com migração na área temporária. Atualizador automático de esquema diferente permanece bloqueado. Homologar antes de produção.
- Entrada /mobile com operação compacta, pesquisa e formulários já existentes, não PWA nem inicialização offline.
- Cache limitado das visitas planejadas por identidade, baseline e revisão da configuração. Não inclui informações de usuários.
- RC experimental; não representa homologação integral.

## 10.1.0 — RC1 — Consolidação de navegação e apresentação

- Menu em Gestão, Operação, Planejamento, Administração e Sistema; mesmas rotas e permissões. Área de trabalho inicial por perfil, com atalhos autorizados.
- Pesquisa global por frota, OS, equipamento e atividade no escopo recebido, acessível a quem possui acesso a Frotas.
- Layout por perfil e página: título de bloco quando existe cabeçalho simples, largura de grade e ordem entre irmãos em contêineres flex/grid. Herança do padrão geral; não altera TV nem permissões.
- Resumo Geral: ocupação observada por box, com posições sugeridas separadas e vagas livres omitidas para usuários restritos. Não mede tempo histórico improdutivo. Dicionário dos indicadores, sem alterar cálculos oficiais.
- Workflow: falhas de Windows e navegador não são mais ignoradas. O workflow remoto não foi executado nesta entrega.
- Mantidos esquema SQLite 12, motor, baseline, executáveis lançadores, modos de hospedagem e instalação guiada. Não é uma versão homologada para produção.

## 10.0.2 — RC3 — PCM Connect e Mobile Check

- Novo botão Conectar dispositivos no PCM Server: teste local assíncrono, endereço copiável, QR Code offline, observação por IPv4 de origem e relatório exportável.
- Página /mobile-check independente, sem login ou dados operacionais, com testes de HTML, CSS, execução de JavaScript clássico e módulo, healthz e arquivos principais. Proteções de rede preservadas.
- Corrigido diagnóstico de Direct HTTP em IPv4 privado e porta padrão HTTP do relatório.
- Link de diagnóstico no login e na tela de carregamento; planta 2D por padrão em telas pequenas quando não há preferência salva. 3D já utiliza importação sob demanda.
- QR Code utiliza biblioteca qrcode 8.2 distribuída com licença BSD, sem serviço externo.
- Modos existentes e esquema 12 preservados. Não foram implementados modo dual operacional, PWA, nova interface móvel de apontamentos, nem alteração automática de firewall.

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
- Modo TV: Prioridades e Fluxo acumulado como telas opcionais; até três intervalos especiais diários por perfil no horário America/Fortaleza, com validação de sobreposição, inclusive meia-noite. Cada intervalo fixa uma tela selecionada; fora dele segue a rotação normal. O administrador define os intervalos. Atualização na próxima consulta; pausa manual preservada.
- Novos blocos no catálogo de conteúdo por página e perfil. Esquema 12 e motor preservados.
- Não implementado nesta RC: medição efetiva de tempo improdutivo, reprodução histórica 3D, cadastro permanente de TV, prontuário com fotos/anexos, ordem/dimensões por bloco, reprogramação parcial e horizonte congelado, caminho crítico com restrições de recursos, otimização do motor e API, QR Code e bandeja do Windows, métricas de sessões/CPU/RAM no painel nativo. Exige homologação real e testes completos; consulte resultados.

## 9.0.3 — Oficina 3D e qualidade operacional

- Placa centralizada com técnicos abaixo; remoção das etiquetas duplicadas.
- Mostrar mais na ocupação da TV; refinamento dos cartões de permanência.
- Verificações de consistência dos apontamentos no Resumo Geral.
- Sem alteração do motor ou do esquema SQLite.

# Histórico de versões

## 9.0.1 — RC2 — fila, TV, histórico e backups

- Fila e ocupação no modo TV em uma tela por seção, sem espaçadores de paginação. Rolagem interna e preservação da posição nas atualizações; todos os boxes, inclusive sem fila. Ocupação ordenada por grupo, classe, modelo e frota; listas longas não criam páginas extras.
- Cabeçalho compacto, status abreviado, botão Pausar/Retomar a rotação temporariamente. Administração permanece responsável por tempos e conteúdo; pausa não impede atualização de dados.
- Linha do tempo: acesso ao editor de atividade para quem pode apontar; edição de visita por administrador via auditoria existente (justificativa e revisão preservadas).
- Backups: remove geração automática horária redundante, reutiliza o snapshot de 30 min na partida e a cópia final no PCM Parar se confirmada e íntegra. Mantém diários, snapshots, manuais, fallback local e arquivos existentes; retenção de intervalos/diários continua configurável.
- PCM Parar aceita Direct HTTP. Baseline, motor e esquema 12 inalterados.

## 9.0.0 — 2026-11-26 — candidata à produção (RC1)

- Administração > Layout e aparência > Conteúdo por página e perfil: catálogo de 19 telas e 51 blocos opcionais. Herança do padrão geral; exceções explícitas por perfil. Funções essenciais e permissões preservadas.
- TV: programação central por perfil, novos slides opcionais de inteligência operacional e projeção; acompanhamento de conexão e comando remoto de atualização de dados. Registro de presença em memória, não cadastro persistente por dispositivo.
- API de estado incremental opt-in por sessão: entrega dos blocos de primeiro nível alterados, remoções e retorno integral seguro quando a referência não está disponível. Ainda calcula o estado completo no servidor; não representa otimização do motor nem mensuração de desempenho.
- Inteligência operacional: causas registradas, alertas de fila, impedimentos, apontamentos defasados e compromissos próximos; sugestões de conferência, não mudanças automáticas.
- Projeção física linear, com janela recente de até 14 dias úteis completos e requisitos mínimos de amostra. Não interfere na baseline nem substitui uma simulação de capacidade.
- Comparação do planejamento aprovado atual com versões anteriores pelo ID das atividades, datas, boxes e executantes.
- Preserva HTTP operacional, HTTPS, IIS e gerenciador de instalação/migração da versão anterior. Sem migração do esquema SQLite.
- Homologação completa, comparação HF04, refatoração integral, otimização matemática do motor e benchmarks de carga continuam pendentes.


Versões mais novas primeiro. O número da versão vem de `release.json` (única fonte). As notas completas de cada versão continuam nos
documentos originais, reunidos em `docs/` (mapa em [docs/README.md](docs/README.md)); aqui ficam o resumo e o caminho até eles.

## 8.0.9 — 2026-11-26 — TV centralizada, HTTP operacional e migração de projeto

- Administração → Layout → Modo TV: configuração por perfil de acesso, ordem, duração individual, intervalo de atualização, rotação, contraste e cabeçalho compacto. TVs recebem a configuração do servidor; controles locais de personalização, pausa da atualização e rotação foram removidos.
- Curva S: ajustes de altura, leitura percentual, marcadores do dia, rótulos e eixo. Sem alteração de cálculo físico ou baseline.
- Direct HTTP operacional em IPv4 privado, com autenticação e API completas; opção separada do teste de 90 segundos. HTTPS direto e IIS preservados. HTTP não criptografa senhas, sessões ou dados; usar somente em rede isolada autorizada.
- Gerenciador de instalação: iniciar existente, reinstalar preservando dados, iniciar de backup e exportar projeto. Exportação ZIP contém banco íntegro sem sessões e manifesto SHA-256; instalação do aplicativo no destino usa este release separadamente. Restauração exige confirmação, esquema compatível, backup independente e servidor parado; arquiva o banco anterior.
- Fuso de referência de consolidação UTC−03 e ordenação cronológica do histórico de frota corrigidos.
- Esquema SQLite 12, motor e regras de negócio preservados. Pré-homologação: 46 testes Python focados aprovados; API HTTP privada, autorização de perfil e hashes executáveis verificados. Suíte completa bloqueada por freezegun ausente; navegador automatizado bloqueado por política administrativa. Windows, IIS, Android, geometria visual e ambiente real ainda não homologados. Testes antigos de TV local precisam ser atualizados; melhorias estruturais de API incremental, refatoração, previsão e otimização do motor não incluídas.

## 8.0.8 — 2026-11-26 — testes confiáveis, desempenho e segurança

Sem alteração de regras de negócio, do motor de cálculo (`motor.py`), do esquema do SQLite (continua 12) nem do protocolo da Central
de atualizações: o pacote instala sobre a 8.0.7 como qualquer versão nova. O que muda é o que acontece em volta do cálculo.

### Corrigido
- **A resposta de uma escrita só sai depois do commit.** A autorização de precedência excepcional respondia dentro da transação
  aberta: o cliente recebia o 200 e podia pedir o estado antes de a gravação existir (a leitura devolvia o dado antigo), a resposta
  segurava a trava de escrita do SQLite enquanto ia pela rede e uma queda de conexão nesse instante desfazia a gravação. Agora
  `Store.hold()` guarda a entrega até o commit e a descarta se a transação desfaz (`storage.py`, `app.py`;
  `tests/test_response_after_commit.py`).
- **A suíte de testes voltou a passar.** Estava com 50 falhas, quase todas de testes e dados de exemplo defasados em relação às
  regras atuais do produto (a primeira partida exige a equipe confirmada; a entrada em box exige equipe e vaga; exclusividade de
  executantes) e de testes que dependiam do dia e da hora em que rodavam. O relógio dos testes agora é fixo (quinta-feira, 14h em São
  Paulo) e a suíte também passa simulando outros instantes (`--at`). Os defeitos reais que apareceram no caminho são os dois itens
  com `Store.hold()` e `excel_slot_reply`.
- **Uma recusa na importação de planilha não segura mais a vaga única de planilha.** As respostas de recusa (409, 401) de `cost-import`,
  `cost-preview`, `excel-import` e `excel-preview` saíam com a vaga ainda ocupada; repetir logo em seguida devolvia 429 sem haver outra
  planilha em conferência (o teste de custos falhava às vezes por isso). Agora a vaga é devolvida antes de qualquer resposta
  (`excel_slot_reply` em `app.py`; `tests/test_excel_slot.py` e um teste em `tests/test_costs.py`).
- Verificações Node que não rodavam (`check_box_permanence.mjs`, caminhos do Chrome nas verificações de navegador) foram consertadas.

### Adicionado
- **Um comando para todos os testes:** `python tests/run_all.py` (ou `Rodar_Testes.cmd`, no Windows) roda análise estática (sintaxe,
  `ruff`, Node, Go), testes Python e verificações Node e grava um relatório (`--report`). O que não puder rodar aparece como PULADO,
  com o motivo: nada é aprovado em silêncio. `--browser` inclui as verificações de navegador; `--at` simula outro dia e hora.
  Guia em [docs/TESTES.md](docs/TESTES.md).
- **Integração contínua** em `.github/workflows/tests.yml` (Linux com Python 3.11 e 3.13, Windows informativo, navegador informativo e
  uma rodada semanal com o relógio em um sábado). Escrita a partir dos comandos que rodaram aqui; ainda não foi executada no GitHub.
- **Compressão gzip das respostas JSON da API** (a partir de 1 KiB e sem cookie): o estado completo, que passa de 2 MB em uma oficina
  grande, trafega com cerca de 3% do tamanho. Respeita `Accept-Encoding` (inclusive `q=0`), envia `Vary` e mantém a conferência
  `If-None-Match`/304 sem custo de compressão (`http_compression.py`; `tests/test_api_compression.py`).
- **Cálculo do planejamento em processo separado** (`planning_process.py`): a simulação e a atualização do plano deixam de disputar o
  processador e o GIL do servidor, de modo que telas e apontamentos continuam respondendo durante o cálculo. O processo roda com
  prioridade baixa, o cancelamento encerra o processo e, se ele não puder iniciar, o servidor calcula como antes (em thread).
  `PCM_PLANNING_PROCESS=0` desliga o recurso (`tests/test_planning_process.py`).
- **Cabeçalhos de segurança em todas as respostas:** `Permissions-Policy`, `Cross-Origin-Opener-Policy` e
  `Cross-Origin-Resource-Policy` (além de `Referrer-Policy` e `X-Frame-Options`, que já existiam), e a política de conteúdo das páginas
  ganhou `base-uri 'none'` e `form-action 'self'`. `Strict-Transport-Security` é opcional: só é enviado com HTTPS e quando a TI define
  `PCM_HSTS_MAX_AGE` (segundos), porque o navegador o guarda por meses (`tests/test_security_headers.py`).
- **Empacotamento da release** em `tools/empacotar_release.py`: monta o ZIP sem caches, bancos, chaves nem `node_modules` e recusa
  empacotar se a versão, o CHANGELOG, o arquivo de resultados dos testes ou os executáveis (`SHA256SUMS`) não conferirem.
- **Compilação dos executáveis** documentada e conferível: `corporate_source/build.py`, `corporate_source/go.mod` e `SHA256SUMS`
  (hash dos executáveis entregues). Os `.exe` desta versão são os mesmos da 8.0.7; não foram recompilados.
- Configuração de ferramentas: `pyproject.toml` (`ruff`), `requirements-dev.txt`, `package.json` (puppeteer-core, só para as
  verificações de navegador) e `.gitignore`.

### Alterado
- **A versão vive só em `release.json`.** `update_center.packaged_version()` a lê; o User-Agent do diagnóstico de rede e o título da
  janela do Corporate Server passaram a usá-la. Antes, o número estava repetido em código (`tests/test_release_version.py` impede que
  volte a repetir). A versão passou de 8.0.7 para 8.0.8; para reverter o número, altere `release.json`.
- A função `esc()` (escape de HTML do front-end), que existia em cinco cópias, agora é uma só em `static/util.js`.
- Importações e variáveis sem uso removidas de vários módulos de produção e de testes (`ruff`, regra F, sem pendências).
- **Documentação reorganizada.** Revisões, resultados de testes e notas antigas foram para `docs/` (sem alterar o conteúdo); o
  `README.md` antigo, de 98 KB e com notas por versão, foi para `docs/historico/README_ate_V8.0.2.md`, e o novo `README.md` é curto.
  `MANUAL_GERAL_PCM.html` continua na raiz, porque o instalador o abre.

### Limites desta versão
- Tudo foi validado em Linux (Python 3.13, Node 22, Chrome 153). **Não foi testado em Windows, no IIS, com o Go 1.23.2 que gerou os
  executáveis (aqui havia o Go 1.24.7) nem com usuários reais.** O modo de processo separado e a compressão foram medidos só no Linux.
- Das 26 verificações de navegador, 6 passaram em todas as execuções, 2 são intermitentes (também no código original) e 18 falham do
  mesmo jeito que no código original da 8.0.7; várias esperam telas e textos anteriores à interface atual (lista e detalhes em
  [docs/TESTES.md](docs/TESTES.md)). Não foram analisadas uma a uma.
- Dois pontos para a próxima versão, vistos e não alterados: `static/fleet-history.js` ordena os carimbos de data como texto (certo
  enquanto todos forem horário local sem fuso; se vierem misturados com `Z` ou deslocamentos, a ordem pode errar) e `consolidation.py`
  usa `date.today()`, a data do computador do servidor, quando nenhum corte é informado (num servidor em UTC, à noite, pode ser o dia
  seguinte para a oficina).
- A simulação de outro instante (`--at`) muda o relógio do Python, não o do SQLite, do OpenSSL nem de processos filhos; os testes
  que dependem disso só rodam com o relógio real e aparecem como PULADOS quando `--at` é usado.

## Versões anteriores

- **8.0.7** — Histórico da frota e perfis de TV. [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.7.txt)
- **8.0.6** — Personalização local do Modo TV. [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.6.txt)
- **8.0.5** — Apresentação executiva: Resumo geral e Avanço e prazos dimensionados à altura útil da TV. [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.5.txt)
- **8.0.4** — Hospedagem e destinos dos backups. [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.4.txt)
- **8.0.3** — Diagnóstico móvel (Android). [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.3.txt)
- **8.0.2** — Pacote consolidado e encerramento independente (PCM_Parar.exe). [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.2.txt)
- **8.0.1** — Diagnóstico. [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.1.txt)
- **8.0.0** — Consolidação técnica e ferramentas de homologação (pré-homologação). [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V8.0.0.txt)
- **7.24.2** — Central de atualizações. [testes](docs/resultados/RESULTADOS_TESTES_V7.24.2.txt)
- **7.24.1** — Instalação limpa e recuperação explícita (Gerenciador de instalação). [manual](MANUAL_GERAL_PCM.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.24.1.txt)
- **7.24.0** — Central de segurança e continuidade no Windows. [README anterior](docs/historico/README_ate_V8.0.2.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.24.0.txt)
- **7.23.5** — Instalação limpa e configuração persistente. [manual](docs/historico/MANUAL_PCM_V7.23.5.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.5.txt)
- **7.23.4** — Ciclo de vida TLS. [notas](docs/historico/servidor_corporativo/CORPORATE_SERVER_V7.23.4.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.4.txt)
- **7.23.3** — Inicialização automática. [notas](docs/historico/servidor_corporativo/CORPORATE_SERVER_V7.23.3.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.3.txt)
- **7.23.2** — OneDrive seguro. [notas](docs/historico/servidor_corporativo/CORPORATE_SERVER_V7.23.2.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.2.txt)
- **7.23.1** — Corporate Server 7.23.1. [notas](docs/historico/servidor_corporativo/CORPORATE_SERVER_V7.23.1.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.1.txt)
- **7.23.0** — Corporate Server (candidato à homologação). [notas](docs/historico/servidor_corporativo/CORPORATE_SERVER_V7.23.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.23.0.txt)
- **7.22.0** — Desempenho e segurança. [notas](docs/historico/SEGURANCA_E_MONITORAMENTO_V7.22.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.22.0.txt)
- **7.21.3** — Resumo Geral simplificado. [revisão](docs/historico/revisoes/REVISAO_V7.21.3.md)
- **7.21.2** — Correção da evolução das entregas no Modo TV. [revisão](docs/historico/revisoes/REVISAO_V7.21.2.md)
- **7.21.1** — Evolução acumulada das entregas. [revisão](docs/historico/revisoes/REVISAO_V7.21.1.md)
- **7.21.0** — Oficina Digital. [revisão](docs/historico/revisoes/REVISAO_V7.21.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.21.0.txt)
- **7.20.0** — Resumo Geral da Reforma. [revisão](docs/historico/revisoes/REVISAO_V7.20.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.20.0.txt)
- **7.19.2** — Confirmação de executantes ao iniciar. [revisão](docs/historico/revisoes/REVISAO_V7.19.2.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.19.2.txt)
- **7.19.1** — Entrada condicionada à equipe. [revisão](docs/historico/revisoes/REVISAO_V7.19.1.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.19.1.txt)
- **7.19.0** — Central de movimentações. [revisão](docs/historico/revisoes/REVISAO_V7.19.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.19.0.txt)
- **7.18.5** — Auditoria de movimentações físicas. [revisão](docs/historico/revisoes/REVISAO_V7.18.5.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.18.5.txt)
- **7.18.4** — Onde está o atraso por equipe. [revisão](docs/historico/revisoes/REVISAO_V7.18.4.md)
- **7.18.3** — Exclusividade operacional de executantes. [revisão](docs/historico/revisoes/REVISAO_V7.18.3.md)
- **7.18.2** — Liberação excepcional de atividade. [revisão](docs/historico/revisoes/REVISAO_V7.18.2.md)
- **7.18.1** — Impedimentos operacionais. [revisão](docs/historico/revisoes/REVISAO_V7.18.1.md)
- **7.18.0** — Refatoração, desempenho e revisão técnica. [revisão](docs/historico/revisoes/REVISAO_V7.18.0.md) · [testes](docs/resultados/RESULTADOS_TESTES_V7.18.0.txt)
- **7.17.1** — Correção do editor de impedimentos. [revisão](docs/historico/revisoes/REVISAO_V7.17.1.md)
- **7.17.0** — Impedimentos e intervalos individuais. [revisão](docs/historico/revisoes/REVISAO_V7.17.0.md)
- **7.16.0** — Permanência, horas e fila operacional. [revisão](docs/historico/revisoes/REVISAO_V7.16.0.md)
- **7.15.4** — Permanência compacta por box. [revisão](docs/historico/revisoes/REVISAO_V7.15.4.md)
- **7.15.3** — Permanência por box consolidada, técnicos junto às placas e guias semanais da Curva S física. [revisão](docs/historico/revisoes/REVISAO_V7.15.3.md)
- **7.15.2** — Permanência agrupada por box e critério de “sem comparação”. [revisão](docs/historico/revisoes/REVISAO_V7.15.2.md)
- **7.15.1** — Curva S física no topo e fila real com o mesmo avanço da planta. [revisão](docs/historico/revisoes/REVISAO_V7.15.1.md)
- **7.15.0** — Revisão consolidada das versões 7.11 a 7.15 (permanência e liberação de boxes, camadas da planta, SPI físico e HH, Curva S física). [revisão](docs/historico/revisoes/REVISAO_CONSOLIDADA.md)
- **7.10.7 a 7.11.0** — Refinamento visual e operacional, fila real e ícones proporcionais, permanência e liberação de boxes. [README anterior](docs/historico/README_ate_V8.0.2.md)
- **Antes de 7.10.7** — as notas estão no [README anterior](docs/historico/README_ate_V8.0.2.md), por assunto (V6.9.x, V7.0, V7.8.x).
