# PCM Maity 12.5.0 — Estabilidade operacional e TV unificada

**Pacote de pré-homologação, não certificado para produção.** Base: V12.4.2-Cronogramas, esquema SQLite 15, sem migração destrutiva. O ZIP não contém banco operacional nem chaves/certificados particulares. Os executáveis originais da V12.4.1 foram preservados; não foram recompilados nesta edição.

## Regras e interface

- A conclusão não equivale à saída física. O operador confirma saída/movimentação; em reforma, saída direta é rejeitada se houver atividade em execução não pausada no box. A rotina preserva a escolha de manter presença ou confirmar saída. Não apaga movimentos anteriores; registros antigos de saída automática continuam no histórico.
- Saldo revisado em horas produtivas é opcional (entre 1 minuto e 10.000 h); vazio usa duração original × saldo percentual. Valor revisado representa estimativa informada pelo responsável, não HH apontadas, e deve ser revisto nos próximos apontamentos. Conclusão libera mão de obra, não vaga física. Não altera baseline. Reservas futuras sem janela válida ficam sinalizadas conforme motor existente.
- Prioridade de reforma participa da alocação global de técnicos, mantendo exclusividade; fila de reforma aproveita ordem e autorização do servidor. Corretiva/preventiva continuam com admissão validada na agenda; ainda não existe uma fila única de admissão transacional para as três modalidades.
- Agenda mantém por dia, executante, quadro semanal, filtros e ocupação. Células livres preenchem contexto do técnico. Comandos da agenda usam diálogos próprios (não todo o restante do aplicativo). Formulário/drawer existente reutilizado; arraste utiliza o fluxo de validação já existente. Uma prévia de impacto universal e um único painel de edição para todas as páginas permanecem pendentes.
- A placa 3D mostra a modalidade logo abaixo da identificação, título inclui modalidade, cartões de permanência também a identificam.

## TV: fila e permanência numa tela

A seleção de Fila ou Permanência exibe o painel combinado. Quando ambas estão no roteiro, a entrada duplicada é omitida durante a execução. Os dois painéis usam os mesmos renderizadores e a mesma contagem de espera da tela normal. Todos os boxes da fila, inclusive vazios, e todos os registros de permanência permanecem acessíveis. Em desktop/TV, duas colunas; abaixo de 700 px, empilhamento vertical. Cada coluna tem rolagem própria e cabeçalho fixo. Ao avançar a TV, o roteiro percorre a parte ainda não exibida das colunas antes de mudar de tela. Não reduz a fonte indefinidamente nem cria páginas para cada grupo. A rolagem é necessária quando os cartões excedem a altura física da TV. A configuração de cartões histórica continua disponível em outras telas; limite de cartões por página não recorta essa tela combinada.

## Indicadores

A primeira promessa auditada continua imutável. A referência semanal é o início do primeiro turno útil do calendário, respeitando feriados; inclusões posteriores são extras (separadas do denominador). Aderência por atividade = compromissos devidos cumpridos no prazo / compromissos devidos. HH = horas produtivas dos slots originais multiplicadas pelos executantes únicos, ponderadas pelo escopo integral concluído no prazo. Desconhecido quando a cobertura não é completa. A soma por equipe usa a distribuição da tripulação registrada, e uma atividade pode pertencer a mais de uma equipe. Não se trata de horas apontadas nem percentual parcial físico. Filtros e detalhamento por grupo/setor/equipe permanecem disponíveis. A normalização de todos os indicadores de produtividade ainda exige auditoria específica com banco real.

## Arquitetura e segurança

`maintenance_balance.py` centraliza validação e cálculo do saldo. `operational_state.py` isola cache de projeção somente de leitura; invalida por identidade, revisão, baseline, minuto e versões/eventos de gravação. Validação e gravações não usam resultado de cache. `maintenance-dialog.js` reúne diálogos operacionais. Handler de rotina separado de despacho HTTP, mantendo rotas existentes. Não houve reescrita dos monólitos ou divisão completa de todos os endpoints. Versões e cronograma aprovado exigem administrador; histórico de versões não é enviado a outros perfis e alocações nominais são reduzidas para perfis não planejadores. Planejadores autorizados ainda recebem referência detalhada para funções de planejamento; indicadores autorizados continuam recebendo dados agregáveis da baseline. Não é isolamento integral de toda a baseline. Revisar permissões com contas reais antes de produção.

## Homologação

1. Solicitar backup consistente à TI. Não copiar somente arquivo SQLite ativo; usar mecanismo de backup do projeto.
2. Extrair ZIP em pasta nova. Validar SHA-256. Usar inicializador de homologação em Windows autorizado, conforme LEIA-ME-HOMOLOGACAO.txt; banco de teste separado.
3. Conferir identidade, quantidade de atividades, baseline (dados antes/depois), cadastros e histórico. Verificar que não há alteração na referência aprovada ao agendar, suspender, estimar saldo e retomar.
4. Concluir uma etapa no box; conferir que vaga permanece ocupada até saída. Testar bloqueio, retirada e retomada nas três modalidades. Validar concorrência de dois operadores tentando mesmo recurso, prioridade e dependências.
5. Comparar grade e ocupação nas três visões; testar horário livre, formulário e conflito por técnico/box. Conferir aderência por grupo/setor, extras após turno útil, cancelamentos, falta de histórico e HH.
6. TV: comparar fila e permanência com site normal, inclusive boxes vazios; testar rolagem, troca de tela, atualização, temas e resolução real da TV. Verificar placa 3D.
7. Testar perfis administrador, planejador, gestor, encarregado e TV, inclusive APIs diretas. Conferir dados operacionais autorizados e baseline restrita.
8. Validar HTTPS/UAC, IIS, ACL, firewall e DNS com TI; testar reinicialização, recuperação do backup, acessos de computadores e celulares e comportamento do servidor em carga.
9. Instalar dependências de desenvolvimento (`python -m pip install -r requirements-dev.txt`, `npm install`, Playwright/Chromium compatível), executar `python tests/run_all.py --browser` e inspecionar relatório. Não autorizar produção enquanto falhas não forem resolvidas.

**Limites do ambiente:** Linux/Chromium, sem Windows/IIS ou banco da empresa. Testes de componentes do navegador executados com HTML real dos renderizadores; testes completos dependentes do servidor HTTP bloqueados pelo ambiente. Alguns módulos não executaram por ausência de freezegun/ruff/puppeteer-core. Testes de escrita concorrente, backup e restauração são de banco sintético; não equivalem a validação da migração de dados reais ou colisão de duas requisições HTTP de produção. Consulte relatório e logs anexos. A política antiga de saída automática foi alterada de propósito; os testes de fluxo foram ajustados à nova regra, mantendo testes de dependência e presença explícita.
