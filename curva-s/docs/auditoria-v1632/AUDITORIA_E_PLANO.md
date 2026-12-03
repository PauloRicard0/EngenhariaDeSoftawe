# Auditoria crítica e plano de ação — PCM Maity V16.3.2

Data: **2 de dezembro de 2026**. Versão técnica **16.3.2**, comercial **0.8.2**, esquema SQLite **20**. Entrega de código completo para homologação; não houve publicação em produção.

## Parte 1: Diagnóstico Crítico

### Escopo e método

O arquivo disponível para esta auditoria foi `PCM_MAITY_V16.2.0_Homologacao_Apontamento_Frotas(1).zip`, com **741 arquivos** e **24.699.035 bytes descompactados**. Não havia outro ZIP novo anexado à última mensagem. O pacote foi reextraído após verificação de CRC e nomes de entrada, e teve toda a árvore inventariada. SHA-256 da origem: `6c1a86260e5ffac0f53e914b3329b86ced923ecf8706d77848e9708f3ef8b23a`.

As correções foram integradas à evolução já autorizada V16.3.1, preservando o cadastro de turnos, a Curva S financeira e os indicadores da oficina. A entrega não regressa ao ZIP original nem perde o trabalho anterior. O histórico Git local registra a origem e as revisões intermediárias.

| Evidência | Conteúdo |
|---|---|
| `ARVORE_ORIGINAL.txt` | Lista integral de caminhos e tamanhos de todos os arquivos extraídos. |
| `INVENTARIO_ORIGINAL.json` | Inventário processável, hash do ZIP, quantidades e tamanhos. |
| `MAPA_ARQUITETURA.md` | Camadas, famílias, pontos de entrada, relações de dependência e limites da análise estrutural. |
| `METRICAS_E_DEPENDENCIAS.json` | Métricas reprodutíveis e referências locais. |
| `ARVORE_ENTREGUE.txt` | Caminhos efetivamente incluídos no novo pacote. |
| `../resultados/RESULTADOS_TESTES_V16.3.2.txt` | Resultado canônico dos testes e impressão digital do código. |
| `../V16.3.2-FLUXO-FISICO.md` | Contratos, estados, implementação e roteiro de aceite dos fluxos corrigidos. |

O método combina inventário integral, análise de imports e recursos, leitura dos caminhos de negócio, comparação com a origem, testes Python/HTTP e execução de funções e formulários JavaScript com DOM simulado. **Inventariar todos os arquivos não significa certificar manualmente cada linha.** Bibliotecas de terceiros e executáveis conservados são identificados separadamente. Não houve renderização em navegador real, ensaio nativo em Windows ou acesso à base corporativa nesta revisão. As observações visuais derivam do código e dos testes de interface; não equivalem a homologação visual.

A análise estrutural localizou **362 arquivos Python** e **187 arquivos JavaScript/ES modules** na base comparável, além de **18 CSS**, dos quais **17** são carregados pelo índice principal. Não identificou imports locais literais ausentes nem erros de parsing. As **85 combinações de método/caminho HTTP** foram preservadas; ações novas podem existir dentro de uma rota já existente. Há **26 imports JavaScript construídos por expressões**, registrados como limite de resolução estática. As contagens e exclusões completas estão no mapa.

### Avaliação geral e pontos fortes

O projeto possui uma base de negócio rica e várias proteções importantes. A fragilidade principal é a aplicação desigual dessas regras entre comandos e telas, somada ao acúmulo de responsabilidades nos controladores e na cascata CSS. A correção mais importante foi tornar coerente a distinção entre serviço, presença física e programação.

Dois números tornam essa dívida concreta: `app.py` tem **3.331 linhas**, e `static/app.js`, **10.246 linhas**. A análise CSS encontrou **131 seletores exatos presentes em mais de uma folha**, sendo **80** com alguma propriedade comum de valor literal diferente. Isso demonstra dispersão e custo de manutenção; não prova, por si só, que cada sobreposição é um defeito visual.

