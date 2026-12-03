# PCM Maity V16.4.3 · Projeto completo

Este ZIP reúne o projeto completo com o painel de Layout reorganizado e uma barra de apresentação compacta no Modo TV. Extraia a pasta `curva-s` em um diretório novo. Para homologação, use dados fictícios ou uma cópia independente do banco.

## Correções incluídas

| Área | Mudanças |
|---|---|
| Resumo Geral | Exceções seguem o grupo escolhido. O recorte e a data de corte aparecem na tela. Os percentuais de pontualidade usam frotas com prazo comparável. A decisão do dia informa recomendações do servidor e evita inferir capacidade total em perfis restritos. |
| Curva S física | A troca de escopo preserva a data consultada e o foco. O gráfico oferece tabela e CSV com o recorte e distingue compromisso aprovado de adicionais. A fila da oficina está agrupada com os impedimentos, com indicação do escopo de cada consulta. |
| Curva S financeira e orçamento | Desvio calculado na população comparável. O total identifica a comparação indisponível. O orçamento diferencia zero de remoção, conserva rascunhos entre abas e permite revisar conflito de gravação. |
| Confiabilidade | Validação do período junto ao filtro, retenção do resultado na falha, cobertura explícita, exportação no recorte e critérios em campos estruturados com prévia. |
| Fila, Frotas, Finalizadas e Oficina | Formulário de espera informa o efeito de cada ação. A confirmação respeita a aptidão e a vaga, com nova leitura sem duplicar a gravação. Parada total aparece separada da execução produtiva. Há filtro de prazo em Finalizadas e nova tentativa para passaporte e trajetória. |
| Planejamento e programação | Dicas do Gantt seguem o filtro. As versões do plano mantêm filtros próprios e devolvem foco à consulta anterior. Rascunhos e gravações confirmadas sobrevivem a falhas de leitura. |
| Administração, Layout, TV e Planta | A prioridade é descrita conforme a regra do servidor. O layout preserva rascunho e apresenta a versão vigente em caso de conflito. A prévia da planta usa os vínculos do rascunho e a edição valida a geometria antes de salvar. |
| Acesso, histórico, central e manutenção | Recuperação de acesso com contexto, histórico com recorte e diferenças, pausa e recuperação de consultas da Central, acompanhamento das fases de atualização no PCM Server e erro SMTP específico quando a conta do serviço não consegue guardar a credencial. |

Na **Curva S financeira**, **Escopo com orçamento** e **Realizado total** usam o mesmo período. O eixo inclui todo o horizonte do plano aprovado das frotas selecionadas e se estende quando existem lançamentos em datas anteriores ou posteriores. A linha do realizado termina no corte. O planejamento futuro mantém as datas da referência financeira aprovada.

O filtro **Grupo** recorta a curva, o desvio e o ranking de equipamentos. O desvio por grupo compara o orçado e o realizado até o corte para a mesma população. Os equipamentos aparecem por custo realizado, do maior para o menor.

Em **Custos e materiais → O.S. para conferir**, o administrador com permissão financeira encontra os custos importados já apropriados em frotas cadastradas cuja O.S. ainda não aparece em um apontamento iniciado da mesma frota. **Manter custo** confirma o valor existente. **Excluir do realizado** retira o valor dos indicadores e conserva o lançamento de origem e a decisão no histórico. **Reabrir** volta a aplicar a classificação vigente. Uma importação idêntica conserva a decisão. Revise novamente quando a composição do custo mudar.

No **Painel de custos**, a Curva S informa quando falta orçamento aprovado ou quando o recorte está sem valores datados e oferece o próximo passo conforme o acesso da conta. **Conferir avanço físico** transfere os filtros visíveis e o modo de visualização para a Curva S física.

