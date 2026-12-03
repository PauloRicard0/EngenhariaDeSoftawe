# Matriz de aceite operacional — V16.3.4

Data da revisão: **2 de dezembro de 2026**. Candidata de homologação, esquema SQLite 20.

Esta matriz separa a evidência automatizada dos ensaios que precisam da oficina e dos dispositivos reais. **Um roteiro disponível não significa um ensaio executado.** Os resultados canônicos de Python/Node/análise estática estão em `resultados/RESULTADOS_TESTES_V16.3.4.txt`. A base corporativa não foi disponibilizada nesta revisão.

## 1. Preparar uma cópia representativa

Extraia o pacote completo em uma pasta nova. Use `INICIAR_PCM_LOCAL.cmd` e indique um backup para criar a cópia de homologação. Preserve a pasta e o banco anteriores. Confira a versão exibida, o caminho da base da cópia, o horário local e a conta ativa no terminal. O iniciador desabilita envio de e-mails e sincronização automática durante o ensaio.

Prepare os seguintes usuários na cópia: Administrador; Planejador; Encarregado com acesso somente a Frotas/Ações e à frota de teste; Gestor com apontamento e o mesmo escopo; Gestor de consulta; TV somente leitura. Conceda cada nova autorização específica somente ao usuário destinado a testar aquela operação. Atribuir perfil Gestor não deve conceder nenhuma delas automaticamente.

Escolha frotas com: preparação sem box; reforma nunca iniciada; reserva futura e fixada; reserva vencida; reforma sem reserva; etapas paralelas; pausa com permanência; pausa fora do box; corretiva; preventiva; equipe em folga; dependência obrigatória; custo importado e manual da mesma O.S.; O.S. de confiabilidade aberta no corte.

## 2. Regras esperadas da operação

| Situação | Resultado esperado | Evidência automatizada / roteiro |
|---|---|---|
| Reforma cadastrada sem baseline e sem reserva | Pode confirmar entrada e iniciar se os recursos reais estiverem válidos; nenhum plano é criado automaticamente. | `test_operational_journeys_http.py` |
| Reserva futura, vencida ou fixada | Não impede a execução real; referência e reserva permanecem iguais. O desvio fica visível. | `test_operational_journeys_http.py`, `test_entry_context.py` e testes de autonomia da reforma |
| Preferência de sugestões de primeira entrada desativada | Uma entrada explicitamente selecionada continua possível; a opção controla sugestões. | `test_operational_journeys_http.py` |
| Outro serviço apenas programado no box/com a pessoa | Não ocupa fisicamente a vaga nem toma a equipe para uma reforma. | `test_operational_journeys_http.py` |
| Outra frota fisicamente presente além da capacidade | Entrada/início recusados sem gravação parcial. | Testes de entrada, capacidade e jornada HTTP |
| Executante efetivamente trabalhando, retido por chegada confirmada, ausente ou não habilitado | Recusa com causa; seleção de outra equipe válida pode ser revisada. | Testes de admissão, recursos, jornadas e exclusividade |
| Box previsto diferente da presença compatível | A posição confirmada atende à execução; o box técnico obrigatório continua obrigatório. | `test_operational_journeys_http.py` |
| Entrada antes do início | Ocupa a vaga; não gera avanço, início real ou horas produtivas. | Testes HTTP de entrada e presença de rotina |
| Pausa com permanência | Pausa registrada com motivo; vaga continua ocupada. | Jornada HTTP e testes de pausa |
| Retirada depois da pausa | Libera a posição; mantém início, percentual, equipe registrada e pausa original. | Jornada HTTP e testes de movimentação |
| Outra etapa física da frota continua ativa | Retirada recusada; nenhuma etapa ou posição fica parcialmente gravada. | Jornada HTTP e testes de paralelismo |
| Retorno e retomada fora da reserva | Exige presença/equipe/versões válidas; não chama o otimizador nem muda a reserva. | Jornada HTTP com recálculo explicitamente proibido no teste |
| Retirar reserva durante execução | Retira o compromisso futuro; não pausa, não suspende atendimento e não simula saída. | Jornada HTTP |
| Suspender atendimento antes de iniciar | Sai da demanda ativa; volta por reativação explícita com apontamento, sem exigir programação. | Jornada HTTP |
| Reabrir etapa de rotina na tela Frotas | Ação aparece se já autorizada; mantém justificativa, histórico e bloqueio por sucessora iniciada. | Testes Node e de rotina |
| Versão da posição/apontamento mudou durante confirmação | Recusa por conflito; reabrir e conferir. | Testes HTTP de versões, movimentos e retomada |
| TV, consulta ou frota fora do escopo tenta operar | Recusa no servidor; dados de outras frotas permanecem protegidos. | Testes de escopo, conta e TV |