| Ponto forte | Evidência | Valor prático |
|---|---|---|
| Separação entre baseline e operação | `planning.py`, `operational_agenda.py`, `agenda_lifecycle.py` | Pausas e movimentações podem ser tratadas sem reescrever o compromisso aprovado. |
| Persistência transacional | `storage.py`, `http_transport.py`, `tests/test_response_after_commit.py` | Falhas revertem a transação; a resposta de sucesso é enviada após a confirmação da gravação. |
| Concorrência e acesso no servidor | `access.py`, `scope.py`, versões dos registros, testes de escopo | Um botão ou payload não basta para ultrapassar permissão, frota autorizada ou versão atual. |
| Rastreabilidade operacional | `audit.py`, registros de execução, movimentos e visitas | Permite reconstruir quem alterou a operação e conservar avanço, pausas e decisões. |
| Backup e recuperação verificáveis | `backup_engine.py`, `storage.py`, `recovery_check.py` | Usa cópia consistente do SQLite, verifica integridade/chaves e compara conteúdo em cópia temporária. |
| Cache com isolamento | `state_read_cache.py`, `operational_state.py` | Chaves incluem base, revisão, conta, permissão e escopo; leitores não compartilham objetos mutáveis. |
| Instalação local simples | Python/SQLite, módulos ES, `static_delivery.py` | A aplicação não depende de um build de frontend ou serviço externo para funcionar. |
| Base extensa de regressões | `tests/run_all.py`, `tests/test_*.py`, verificações Node | O mesmo executor produz evidência e o empacotador exige correspondência entre código e relatório. |

### Funcionalidades

**Severidade alta** indica risco de estado operacional incorreto, gravação incoerente ou interpretação financeira errada; não representa uma classificação de incidente de segurança.