No **Modo TV**, o **Painel de custos** mostra **Curva S financeira**, **Grupos e desvios** e **Equipamentos mais caros** no mesmo quadro. O **Planejado total** usa o orçamento aprovado do período geral. O desvio compara o realizado do escopo orçado com esse total, também por grupo. **Confiabilidade** reúne **Disponibilidade**, **MTBF** e **MTTR**, tendências e disponibilidade por grupo no seu quadro. A sequência e a duração continuam definidas na programação do perfil.

Em **Oficina digital → Planta 3D**, a fila lateral lista os boxes com espera e as frotas na ordem operacional. Clique em **Fila por box** para recolher a lista e liberar espaço para o mapa. Clique na faixa lateral para reabrir. A opção funciona também no Modo TV e cada modo lembra sua escolha no navegador. Com a fila expandida, selecione um box vinculado ao mapa para enquadrá-lo.

Na tela dedicada **Fila por box** do Modo TV, cada cartão mostra frota, etapa, tempo de espera e motivo. Inclua a tela na **Ordem de exibição**. A opção **Mostrar fila na Planta 3D** controla a disponibilidade do painel lateral na TV.

## Painel de custos, Planejamento e Reformas finalizadas

- **Painel de custos.** Comece pela Curva S financeira para acompanhar todo o período do planejamento. Abaixo do gráfico, consulte **Grupos e desvios** e **Equipamentos mais caros**. A faixa de exceções indica valores fora do orçamento aprovado, lançamentos sem data e O.S. a conferir, conforme o recorte e o acesso da conta.
- **Planejamento.** Escolha o escopo, simule e revise o cenário. Na revisão, confira a referência vigente, os impactos e as ações de aprovação disponíveis para a sua conta.
- **Reformas finalizadas.** Use a lista por data para consultar cada frota ou alterne para **Por grupo**. A situação do prazo e a liberação técnica aparecem em campos próprios. Abra a ficha pela linha da frota ou exporte o recorte.

Em **Administração → Layout e Modo TV**, os itens **Painel de custos** e **Confiabilidade** entram uma vez cada na sequência. Em **Padrão global → Exibição e rotação**, desmarque **Mostrar Grupos e desvios** ou **Mostrar Equipamentos mais caros** para ocultar o bloco dentro do quadro. A faixa **Exceções de custos** pertence à navegação web e pode ser ocultada por perfil em **Central de Administração → Telas, plantas e gráficos**.

No Modo TV, a Curva S financeira e a Planta 3D se ajustam ao espaço abaixo dos controles. Em Ocupação e Fluxo do box, **Próxima tela** percorre os cartões que excedem a altura antes de trocar de quadro. Em janelas estreitas, abra **Modo TV** pelo menu lateral.

## Painel de Layout

Abra **Administração → Layout e Modo TV**. Em **Modo TV**, escolha o padrão global ou o perfil, busque as telas por nome ou grupo e organize a sequência. Use **Pré-visualizar na TV** para conferir o rascunho. Os ajustes complementares reúnem tempos, seções visíveis, limites e TVs conectadas.

Use **Aparência** para ajustar o tema e a tipografia e conferir a amostra. Em **Telas e blocos**, configure a visibilidade, os nomes e a disposição dos blocos. As três áreas compartilham o comando **Salvar layout**.

Durante a apresentação, a barra mostra o quadro atual, a navegação e a pausa. Abra **Opções** para usar tela cheia, consultar o estado dos dados, aplicar filtros disponíveis, acessar os atalhos entre quadros ou sair. O alerta de dados desatualizados aparece na barra.

## PCM Server

- **Visão geral.** Confira o estado da aplicação Python, o **Tempo online**, o **Serviço web** e a proteção dos dados. O serviço web corresponde ao HTTP privado, HTTPS direto ou IIS configurado. Use os detalhes da instalação para conferir a versão e a pasta da instância ativa.
- **Dados e backups.** Consulte a cópia local, os resultados por destino, a próxima verificação estimada e o último ensaio. Para uma réplica em pasta OneDrive, confira o envio no próprio OneDrive. A política de frequência e retenção pode ser revisada na seção de backups.
- **Diagnóstico e atualização.** Confira a próxima ação para cada impedimento e copie o resumo para a TI quando necessário. **Atualizar ou migrar** direciona a operação conforme a política de assinatura e o esquema do banco.

