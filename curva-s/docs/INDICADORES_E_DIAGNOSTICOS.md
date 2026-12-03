# Indicadores rastreáveis e diagnóstico da instalação

Esta revisão mantém a Curva S financeira, a metodologia de confiabilidade e a infraestrutura SQLite existentes. Acrescenta a conferência dos números, o detalhamento das fontes e a identificação da instância que está operando. Não altera a baseline ao apontar ou movimentar uma frota.

## Custos: corte, grupo, frota, O.S. e lançamento

O Painel de custos usa `financialSnapshot` como referência comum para os cartões, o desvio por grupo e o novo bloco **Conferir valores e lançamentos**. O corte é o dia devolvido pelo servidor. Planejado acumulado, realizado acumulado e desvios em R$ e % são comparados no mesmo corte. Ausência de referência e orçamento zero continuam distintos.

O bloco permite selecionar grupo, depois frota e O.S. A relação de lançamentos tem páginas de 25 registros; a exportação inclui todos os registros do recorte, não somente a página visível. Há exportações separadas da comparação por frota e dos lançamentos. Ambas registram corte e identificadores das referências financeira e física. Valores de O.S. e descrição são escapados para CSV; textos que parecem fórmulas não são executados pela planilha.

A seleção de O.S. apresenta seu subtotal explicitamente. O total da frota permanece identificado, evitando confundir uma O.S. com toda a manutenção. Orçamento por O.S. não é inventado quando a aprovação existe apenas por etapa ou frota.

O detalhamento mostra fontes e efeitos separados:

| Fonte ou condição | Tratamento |
|---|---|
| Importado com data | Compõe o realizado e a Curva S até o corte. |
| Manual conciliado como adicional | Compõe o realizado uma vez. |
| Manual confirmado como duplicado | Fica identificado na conciliação e não é somado novamente. |
| Manual pendente | Permanece visível como pendência, fora do realizado. |
| Lançamento sem data | Compõe o total vinculado; fica fora da série temporal. |
| Saldo observado | Usa saldo inicial e variações entre coletas; não soma o saldo completo repetidamente. |

`financial-ledger.js` reconstrói o saldo de uma O.S. pela última observação disponível até o corte e pelo vínculo registrado naquela observação. Uma mudança posterior de frota não reatribui silenciosamente o histórico. O detalhamento é confrontado com a série acumulada. Havendo diferença por registros ou associações indisponíveis, a interface a sinaliza; não cria valores para fazer o total fechar.

Os totais usam somente as frotas do recorte autorizado. A página, o modo TV e as exportações compartilham o cálculo financeiro. Gastar menos que o previsto não significa, isoladamente, economia: o avanço físico precisa ser considerado junto com o desvio.

## Confiabilidade: método e bases do cálculo

O método continua sendo **calendário de 24 horas por dia ativo**, a partir das O.S. importadas. Não se trata de MTBF calculado por horímetro. A disponibilidade da frota, de cada grupo e do conjunto utiliza as exposições efetivas; não é uma média simples das porcentagens dos grupos.

O novo bloco **Conferir o cálculo** apresenta:

- período e corte exclusivo, momento do cálculo e fonte;
- exposição, horas disponíveis e horas paradas depois de unir sobreposições;
- falhas iniciadas na janela e falhas encerradas que compõem o MTTR;
- soma de horas de reparo usada no numerador do MTTR;
- frotas com cobertura confirmada, com evidência parcial, sem dados suficientes e inativas;
- classificação exclusiva das O.S. consideradas ou excluídas, com contagens que fecham com a fonte autorizada.

O histórico de uma frota permite consultar todas as páginas de até 200 O.S. Cada linha informa se conta como falha, se compõe o MTTR, suas horas individuais no período e se estava aberta no corte. Uma O.S. encerrada depois do corte é mostrada como aberta naquele corte, mesmo que hoje já esteja encerrada. As horas individuais podem se sobrepor; o total de indisponibilidade utiliza a união dos intervalos.

**Exportar indicadores e bases do cálculo** inclui todas as frotas calculadas, e não somente o Top 10. A exportação de O.S. é explicitamente da página visível; a paginação permite consultar as demais. O ranking e suas exportações anteriores permanecem disponíveis.

O relatório obedece ao escopo de frotas da conta também nos detalhes, inventário de motivos, critérios específicos e filtros. A manutenção global da fonte continua exigindo a autorização de cadastro correspondente. O acesso de leitura ao indicador não concede acesso à administração dos dados.

### Amostra numérica de regressão

O teste `test_indicator_traceability.py` usa uma base sintética conhecida: duas frotas em Tratores e uma em Colhedoras, janela de dois dias, com uma frota ativa apenas no segundo dia. Uma quarta frota está arquivada sem vigência ativa.

| Quantidade | Resultado esperado |
|---|---:|
| Exposição total | 120 h |
| Tempo parado após união de sobreposições | 30 h |
| Tempo disponível | 90 h |
| Falhas iniciadas no período | 3 |
| Falhas encerradas até o corte | 2 |
| Duração somada dos reparos encerrados | 26 h |
| Disponibilidade total | 75% |
| MTBF | 30 h |
| MTTR | 13 h |
| Sobreposição removida do tempo parado | 6 h |
| Disponibilidade do grupo Tratores | 58,33% |