| ID / prioridade | Problema e consequência | Arquivos / telas | Tratamento |
|---|---|---|---|
| F01 · Alta | A retirada desaparecia da gestão após pausa com permanência. O operador não tinha um caminho evidente quando a saída acontecia depois. | `static/app.js`, `static/routine-ui.js`, `static/maintenance-dialog.js`; gestão, agenda, oficina e consulta da frota | **Corrigido nesta revisão:** retirada posterior com motivo de bloqueio e preservação da mesma pausa. |
| F02 · Alta | As rotas de saída não aplicavam todas as mesmas regras. Agenda e substituição podiam divergir da movimentação direta. | `app.py`, `agenda_lifecycle.py` | **Corrigido:** guard comum em `reform_physical.py`, inclusive atividades com recurso genérico, atribuição divergente e término ainda futuro. |
| F03 · Alta | Posição antiga/omitida e confirmação física ausente podiam chegar a caminhos de gravação. | `/api/location`, pausa com saída, `agenda_suspend`, `/api/substitution` | **Corrigido:** tokens obrigatórios e confirmações explícitas; recusa sem escrita parcial. O front captura os tokens antes de abrir o diálogo. |
| F04 · Alta | Entrada de rotina e início produtivo estavam acoplados; não havia representação adequada de “já chegou, ainda não começou”. | `routine_maintenance.py`, `physical_registry.py`, `routine_projection.py` | **Corrigido:** `enter` separado, presença pré-início e `start` com confirmação no servidor. Não gera início real ou HH na entrada. |
| F05 · Alta | Saída e permanência de etapas paralelas precisavam considerar a frota inteira, e não só o cartão selecionado. | `routine_presence.py`, `reform_physical.py`, `physical_occupancy.py` | **Corrigido:** uma presença física; etapa ativa bloqueia a saída; retirada elegível libera uma única presença compartilhada. |
| F06 · Alta | A nova presença pré-início poderia ser perdida ao cancelar, editar ou reprogramar, ou duplicar chegada ao iniciar. | `routine_lifecycle.py`, `operational_integrity.py`, `routine_projection.py`, `physical_review.py` | **Prevenido e testado nesta implementação:** presença aberta protegida, visita anterior preservada, limpeza coerente na conciliação e reutilização da chegada no início. |
| F07 · Média | Repetir suspensão na agenda sobre etapa já pausada acrescentava pausa ao histórico. | `agenda_lifecycle.py` | **Corrigido:** a etapa já pausada conserva seu registro; retirada posterior é somente movimento. |
| F08 · Média | Horários iguais eram digitados por colaborador, favorecendo divergências. | `shift_catalog.py`, configuração, `static/shift-catalog-ui.js` | **Corrigido no ciclo V16.3.1 e preservado:** cadastro central, vínculo e conversão explícita de jornadas iguais. |
| F09 · Alta | O painel de custos precisava de referência temporal comum e controle de duplicidade entre importação e lançamentos manuais. | `static/financial-model.js`, painel de custos, `financial_sources.py` | **Corrigido no ciclo V16.3.0 e preservado:** planejado/realizado acumulados, desvios, referência aprovada e conciliação versionada. |
| F10 · Média | A leitura de confiabilidade precisava priorizar disponibilidade por grupo, meta, MTBF e MTTR, com metodologia identificável. | `reliability.py`, `static/reliability.js`, telas web/TV | **Reorganizado no ciclo V16.3.0 e preservado:** indicadores e diferença para meta em primeiro nível, séries e cobertura explícita. |
| F11 · Média | Lista de diagnóstico do carregamento não acompanhava todos os assets locais recentes. | `static/boot.js` | **Corrigido:** inventário de diagnóstico atualizado; nenhum apagamento de fila offline como tentativa de recuperação. |
| F12 · Média | Controladores grandes e reconstrução do conteúdo de páginas aumentam custo de manutenção e potencial trabalho de DOM. | `app.py`, `static/app.js`, `render()`, `refreshData()` | **Parcial:** extraídas regras físicas e componentes comuns; extração por domínio e medição com dados reais continuam no plano. Não foi comprovado um SLA de desempenho nesta entrega. |
| F13 · Média | A exigência nova de confirmação de início bloqueou a prévia de alternativas de equipe durante a integração. | `operational_crew.py`, `crew_options` | **Regressão detectada e corrigida antes da entrega:** confirmação apenas na cópia simulada, dentro de SAVEPOINT sempre revertido; payload original e início real mantêm a confirmação obrigatória. |

**Limitações de negócio que permanecem explícitas:** turnos atravessando meia-noite não são aceitos pelo motor atual; a disponibilidade usa exposição de calendário de 24 horas e O.S. importadas, não horímetro; autorizações de dependência não têm expiração automática nem vínculo direto com uma nova identidade de baseline quando os vínculos permanecem iguais. Esses pontos exigem evolução de regra de negócio, não correção cosmética. Os registros e os comportamentos atuais foram preservados.

### UI/UX