Para gerenciar um PCM que já iniciou com o Windows, abra os iniciadores do pacote novo na conta autorizada. Use **Mais ações → Parar** no PCM Server ou **Parar servidor e fazer backup** no PCM_Parar. Se o **Gerenciador de versões** abrir primeiro, use **Encerrar servidor atual**. Aguarde a confirmação da parada e da cópia. Se a tela informar porta indisponível e a instância continuar sem identificação, confira a instalação vinculada em **Inicialização com Windows** com a TI. Em modo IIS, a parada encerra o backend do PCM. O IIS continua sob a administração da TI.

## Integridade e homologação

O arquivo `MANIFESTO-INTEGRIDADE.sha256` identifica cada arquivo desta cópia. O `SHA256SUMS` preserva o manifesto dos iniciadores Windows fornecidos no pacote original, que também foram preservados byte a byte. Esses hashes verificam a integridade. A distribuição oficial assinada exige o procedimento da TI.

A versão técnica desta cópia é 16.4.3 e o esquema SQLite é 22. Consulte `docs/TESTES.md` para os comandos da suíte. O cenário `tests/check_restored_browser.py` valida a abertura das rotas e o fluxo do Resumo Geral e da Curva S física com uma base fictícia.

### Verificações desta cópia

- O Chromium com banco fictício verificou a configuração do painel de Layout, a sequência por perfil e a prévia. Ao retornar da prévia, o foco volta ao botão e o rascunho permanece em edição.
- Os iniciadores Windows conservam os binários originais. A homologação nativa do Windows segue o procedimento da instalação.

## Apontamento compacto e reformas fora da fila ativa

Em **Apontar atividade**, selecione a ação para ver os campos necessários. Consulte a referência e a reserva em **Planejamento**. Dependências, histórico e exceções ficam nos controles de consulta da etapa. A confirmação da equipe e da presença aparece de acordo com a ação e as regras de operação.

Em **Oficina digital → Fila por box → Reformas fora da fila ativa**, confira próxima etapa, destino quando conhecido e situação da presença. Isso inclui reformas iniciadas com trabalho pendente que ficaram sem espera ativa. Quando disponível, **Registrar espera** abre a confirmação com a etapa e o box sugeridos. A contagem da espera começa no novo registro. A entrada física e o início da execução continuam sendo confirmações próprias.

A regressão de navegador usa uma frota fictícia com quatro etapas encerradas e uma quinta fora da programação. Ela verifica a exibição do acompanhamento, a sugestão do destino, o escopo de acesso e a passagem para a fila depois do registro da espera.

## Execução de reforma e programação semanal

Registre a espera, confirme a entrada e aponte o trabalho pela Oficina digital ou pelas etapas da frota. A programação semanal fornece a previsão. A entrada e o início verificam o box, a equipe disponível e as dependências técnicas do cadastro vigente. Se o box previsto estiver indisponível, confira as opções compatíveis na entrada física. Uma suspensão explícita do atendimento exige reativação.

## Oficina 24 horas e jornada 5×1

1. Em **Administração → Calendário da oficina → Editar calendário**, marque **Oficina aberta 24 h por dia** para incluir fins de semana e feriados. Conserve os dias e horários padrão para quem ainda usa esse cadastro.
2. Em **Administração → Turnos → Adicionar turno**, informe a escala **5x1** e os horários. Por exemplo, `22:00–06:00` registra oito horas e termina no dia seguinte. Uma escala 5×1 tem cinco dias de trabalho e um de folga. A folga muda de dia da semana a cada ciclo.
3. Em **Equipes e executantes**, atribua o turno e informe o primeiro dia de trabalho do ciclo de cada pessoa. O turno fornece a escala e os horários. A data alinha a sequência de trabalho e folga de cada executante.