Há testes adicionais para cobertura incompleta, período sem dados, paginação, filtro por grupo, O.S. aberta no corte, fontes financeiras duplicadas, saldo histórico, transferência de associação entre frotas e exportações coerentes.

## Central do sistema: medir antes de dimensionar

A telemetria do servidor mantém a janela móvel de cinco minutos. As rotas passam a apresentar média, p95 e maior duração, além das falhas. A Central do sistema identifica a versão, a pasta de código, o banco efetivamente aberto e o endereço/porta da instância que respondeu à consulta. A rota continua restrita à administração autorizada.

O bloco **Desempenho desta aba** acrescenta medições locais de consulta/gravação, leitura de estado, montagem de tela, atualização e carga. Quando o navegador oferece as APIs necessárias, também registra duração de rede, tamanho recebido e tarefas longas. Os modos desktop, celular, TV e 3D são identificados pelas chamadas da aplicação.

As amostras ficam somente na memória da aba: limite de 500 eventos e janela de cinco minutos. Não se gravam nomes de pessoas, conteúdo de formulários, credenciais, parâmetros de URL nem dados operacionais. Não há envio dessas amostras ao servidor. Ao atingir o limite, o painel informa que a janela foi truncada.

A duração de montagem é do JavaScript instrumentado, não uma certificação do tempo até o último pixel. Rede e consulta podem observar partes do mesmo pedido; não devem ser somadas. Tamanho ausente significa que o navegador não o disponibilizou. As medições não definem, por si sós, uma quantidade máxima de usuários.

O ensaio reproduzível `tools/medir_operacao.py` mede leituras e gravações concorrentes sobre base sintética, conferindo os apontamentos depois da carga. Seu resultado deve ser lido com o volume, número de clientes, quantidade de amostras e ambiente registrados no próprio relatório. Uma amostra breve em Linux não substitui o ensaio no servidor da oficina.

## PCM Server: configuração e execução são estados diferentes

A Visão geral recebe os cartões **Versão em execução** e **Atualização**, além do atalho **Conferir instalação em execução**. O detalhamento copiável mostra versão do painel, versão do supervisor, pastas, base configurada, base ativa confirmada, endereço, porta, modo, confirmação de cópia, ensaio de recuperação e resultado da atualização.

A base é tratada como ativa confirmada somente quando o processo está em execução, o sinal é recente, a geração corresponde à base atual e o caminho publicado corresponde ao configurado. Sinal antigo, caminho ausente e geração de outra base não produzem o estado Pronto. Cópia e ensaio de outra geração também não são apresentados como aprovação da base atual.

A leitura do estado da atualização usa somente campos de apresentação. Tokens internos e o diário bruto da transação não são exibidos. A revisão não modifica o processo existente de validação de assinatura, backup, verificação de recuperação e retorno à versão anterior.

## Roteiro de aceite no ambiente real

Os testes automáticos desta entrega exercitam cálculos, contratos, HTTP e DOM simulado. **Navegador real, Windows, renderização da TV e uso prolongado do 3D não foram certificados por esses testes.** As verificações abaixo devem ser registradas na cópia de homologação, com versão e banco identificados.

| Ensaio | Procedimento e evidência de aceite |
|---|---|
| Curva S | Conferir uma amostra com valor conhecido, duplicado manual, lançamento sem data, estorno e coleta de saldo. Cards, tabela e CSV devem fechar no mesmo corte. |
| Confiabilidade | Conferir O.S. que atravessa o corte, sobreposição, frota sem cobertura e grupo com diferentes vigências. Registrar numeradores e denominadores, não apenas os indicadores finais. |
| Escopo | Usar Gestor restrito e consultar painel, histórico, filtros e exportação. Não devem aparecer frotas nem motivos exclusivos de outra área. |
| Desktop/celular | Percorrer teclado e toque em claro/escuro e densidades disponíveis; conferir foco, rolagem contida, rótulos, modal e campos sem corte de texto. |
| TV | Reproduzir a mesma seleção de período/grupo da página; observar pelo menos um ciclo completo, troca de páginas, pausa e atualização automática. Comparar números com a página. |
| 3D prolongado | Usar uma base representativa durante período acordado pela oficina; alternar seleção, pausa/retorno e telas. Anotar congelamentos, perda de contexto, tarefas longas e evolução de memória quando o navegador a disponibilizar. Não aprovar apenas por iniciar sem erro. |
| Concorrência | Repetir o ensaio com número de clientes e volume representativos. Separar leituras, gravações válidas e conflitos intencionais; verificar persistência e resposta do banco. |
| Windows | Iniciar, parar e reiniciar pelo PCM Server; conferir caminho da base e versão efetiva, acesso local/remoto autorizado, retomada após login e backup final. |
| Atualização/retorno | Usar pacote aprovado, conservar a cópia anterior, acompanhar versão ativa e resultado; ensaiar recuperação em cópia. A atualização não pode trocar silenciosamente a base por outra. |
| Restauração | Usar cópia independente, verificar geração e conteúdo, confirmar relatórios e apontamentos conhecidos. Registrar resultado funcional além da integridade estrutural. |

Os resultados e pendências desses ensaios devem acompanhar a decisão de homologação. Não há alteração automática de produção nesta entrega.