| ID | Problema | Localização | Tratamento / implicação |
|---|---|---|---|
| U01 | Execução, presença, motivo de parada e programação eram apresentados sem uma separação consistente. | Gestão de manutenção, passaporte, agenda e oficina | Resumo comum de execução/presença/programação; “Pausada” pode coexistir com “No box · vaga ocupada”. |
| U02 | Uma ação ausente não explicava se faltava permissão, presença ou conclusão de outro serviço. | Comandos de retirada | Ação desabilitada com orientação contextual quando aplicável; servidor revalida. |
| U03 | Arraste, movimento direto e troca de frota tinham confirmações diferentes. | `static/app.js`, `static/physical-actions.js` | Intenção de movimento compartilhada, origem/destino/efeito visíveis e cancelamento sem envio. |
| U04 | Quatro ações de dependência misturavam proteção do vínculo com liberação excepcional. | Editor de dependências da reforma | Dois grupos conceituais, nomes das etapas e ações aplicáveis à seleção. As quatro capacidades são mantidas. |
| U05 | Menu lateral, faixa de módulos e barra de páginas repetem caminhos no desktop. | `nav()` em `static/app.js`, `page-registry.js` | Rótulos centralizados; remoção de uma camada de navegação fica na Parte 2, aguardando aprovação. |
| U06 | Há muitas visões de planejamento com objetivos próximos, aumentando o esforço para escolher a tela certa. | Planejamento, Gantt, resumo, aprovado e cronograma | Descrições e agrupamentos consistentes; a fusão de telas exige verificar tarefas/exports usados. Nenhuma tela foi retirada. |
| U07 | Parte da responsividade depende de combinações de CSS, transformação de tabelas e medição de conteúdo. | `responsive.css`, `fitTables()`, agenda, TV | Mantidos cartões móveis, rolagem contida para grades densas, quebra de textos e alvos de toque. Inspeção em larguras/zoom reais ainda necessária. |
| U08 | Entrar, iniciar e suspender programação podem ser interpretados como um único ato. | Agenda e gestão de rotina/reforma | Textos passam a indicar qual fato será alterado; entrada isolada não inicia, retirada posterior não reprograma. |
| U09 | O título “Manutenções finalizadas” sugeria todas as modalidades, mas a tela contém somente reforma. | Registro de páginas, TV e catálogo de layout | **Corrigido:** rótulo padrão “Reformas finalizadas”, preservando rota, filtros, conteúdo, exportações e preferências personalizadas. |

**Paralelismo explicado na interface:** autorização de dependência não cria capacidade de box, não reserva técnico e não autoriza presença em dois locais. Duas etapas da mesma frota podem usar uma vaga quando independentes e com recursos válidos; a saída exige que os serviços físicos pertinentes estejam parados/concluídos.

### Design/Padronização

| ID | Problema | Arquivos / telas | Tratamento |
|---|---|---|---|
| D01 | Alturas, paddings e regras de botões eram distribuídos por várias folhas, com controles compactos divergentes. | `style.css`, `components.css`, `interface.css`, `design-system.css` | Regras globais comuns do ciclo V16.3, classes P/M/G e aplicação nos comandos novos; densidade e preferências preservadas. |
| D02 | Espaçamentos recorrentes tinham valores literais sem uma escala explícita. | Blocos de presença, turnos, dependências e CSS compartilhado | Tokens 4/8/12/16/24/32 e uso nos blocos ajustados. O legado ainda contém valores específicos; não foi alegada conversão integral de todo CSS. |
| D03 | “Concluído” era usado na legenda de cor para avanço acima de 90%, embora 91% não encerre o serviço. | `static/layout.js`: `STATUS_LABELS`, `STATE_NAMES` | **Corrigido:** “Fase final”, mantendo limiares, chaves, cores e status operacional real. Faixa intermediária descrita até 90%. |
| D04 | Estados de foco, desabilitado e selecionado precisavam ser coerentes com o tema e a ação. | `design-system.css`, diálogos e controles | Foco visível, estado disabled, hover/active, mensagens e cores semânticas reutilizadas. A retirada não depende só da cor. |
| D05 | Cor personalizada de destaque pode exigir trocar a cor do texto para manter legibilidade. | `layout.js`, `--on-accent` | Ajuste de contraste já incorporado no ciclo e preservado; não se afirma conformidade integral de todos os temas/combinações. |
| D06 | A ordem de **17 folhas de estilo** e a alta especificidade tornam a aparência sensível a sobreposições. | `static/index.html`, folhas legadas e compartilhadas | Nova regra é delimitada; mapa estrutural registra a cascata. Consolidação exige testes visuais antes de eliminar regras. |

