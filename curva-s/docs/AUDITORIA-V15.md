# PCM-MAITY V15.0.0 — Reengenharia e Consolidação Corporativa

**Parecer técnico: candidata para ensaio em cópia isolada. A aprovação para produção está bloqueada.** A entrega inclui correções de consistência operacional, leitura da agenda, recuperação e interface. A auditoria integral de cada fluxo e a homologação industrial continuam abertas. A origem fornecida contém o sistema e dados de teste, sem o banco da oficina.

## Resultados, causas e prioridade

|Prioridade e área|Causa localizada na V14.3|Alteração e evidência|
|---|---|---|
|Alta · Curva S|O primeiro dia com dados assumia a própria data de corte quando as duas séries estavam vazias. O último ponto podia parecer aderente antes do início.|A matriz por grupo exige ao menos uma carga ou realização até o ponto. O teste com plano integralmente futuro exige seis pontos indisponíveis. Um dia com horas efetivamente registradas continua elegível.|
|Alta · relatório de Confiabilidade|Requisições simultâneas podiam pintar o painel na ordem de chegada e limpar o estado de carregamento da consulta atual.|Cada montagem acompanha a geração do pedido. Respostas e erros antigos são descartados antes da renderização. Teste de interação com duas respostas entregues fora de ordem.|
|Alta · recuperação|A conferência de valores pós-restauração deixava de fora centros de custo, seus serviços e retificações de posição.|Incluídas as três tabelas quando presentes. O teste altera a versão de um serviço mantendo a quantidade e confere a diferença no hash. A comparação complementa PRAGMA integrity_check e foreign_key_check.|
|Alta · efetivo real|Uma atividade encerrada podia aparecer normal no diagnóstico mesmo com intervalo individual aberto.|Diagnóstico crítico com identificador da etapa e matrícula. Teste de encerramento com sessão aberta. A correção do registro continua dependendo da conferência do histórico.|
|Média · desempenho do diagnóstico|Cada nova ocorrência percorria a lista inteira para suprimir duplicatas.|Chave composta pelos cinco campos da ocorrência. Mesma ordenação final. Benchmark de inconsistências e testes de diagnóstico no pacote.|
|Média · agenda relacional|A consulta convertia toda a tabela em lista de dicionários e depois copiava cada linha para a estrutura da agenda.|Conversão sob demanda ao percorrer o cursor. Mesmas consultas, ordenação e transação. Comparativo com 10 mil janelas abaixo.|
|Média · gestão por grupo|O saldo líquido podia exigir uma consulta aos cartões para ver entregas individuais pendentes.|A contagem aparece junto ao nome do grupo no gráfico. Exemplo interativo local em docs/v15/comparativo-grupos.html. O teste cobre saldo zero com duas entregas pendentes.|
|Média · exportação CSV|Campos textuais do ranking podiam ser interpretados como fórmulas na planilha.|Texto com prefixo sensível passa a receber apóstrofo. A exportação preserva tipos numéricos, vírgula decimal e escape de aspas e quebras de linha. Validar no Excel corporativo.|
|Manutenção · formulários|app.py concentrava validações de efetivo, pausa e impedimento. app.js também montava valores de data e hora do apontamento.|Extraídos execution_fields.py e static/execution-fields.js. Mantidos os nomes de entrada utilizados pelos chamadores, o formato dos dados e a compatibilidade de datas históricas sem hora.|
|Manutenção · CSS|Quatro seletores do ranking sobrescreviam propriedades declaradas no próprio componente.|Tokens e propriedades finais incorporados às declarações de origem. Não foram removidos scripts de recuperação, versões históricas de migração nem dependências de execução.|

## Medições locais

Em SQLite temporário e HTTP em loopback. Tempos em milissegundos. Agenda com 100 frotas, 1.000 etapas e 10.000 janelas. Para o diagnóstico foram usadas 1.500 etapas propositalmente inconsistentes, produzindo 3.000 ocorrências. Os exemplos são sintéticos.

|Métrica|V14.3|V15|
|---|---:|---:|
|Agenda, pico de bytes rastreados pelo tracemalloc|7.411.462|3.826.243|
|Leitura completa da agenda, mediana de 9 chamadas|25,36|25,54|
|Diagnóstico, mediana de 5 chamadas|95,68|2,90|
|Planejamento de 30 etapas, duas rodadas de 9 chamadas|12,17 / 11,99|12,06 / 12,88|
|Avanço físico por grupo, 9 chamadas por rodada|0,13 / 0,13|0,13 / 0,13|
|GET /, HTML inicial, mediana de 15|0,97 / 1,09|0,98 / 1,08|
|GET /api/state autenticado, mediana de 15|8,05 / 8,35|9,12 / 8,35|
|Lote de 4 leituras simultâneas de estado, mediana de 9 lotes|43,20 / 46,80|48,82 / 47,40|
|Construção e renderização de PDF semanal, mediana de 9|6,08|5,92|

