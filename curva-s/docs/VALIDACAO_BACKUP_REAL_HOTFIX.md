# Validação com backup operacional — V12.5.1 + hotfix

## Escopo
Backup SQLite fornecido pelo usuário, esquema 14, testado em cópias temporárias independentes. O original foi aberto em leitura e seu SHA-256 foi conferido antes/depois. O banco NÃO acompanha este pacote. Nenhum dado pessoal, credencial ou chave privada foi exportado.

## Banco e migração
- SQLite integrity_check: ok; foreign_key_check: 0 antes/depois da migração.
- Migração 14 → 15: aprovada, ~0,011 s neste ambiente.
- 2.321 atividades ativas, 235 frotas cadastradas, 15 boxes, 241 estruturas de manutenção, 2 baselines, 2 publicações, 29 registros de execução (5 em andamento, 20 encerradas, 4 não iniciadas), 29 registros de localização, 20 correções, 6 usuários, 8.128 eventos de auditoria antes da migração.
- Comparação por digest das linhas completas de baseline, activity, actual, location, location_correction, maintenance_structure, users e planning_publication: idênticas após migração e após restauração no cenário testado.
- Concorrência: 20 transações de incremento da revisão, quatro workers, delta final 20. Não equivale a homologar todos os conflitos de agendamento simultâneo.
- Backup, restauração e reabertura da cópia: aprovados; integridade ok.
- Chamadas diretas de API.read_state (sem HTTP): administrador ~0,226 s / 5.233.392 bytes JSON; gestor ~0,212 s / 5.134.238 bytes JSON; ambas retornaram 2.321 linhas da baseline. Necessário reduzir carga e concluir isolamento dos dados.

## Agenda com dados reais
A agenda independente estava desativada e não existiam reservas operacionais persistidas nem ordens de rotina. Cenário reproduzido na cópia com relógio de 28/11/2026 10:42 (America/Sao_Paulo), ativação explícita. A baseline em vigor contém 2.321 etapas, de 18/01/2027 a 19/05/2027.

Antes do hotfix: 5 frotas em execução, 0 projeções, 5 bloqueios conservadores e 5 avisos de incompatibilidade de especialidade com box auxiliar. A causa foi a comparação literal do tipo de box `Eletrica` com setor `Elétrica`, afetando 183 etapas do plano vigente. Dois candidatos de antecipação também falharam por essa incompatibilidade; um terceiro foi salvo com 3 etapas.

Depois do hotfix: 5/5 frotas em andamento com projeções válidas, zero avisos e zero conflitos sinalizados nesse cenário, zero bloqueios indeterminados. Projeção ~0,716 s. O primeiro candidato não iniciado testado foi antecipado para 02/12/2026 07:30, com 9 etapas até 08/12/2026 09:30. Prévia ~0,791 s; gravação aprovada; 1 reserva persistida e 9 compromissos identificados; baseline idêntica e SQLite integrity_check ok.

## Alteração
`routine_maintenance.py`: comparar especialidade de box por chave normalizada (acentos, caixa e aliases existentes), sem modificar nomes armazenados. Aplicada à seleção de executantes e à validação de todos os dias da reserva. Não flexibiliza incompatibilidade de especialidade real, classe, capacidade, escala ou conflitos.

Testes: 74 testes unittest (test_routine_maintenance, test_routine_lifecycle, test_v1251_admission, test_v125_stability) aprovados com o módulo corrigido; 4 casos adicionais de comparação aprovados. O teste de migração, a concorrência e a restauração acima foram feitos no código-base V12.5.1; a repetição da ativação e antecipação foi feita com o hotfix. Não foi executada a suíte integral nesta rodada.

## Instalação
Pacote completo da V12.5.1 com hotfix pontual; os números internos de versão e executáveis permanecem os da V12.5.1. Extraia em pasta separada, restaure uma cópia do backup e execute a homologação. Alternativamente, com o servidor parado, faça backup do arquivo `routine_maintenance.py` da V12.5.1 e substitua apenas por aquele deste ZIP. Não substitua o banco de produção pelo banco de testes. Não há migração nova além da existente 14→15.

## Pendências
O hotfix não conclui a V13 nem o escopo integral de refatoração, painel universal, prévias de arraste, isolamento da baseline e produtividade. Windows, IIS, HTTPS, suíte integral, navegação HTTP, celulares e cenários de corretiva/preventiva com dados reais ainda não homologados. Não existe histórico de ordens de rotina neste backup; esses fluxos precisam ser criados e testados numa cópia. As projeções são estimativas e não confirmam presença física.