A paleta foi consolidada a partir da identidade existente. Trocar todas as cores sem necessidade prejudicaria reconhecimento operacional e preferências. O padrão definido na Parte 3 mantém o verde Maity e semânticas claras, com equivalentes escuros e temas configuráveis.

### Redundâncias

| ID | Redundância / acoplamento | Evidência | Estado |
|---|---|---|---|
| R01 | Decisões físicas repetidas em vários handlers | Movimentação, pausa, agenda e substituição em `app.py` / `agenda_lifecycle.py` | Guard de reforma centralizado; regras de presença de rotina extraídas. Os comandos de negócio permanecem. |
| R02 | Leitura e apresentação da presença repetidas por tela | Gestão, passaporte, oficina e rotina | Novo `static/physical-actions.js` compartilhado para resumo, bloqueios e intenção de movimento. |
| R03 | Rótulos de menu e títulos separados | Navegação/títulos | Registro único `page-registry.js` preservado. |
| R04 | Seletores e tokens reescritos em camadas sucessivas | CSS legado + `design-system.css` + tema dinâmico | Dívida residual. Repetição de seletor não prova que a regra é dispensável: pode representar tema, breakpoint, TV ou impressão. |
| R05 | Grandes controladores continuam acumulando renderização, formulários e coordenação | `static/app.js`, `app.py` | Extração pontual entregue; divisão gradual recomendada. Substituir todo o framework não foi demonstrado como necessário. |
| R06 | Documentos de versões antigas convivem com o manual atual | `MANUAL_GERAL_PCM.*`, `docs/historico/`, notas versionadas | Cabeçalhos distinguem atual/histórico; histórico preservado. Separação do pacote de distribuição é sugestão sujeita a aprovação. |

## Parte 2: Sugestões de Remoção (Aguardando minha aprovação)

**Nenhuma funcionalidade, tela, exportação, tema, modalidade de manutenção ou histórico de negócio foi removido nesta revisão.** Os itens abaixo são propostas para uma etapa posterior.

| Proposta | Remoção/consolidação sugerida | Impacto positivo | Condição antes de executar |
|---|---|---|---|
| A | Retirar a faixa superior de módulos no desktop quando o menu lateral estiver aberto. Manter o menu lateral e a navegação local de páginas. | Menos repetição e mais altura útil, sobretudo em telas com muitos filtros. | Aprovação do usuário e conferência das larguras; preservar todos os destinos, favoritos, rotas e a navegação móvel. |
| B | Eliminar somente declarações CSS comprovadamente redundantes após consolidar cada componente. | Menos conflitos e menor esforço para alterar botões, espaçamentos e estados. | Aprovação da limpeza proposta e comparação visual em claro/escuro, densidades, celular, TV e impressão. A análise de seletor, sozinha, não autoriza apagar uma regra. |
| C | Separar manuais/revisões históricas em um arquivo de documentação legado, conservando-os no repositório e no arquivo histórico. | Pacote de operação mais fácil de consultar; reduz o risco de seguir uma instrução antiga. | Aprovação e revisão dos links. Não envolve apagar auditoria, baselines ou histórico do banco. |

Não recomendo excluir Curva S física/financeira, confiabilidade, planta, centros de custo, rotina, baseline ou exportações sem evidência de uso e análise das dependências. Visões próximas não são automaticamente inúteis: algumas são planejamento, outras compromisso aprovado e outras execução.

**Decisão solicitada:** aprovar A, B e/ou C separadamente, ou manter a organização atual. A entrega corrigida independe dessa decisão.

## Parte 3: Plano de Correção e Design System Básico

### Plano priorizado