O ganho reproduzido concentra-se na memória temporária da agenda e na deduplicação de diagnósticos. A primeira rodada HTTP favoreceu a V14.3. Os dados são insuficientes para afirmar maior capacidade de usuários ou equivalência de desempenho em produção. GET / mede transferência de HTML, sem renderização, execução de JavaScript ou carregamento do estado. RSS total, geração de PPTX no navegador, rede industrial e permanência contínua da TV seguem sem medição. Os programas de medição estão em docs/v15. Execute-os a partir da raiz com a raiz em PYTHONPATH.

## Regras e arquitetura

A baseline continua sendo a referência de datas e carga aprovada. A agenda relacional contém reservas mutáveis. Apontamentos, intervalos e movimentações documentam a execução. A leitura otimizada reconstrói a agenda a partir das mesmas linhas. O diagnóstico usa o estado já filtrado por permissões. Nenhuma dessas rotinas grava na baseline. A versão usa SQLite, esquema 16 e protocolo de atualização 1. Não houve migração. A versão comercial continua 0.7.0 conforme o manifesto original.

A lógica de transição específica de reformas, corretivas, preventivas e centros de custo continua distribuída. A exclusividade efetiva usa a lógica compartilhada de posse de executantes. O encerramento, a disponibilidade de box e a saída física exigem verificações distintas. Preservou-se o fluxo existente para evitar introduzir uma movimentação física por inferência. A equivalência completa entre todas as entradas do painel universal ainda requer ensaio integrado.

## Cobertura funcional e pendências

|Área|Evidência incluída ou alteração|Aceite pendente|
|---|---|---|
|Visão geral, Resumo e grupos|Apuração por frota, cobertura e desvios nos testes Node. Gráfico passa a exibir pendências individuais agregadas.|Confrontar grupos e escopo do gestor com o fechamento real.|
|Curva S, Gantt e plano aprovado|Regressões de corte, grupo, plano parcialmente coberto e linha do tempo.|Conferir datas, carga e denominadores de uma reforma com alteração de escopo em cada página.|
|Planejamento, cronograma e programação|Motor exercitado com 30 etapas. Contratos de arraste, confirmação e escala na suíte distribuída.|Executar arraste entre dias, ida e volta após cancelamento, folga individual, empréstimo e troca de turno no navegador.|
|Oficina, planta 3D e fila|Testes de reserva, permanência, encerramento e admissão no projeto.|Conferir entrada, impedimento parcial, retenção de box e saída explícita no posto da oficina.|
|Ações, frotas, passaporte e finalizadas|Histórico e consultas no código distribuído. Diagnóstico agora identifica a etapa afetada.|Percorrer a mesma manutenção por todos os acessos e confrontar histórico, responsáveis e avanço.|
|Recursos, gargalos e centros de custo|Validação de efetivo extraída e recuperação de serviços ampliada. Testes de disputa em SQLite.|Validar duplas fixas, capacidade compartilhada, movimentação entre equipes e horas realizadas em uma jornada real.|
|Confiabilidade|Concorrência de filtros corrigida. Suíte de cálculo existente contempla corte histórico. Exportação do ranking reforçada.|Conferir amostra de O.S., sobreposição de paradas, horas-calendário, cobertura por frota e Excel corporativo.|
|Custos, finanças e relatórios|Benchmark do PDF e testes Node de PowerPoint. Controles de acesso existentes preservados.|Reconciliar valor, filtros, rótulos e paginação de PDF/PPTX com dados autorizados.|
|Administração, histórico e Central do sistema|Diagnóstico de baixa integridade, histórico de pausas e conferência de backups.|Testar visibilidade por função, recuperação por operador e permissões após migração real.|
|Modo TV e celular|Contratos JS exercitados. A comparação visual de grupo reproduz os componentes de ambas as versões com dados simulados.|Ensaiar rotação/pausa, atualização passiva, todas as resoluções e consumo de memória durante um turno.|
|PCM Server, HTTP, HTTPS e IIS|HTTP local exercitado. Hashes legados dos executáveis conferidos.|Validar instalação, assinatura, serviço, reinício, certificado, DNS, firewall e rede móvel corporativa.|

## Atualização, recuperação e decisão de produção