### Jornada de aceite da oficina

1. Abra a frota no perfil operacional de escopo restrito. Confira a tarefa, a O.S., as dependências e a equipe.
2. Faça entrada separada e confira a presença sem início produtivo. Em outra tarefa, teste a opção conjunta de entrada e início.
3. Registre avanço, pause com motivo e permaneça no box. Confira que a vaga ainda está ocupada.
4. Confirme a retirada física. Confira que o percentual e a primeira pausa não mudaram.
5. Confirme retorno fora da data reservada e retome. Confira visita, equipe e encerramento da pausa. Nenhuma nova reserva deve surgir.
6. Conclua o trabalho. Confira histórico de execução, visitas e os efeitos de permanência/saída apresentados.
7. Compare a baseline e a reserva antes/depois. A execução deve produzir desvio, não reescrever o compromisso aprovado.
8. Repita com uma segunda etapa paralela ativa para conferir a recusa de retirada e a exclusividade dos executantes.

Registre quantas mudanças de tela foram necessárias, qualquer mensagem sem ação clara e eventual dependência indevida do Administrador. Este registro só pode ser preenchido após o uso real; não foi substituído por estimativas.

## 3. Permissões e separação de responsabilidades

| Operação | Permissão mínima no fluxo normal | Verificação adicional |
|---|---|---|
| Entrar, iniciar, avançar, pausar, retirar e retomar | Apontamento (`edit`) | Tela operacional, frota permitida, contexto/versões e regras reais |
| Reativar atendimento suspenso | Apontamento (`edit`) | Confirmação explícita e escopo; não inicia serviço |
| Suspender atendimento | Apontamento e gestão de atendimento (`attendance_manage`) ou programação legada | Motivo; decisão física explícita; pausas e histórico |
| Retirar reserva | Programação ou gestão de atendimento específica | Motivo, revisão e confirmação de fixação; não muda presença |
| Reprogramar datas/equipe/reserva | Programação (`plan`) | Prévia de impacto, token vigente, calendário e conflitos |
| Entrada excepcional | Apontamento e autorização de entrada (`entry_approve`) ou aprovação legada | Justificativa; capacidade e compatibilidade permanecem |
| Exceções técnicas | Apontamento e `technical_approve` ou aprovação legada | Vínculos selecionados, proteção, justificativa e escopo |
| Corrigir O.S. válida executada | Apontamento e `order_correct` ou aprovação legada | O.S. anterior, prévia, motivo e conciliação |
| Confirmar sobreposição histórica | Apontamento e `history_review` ou aprovação legada | Prévia atualizada, intervalos, motivo e escopo |

As autorizações dedicadas estão disponíveis a Administrador/Gestor e exigem apontamento. Não substituem a configuração de telas nem o escopo. TV pareada permanece somente leitura, inclusive quando a conta pessoal ganha outras permissões.

## 4. Programação, responsividade e componentes

**Pendente de navegador real:** conferir Chrome/Edge desktop, celular por toque e TV na resolução usada na oficina. As verificações Node executam regras e formulários com DOM simulado; não comprovam a aparência renderizada ou a precisão do arraste no dispositivo.

Confira plano/reserva/real no detalhe, dias e serviços no quadro, continuidade entre dias, saldo, retorno, filtros por grupo/modalidade e exportações. Ao arrastar, a data destino deve ser a escolhida, a prévia deve mostrar recursos e efeito nas sucessoras, e uma mudança concorrente deve exigir nova conferência. Cancelar não deve gravar.