| Prioridade | Ação | Situação nesta entrega | Critério de aceite |
|---|---|---|---|
| P0 | Unificar integridade física e concorrência | Implementado | Saída de frota com etapa ativa recusada; movimento antigo recusado; nenhuma escrita parcial. |
| P0 | Entrada antes do início e retirada posterior à pausa | Implementado | Presença correta, sem HH na chegada; avanço/motivo/visitas preservados. |
| P0 | Proteger presença contra edição/cancelamento/reprogramação | Implementado | Nenhuma alteração administrativa simula saída física ou apaga visita registrada. |
| P1 | Comandos claros e apresentação comum de estados | Implementado | Mesmas mensagens de origem/destino/efeito, bloqueios visíveis e confirmação cancelável. |
| P1 | Aplicar padrões de controles e legendas | Implementado no sistema comum e fluxos ajustados | P/M/G, toque mínimo, foco, texto quebrável e “Fase final” sem falso encerramento. |
| P1 | Preservar turnos, custos e confiabilidade | Integrado | Suítes de cadastros, cálculos, conciliação, escopo e UI continuam aprovadas. |
| P1 | Homologação visual e operacional real | Pendente de ambiente/dados reais | Chrome/Edge, celular, TV, Windows e amostra da oficina aprovados pelo roteiro. |
| P2 | Extrair comandos e renderizadores por domínio | Próxima etapa gradual | Módulos menores, contratos públicos preservados, mesmas regressões aprovadas. |
| P2 | Consolidar CSS por componente | Proposta B, aguardando aprovação | Diferenças visuais avaliadas; nenhum estado, tema ou tela perdido. |
| P2 | Medir e otimizar renderização/carga | Pendente de medição representativa | Registrar p95, tempo de render, tamanho de estado, volume e concorrência antes de estabelecer metas. |
| P3 | Jornada que atravessa meia-noite e governança de autorizações | Evolução de regra a definir | Exemplos reais, critério de data operacional e política de revalidação aprovados antes da mudança. |

### Paleta padronizada

Os valores abaixo são o **padrão claro Maity**. Cores customizadas, presets, modo escuro e preferências pessoais continuam disponíveis. A UI utiliza tokens semânticos, para que esses recursos permaneçam compatíveis.

| Papel | Token / cor clara | Uso |
|---|---|---|
| Primária de ação | `--accent` **#155A43** | Salvar, iniciar e confirmar a ação principal. |
| Identidade e destaque | `--visual` **#105B43** | Destaques de estrutura, indicadores e seleção. |
| Secundária informativa | `--blue` **#295DA3** | Informação, planejado, links e foco. Botão secundário usa superfície neutra. |
| Sucesso | `--green` **#146A50** | Resultado válido e estados positivos, acompanhados de texto. |
| Atenção | `--amber` **#86570E** | Pendências, desvios e necessidade de conferência. |
| Erro / risco | `--red` **#A6342D** | Bloqueio, falha e ações destrutivas identificadas. |
| Fundo da página | `--bg` **#EDF4EF** | Plano de fundo. |
| Superfície | `--surface` **#FCFFFD** | Cards, formulários e diálogos. |
| Superfície secundária | `--subtle` **#E5F1E9** | Blocos auxiliares e botões secundários. |
| Bordas | `--line` **#D1E1D6** | Separadores e contornos. |
| Texto principal | `--text` **#143127** | Conteúdo e títulos. |
| Texto auxiliar | `--muted` **#49665A** | Metodologia, orientação e informações secundárias. |

No escuro, os tokens centrais são fundo **#0A111C**, superfície **#111D2C**, texto **#F2F7FC**, auxiliar **#A9B9CA**, borda **#2A3E54**, primária **#15805C**, azul **#71D6FA**, verde **#5DE1B4**, âmbar **#FFC373** e vermelho **#FF939C**. O texto de botões primários usa `--on-accent`, calculado para a cor configurada.

### Tipografia e números

Fonte padrão: **Segoe UI Variable Text / Segoe UI / fonte do sistema**. Não foi introduzida dependência de fonte externa. Escala base: rótulos auxiliares 12 px, texto compacto 13 px, corpo/controles 14 px, referência 16 px, subtítulos 18 px e títulos de seção 21 px, antes dos ajustes de escala configuráveis. Cabeçalhos e ações usam peso visual consistente; números financeiros e indicadores usam algarismos tabulares quando configurado.