1. Registrar o caminho e a identidade do banco ativo no PCM Server. Sincronizar apontamentos offline em cada dispositivo, registrar pendências e interromper novas gravações na janela autorizada.
2. Exportar um backup pela instalação atual e preservar o pacote V14.3, as configurações, a identidade do banco e o certificado. Na raiz do projeto, executar em cópia estável `python -c "import recovery_check; print(recovery_check.check(r'CAMINHO_DO_BACKUP'))"`. Conferir esquema, identidade, contagens e divergências.
3. Conferir o SHA-256 externo e o manifesto interno. Extrair o projeto em diretório separado. Para o ensaio, selecionar explicitamente uma cópia independente no PCM Server, em porta própria. Conferir a base, a frota e o período antes de permitir apontamentos.
4. Com dois perfis reais, executar programação, alteração de data, entrada física, início, troca de executante, avanço, autorização de paralelismo, impedimento, retomada, encerramento e saída. Repetir uma execução sem reserva. Conferir histórico, ausência de dupla ocupação e integridade da baseline antes/depois. Comparar relatório e telas na mesma data de corte.
5. Testar falha de rede durante edição, duplo envio e reconexão. Testar restauração após interrupção e reinicialização da VM. Manter o acesso corporativo protegido conforme o modo de hospedagem autorizado.
6. Em rollback de ensaio, parar a candidata, preservar sua base e os logs para conciliação, retornar ao diretório e banco V14.3 identificados no passo 1. Havendo gravações legítimas após a janela, reconciliá-las antes de restaurar a cópia anterior. Nunca apontar as duas versões para a mesma base ativa.
7. A aprovação depende de suíte integral com dependências, ensaio de rede e TV, conferência de indicadores, validação dos backups reais e aceite de PCM e TI. O ZIP é uma cópia de trabalho da candidata, sem assinatura de atualização. O empacotador oficial continua aplicando as verificações de release.

## Verificação independente da baseline

Em banco descartável foi aprovada uma reforma da frota C. Na mesma base, a frota A recebeu uma corretiva, iniciou, registrou 50%, saiu do box por falta de material, reprogramou o saldo e retomou com confirmação de entrada. O conteúdo da ordem mudou e o hash da tabela baseline continuou idêntico. Em seguida o ensaio de restauração conferiu 20 tabelas e registrou zero violações de chave estrangeira. Script e saída estão em docs/v15. Esta evidência abrange esse percurso e essa base.

## Como consultar as evidências

- **docs/v15/inventario.tsv** lista cada arquivo recebido com tamanho e SHA-256. **docs/v15/arquivos.tsv** compara a origem com a entrega e distingue inclusão, alteração e remoção.
- **docs/v15/comparativo-grupos.html** abre localmente após extrair o ZIP. O exemplo compara o HTML dos componentes original e atualizado e utiliza os estilos distribuídos na candidata. Trata-se de um exemplo simulado, sem captura de uma operação real.
- **docs/resultados/RESULTADOS_TESTES_V15.0.0.txt** registra o resultado por etapa da suíte e a impressão digital do código. **docs/v15/execucao.txt** relaciona os módulos efetivamente exercitados, as falhas e as verificações puladas. **docs/v15/testes-origem.txt** registra a execução anterior às alterações.
- O manifesto interno cobre todos os arquivos do ZIP, exceto o próprio manifesto. O hash externo cobre o ZIP inteiro. Os quatro executáveis coincidiram com os hashes internos fornecidos na origem. Essa conferência detecta divergência de bytes e não atesta autoria.

## Resultado da última rodada

150 de 201 verificações aprovadas, 51 com falha e três grupos pulados. As 58 verificações Node executadas passaram. O executor Python contabilizou 853 casos em 120 módulos, incluindo erros de importação e um caso pulado. Trinta módulos falharam por falta de freezegun, já observada na origem. A instalação das versões de desenvolvimento não estava disponível no ambiente. Vinte e uma verificações de navegador falharam antes de comprovar o comportamento visual. Os motivos incluem ausência do binário Chromium, pré-requisitos do servidor de teste e rede local. Outras 22 verificações de navegador em Node ficaram sem as dependências do npm. Ruff e compilador Go utilizável também ficaram indisponíveis.

O empacotador oficial recusou a promoção da release pela etapa Python reprovada. O ZIP entregue é um snapshot integral para análise e ensaio da candidata. A aprovação permanece bloqueada. Não houve teste com a base de produção, IIS, reinício do Windows, certificado empresarial, rede Android ou turno prolongado em TV. Os testes existentes de concorrência com 25 escritores e disputa de executante passaram. Esses resultados não medem a capacidade máxima de usuários em produção.

**Comparativo arquitetural.** app.py passou de 3.151 para 3.078 linhas e static/app.js de 9.843 para 9.826. As validações de efetivo, impedimento e pausa passaram para execution_fields.py. A composição do apontamento de data e hora passou para static/execution-fields.js. As exportações de programação e confiabilidade passaram a usar a mesma codificação de célula em static/csv.js. A carga de módulos, o servidor monolítico, as rotas e o esquema de dados continuam compatíveis com a origem. Nenhuma dependência de execução foi acrescentada ou retirada. A reorganização ampla dos dois módulos centrais, a revisão completa do painel universal e a homologação visual individual das telas permanecem pendentes.