Nos temas claro/escuro e nas densidades existentes, verifique: texto sem corte; contraste dos estados; foco por teclado; campos e botões com nome acessível; rótulos longos; foco/restauração de diálogo; loading/erro/disabled; toque de pelo menos 44 px; rolagem contida das grades; ausência de sobreposição da barra de ações. Use também o catálogo de componentes incluído na pasta `static`.

Na TV e na Oficina 3D, mantenha a aplicação aberta por um ciclo representativo da rotina, alternando os painéis realmente utilizados. Confira atualização de dados, paginação, consumo de memória e legibilidade à distância. Não há ensaio prolongado real de TV/3D realizado neste ambiente.

## 5. Custos e confiabilidade

**Automatizado:** regras financeiras, conciliação, indicadores, recorte e fontes são verificadas por amostras sintéticas nos testes entregues. **Pendente:** conciliar uma amostra conhecida da empresa com quem responde pelo indicador.

Para custos, selecione uma frota/O.S. com valor manual já presente no importado. Confira que o consolidado não duplica, que o corte da Curva S é o mesmo para planejado/real, que lançamentos sem data ficam sinalizados, e que a soma do detalhamento reconcilia o número exibido. Alterar o corte deve mudar o período de apuração, não a baseline aprovada. Compare com avanço físico para interpretar eventual subexecução financeira.

Para confiabilidade, confira população, cobertura declarada, grupos, categorias de falha e período. Use O.S. fechada, aberta no corte, sobreposição e frota sem cobertura. A disponibilidade usa união dos intervalos de indisponibilidade; MTBF/MTTR seguem as regras documentadas do módulo, com base de calendário de 24 horas. Um resultado de 100% não pode ser inventado por ausência de cobertura. Abra os registros que sustentam o grupo e compare página, exportação e TV com o mesmo recorte.

## 6. PCM Server, atualização e recuperação

**Pendente de Windows real:** iniciar, parar e reiniciar o PCM Server; confirmar versão, instalação, base ativa, endereço/porta/modo e estado observado. Os executáveis enviados são os originais do projeto, preservados byte a byte, sem recompilação nesta revisão.

Confira o backup da base correta, o resultado local/remoto e a data efetiva. “Há arquivo de backup” não equivale a “restauração testada”. Execute um ensaio de recuperação em cópia; confira tabelas, históricos e versão do esquema. Teste uma atualização assinada pelo processo oficial, a recuperação de interrupção e o rollback em cópias compatíveis. O pacote de homologação não substitui o pacote assinado do atualizador de produção.

## 7. Medição reproduzível

```bash
python tools/medir_operacao.py --frotas 48 --etapas 6 --clientes 4 --pedidos 12 --saida medicao.json
```

O comando cria e descarta sua própria base, sobe um servidor apenas em loopback, autentica clientes independentes, mede leitura e leitura com gravações e verifica versões confirmadas e baseline. Não recebe caminho de banco corporativo. `--projeto` seleciona outra cópia do **código** para comparar o mesmo cenário. O relatório informa contagens, p50/p95, tamanhos recebidos/descompactados, cache e limites da amostra.

Uma amostra de 4 clientes simultâneos não define a capacidade total da instalação. Repita com volume, hardware e rede representativos antes de fixar metas de produção. As métricas locais do navegador complementam o ensaio HTTP com carregamento, renderização e atualização; nenhum teste de terminal substitui esse ensaio visual.

## 8. Registro do aceite real

| Item | Resultado a preencher na oficina | Responsável / data / evidência |
|---|---|---|
| Jornada da reforma e paralelismo | Não executado neste ambiente | |
| Perfis/escopo na cópia corporativa | Não executado neste ambiente | |
| Arraste semanal e exportações no navegador | Não executado neste ambiente | |
| Temas, densidades, mobile e teclado | Não executado neste ambiente | |
| TV/3D em uso prolongado | Não executado neste ambiente | |
| Amostra corporativa de custos/confiabilidade | Não executado neste ambiente | |
| Windows, backup, recuperação e atualização | Não executado neste ambiente | |

O relatório automatizado e esta matriz devem acompanhar a candidata. Não marcar linhas pendentes como aprovadas com base apenas no ZIP ter sido gerado.