O texto auxiliar contém contexto, não deve esconder a decisão necessária. Botões recebem verbo e objeto: “Confirmar retirada do box”, “Iniciar atividade”, “Salvar avanço”. Cor e ícone complementam o texto.

### Espaçamento e botões

Escala de espaçamento: **4, 8, 12, 16, 24 e 32 px**, exposta como `--space-1` a `--space-6`. Há uso nos blocos de presença, turnos e dependências ajustados. Raios padrão: 8 px para controles, com variações de 4/10/14/20 px existentes para níveis de superfície; o editor de layout continua podendo alterar o raio.

| Tamanho | Classe | Altura mínima de referência | Uso |
|---|---|---:|---|
| P | `.btn-compact` | 36 px | Ações compactas em contexto de tabela/lista. |
| M | `.btn-default` | 40 px | Ações usuais e secundárias dos novos fluxos. |
| G | `.btn-large` | 48 px | Confirmações físicas de maior destaque. |
| Toque | regra de tela pequena / ponteiro coarse | 44 px, conservando G em 48 px | Evita que P/M permaneçam pequenos em operação por toque. |

Os controles comuns existentes mantêm a densidade configurada: compacta 36, confortável 40 e ampla 44 px. As classes explícitas acrescentam consistência sem revogar essa preferência. São **alturas mínimas**: rótulos longos podem aumentar a altura para não cortar texto. Ícones do mapa, pontos de gráfico e geometrias da planta não são tratados como botões de formulário.

Estados previstos: normal, hover, active/selecionado, foco por teclado, disabled e processamento. A ação desabilitada que depende de regra operacional apresenta a causa visível. Movimento reduzido respeita a preferência do sistema. Nenhum desses ajustes substitui a inspeção visual em dispositivo real.

### Navegação e layout

A navegação mantém os sete grupos atuais: **Visão geral, Operação, Programação, Desempenho, Financeiro, Planejamento e Administração**. Títulos e rótulos vêm de `page-registry.js`. O controle de visibilidade de menu continua separado da autorização de acesso no servidor.

Cada tela deve priorizar título/contexto, indicadores essenciais, ação principal, conteúdo e detalhes. Custos coloca a Curva S e desvios antes das listas de lançamento; confiabilidade coloca disponibilidade/meta/MTBF/MTTR antes das análises secundárias. Gestão de manutenção coloca execução, presença e impedimento antes das ações.

Em celular, ações novas quebram linha, textos longos não forçam largura e os controles respeitam toque. Tabelas simples podem virar cartões; grades temporais preservam estrutura com rolagem contida. No desktop, a densidade permite comparar mais informações. TV conserva escala, paginação e preferências próprias. Reduzir a navegação duplicada segue como proposta A, sem remoção automática.

## Parte 4: Projeto Refatorado

### Conteúdo da entrega

O ZIP contém o projeto completo atualizado, incluindo servidor, interface, testes, documentação, iniciador de homologação e executáveis Windows fornecidos. O novo relatório não substitui o código: os arquivos funcionais foram efetivamente editados e exercitados.