Quando o quinto plantão começa na sexta às 22h, ele termina no sábado às 6h. A folga do sábado impede o início de outro plantão naquele dia. O ciclo pode voltar no domingo às 22h. Consulte a escala cadastrada para confirmar cada caso.

A reforma permite registrar pausa, impedimento ou observação durante a madrugada. Uma edição de pendência pode ser salva fora da jornada. Para iniciar ou retomar o trabalho, confirme o box e a equipe em jornada, conforme as regras da etapa. O pacote conserva as jornadas e escalas existentes até a alteração explícita no cadastro.

## Evolução da arquitetura, da operação e da Administração

Em **Central de Administração → Telas, plantas e gráficos**, escolha uma tela e um perfil. Use **Exibir**, **Ocultar** ou o padrão herdado por bloco. As Plantas 2D e 3D têm controles separados na Oficina. A seção **Telas no menu** configura a navegação global. **Usuários** configura o acesso, e **Layout e Modo TV** configura a sequência da apresentação.

- **Oficina e apontamento.** A lista de boxes é a visão inicial. Busca, seleção e filtros acompanham as plantas e a aba de movimentações. O Modelo 1 mantém a confirmação acessível em telas estreitas e distingue gravação confirmada de leitura pendente.
- **Regras da reforma.** Retirar reserva conserva a suspensão. Uma espera nova exige box vigente e compatível. Espera existente com destino vencido mantém histórico e pede revisão. A entrada em outra etapa ou box exige confirmação e registra o redirecionamento. A execução usa a situação real da oficina.
- **Gestão.** O Resumo prioriza decisões e separa frotas sem prazo da pontualidade comparável. PDF e Curva S física usam a mesma base no recorte aprovado. O PDF pode ser preparado em segundo plano. A Programação exporta dados pesquisáveis e mantém a opção de apresentação visual. A Confiabilidade oferece tabelas de comparação, conciliação de O.S. paginada e exportação do recorte.
- **Confiabilidade e suporte.** A Central do sistema distingue aplicação, HTTPS corporativo, cópia local, réplica e ensaio de recuperação. As fontes executam uma busca por vez e registram tentativas. Envios SMTP com resultado incerto ficam disponíveis para conciliação. Reenvios de apontamento retornam o recibo da gravação original.
- **Ações sensíveis.** A Administração pode pedir a senha para reconfirmar a identidade. A confirmação vale cinco minutos. No Windows a proteção da credencial SMTP usa DPAPI. Fora do Windows, use `PCM_SMTP_PASSWORD` administrada pelo serviço ou, para persistir pela interface, uma `PCM_SMTP_VAULT_KEY` Fernet válida e a biblioteca `cryptography`. Credenciais antigas podem precisar de reprovisionamento ao restaurar uma cópia anterior à rotação.

### Verificação e desempenho

Os ensaios usam bases fictícias. Para reproduzir a leitura condicional, execute `python3 tools/medir_operacao.py --frotas 72 --etapas 7 --clientes 6 --pedidos 16 --condicional --saida /tmp/pcm-medicao.json` em um ambiente de teste. A fase sem gravações permitiu respostas HTTP 304 nas 96 consultas, sem corpo de dados. O ensaio via loopback não representa a rede da oficina nem estabelece uma meta de latência para produção. A retenção e a auditoria da telemetria continuam separadas da base operacional.

A homologação nativa do executável Windows, IIS, DPAPI e SMTP corporativo permanece a cargo do ambiente de implantação. O pacote conserva os executáveis originais e o esquema 22. A assinatura de distribuição segue o processo corporativo.

O preparo do PDF é temporário no processo do servidor. O resultado pode ser consultado por até 15 minutos. Após reiniciar o processo, solicite o relatório novamente. Para substituir outra cópia identificada como 16.4.0, confira explicitamente a pasta do código em uso e a pasta do pacote novo no Gerenciador de versões.