| Caminho | Entrega |
|---|---|
| `codigo/reform_physical.py` | Validação compartilhada da retirada de reforma. |
| `codigo/routine_presence.py` | Presença física de rotina independente do trabalho produtivo. |
| `codigo/app.py`, `codigo/agenda_lifecycle.py` | Movimentação, pausa, agenda e substituição integradas ao guard comum. |
| `codigo/routine_maintenance.py`, `codigo/routine_lifecycle.py`, projeções e calendário | Entrada pré-início, retirada, paralelismo, visitas e proteção contra perda de presença. |
| `codigo/static/physical-actions.js` e consumidores | Resumo, bloqueios, intenção e confirmação de movimentos. |
| `codigo/static/design-system.css`, `layout.js`, `boot.js` | Escala visual, legendas e diagnóstico atualizados. |
| `codigo/tests/test_v1632_*.py`, `check_v1632_physical_ui.mjs` | Regressões da revisão e contratos de interface. |
| `codigo/docs/auditoria-v1632/` | Inventário, mapa, métricas, diagnóstico, plano e sugestões de remoção. |
| `codigo/MANUAL_GERAL_PCM.md` e `.html` | Manual atualizado com o fluxo e a compatibilidade. |
| `validacao/`, manifestos SHA-256 | Resultados, gate e verificação dos arquivos do pacote. |

### O que foi preservado

Turnos e vínculos; escalas e ausências; Curva S física e financeira; conciliação; disponibilidade por grupo/meta/MTBF/MTTR; planejamento e baseline; reforma, corretiva, preventiva e centro de custo; autorizações de dependência; agenda, Gantt, planta e TV; exportações; histórico; contas, permissões, backup, recuperação e atualização. As validações novas recusam movimentos incoerentes, sem excluir as operações legítimas.

### Validação e limite do aceite

Resultado da rodada final: **215 de 215 verificações executadas aprovadas, zero falhas**, com impressão digital do código **`6db81cc05c2d1eeefc74668b`**.

| Etapa | Resultado final |
|---|---|
| Python | 1.463 testes coletados em 142 módulos: **1.462 passaram e 1 foi pulado pelo próprio teste**. |
| Node | **70 verificações aprovadas**, incluindo comportamento e DOM simulado. |
| Análise estática | **3 verificações aprovadas**: sintaxe Python, Ruff e sintaxe JavaScript. |
| Navegador | **43 verificações não executadas**; não há evidência visual nova de navegador real. |
| Iniciadores Go | `go vet` / `go test` não executados porque o compilador não está disponível. |

As 215 verificações são os módulos/etapas do executor; não devem ser somadas aos 1.463 testes como se fossem casos distintos. A opção `--browser` não foi usada porque o ambiente não dispõe da execução de navegador necessária. O relatório bruto preserva o motivo padrão do executor e as marcações de itens pulados.

Consulte o resultado canônico e o resumo `validacao/RESULTADO_V16.3.2.txt` para contagens finais, impressão digital, itens pulados e gate. As regressões incluem HTTP autenticado, tabelas antes/depois de recusas, versões antigas, reenvio, equipe, prioridade, ocupação paralela e formulários reais executados sobre DOM simulado. O ZIP é verificado por CRC e manifestos, e o pacote extraído passa pelo gate.

O código é entregue como **candidata de homologação**. Permanecem pendentes: aparência/interação em Chrome/Edge reais, Windows/IIS/OneDrive, compilação dos iniciadores Go e conciliação com uma amostra corporativa. Teste pulado não é teste aprovado; um print histórico não comprova a aparência atual. Esta entrega não declara ausência de todos os defeitos nem conformidade integral de acessibilidade.

### Como abrir e conferir

1. Extraia em uma pasta nova e abra `INICIAR_PCM_LOCAL.cmd`.
2. Informe um backup para produzir cópia isolada ou crie base vazia. O arquivo de origem é preservado.
3. Crie a senha de homologação e use a conta apresentada no terminal. O iniciador local desliga e-mail e sincronização automática de fontes.
4. Execute o roteiro de `docs/V16.3.2-FLUXO-FISICO.md` e confira uma amostra de custos e indicadores conhecidos.
5. Conserve o aplicativo e a cópia anterior. O esquema permanece 20, mas presença pré-início e confirmações obrigatórias são contratos novos; versão antiga não deve operar sobre a base nova sem conciliação.

Nenhuma aprovação de remoção é necessária para usar as correções entregues. Somente as propostas A/B/C da Parte 2 aguardam a decisão do usuário.
