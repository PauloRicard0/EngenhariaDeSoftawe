# V7.19.2 — Confirmação de executantes ao iniciar

- O botão Iniciar abre uma confirmação com a equipe programada e, quando houver, a reserva de entrada. A lista é editável antes do envio.
- O editor de apontamento exige confirmação explícita quando a atividade recebe seu primeiro início real (inclusive lançamento direto de atividade concluída).
- O servidor exige lista explícita, quantidade mínima cadastrada e habilitação por setor/grupo/classe; as validações anteriores de reservas e exclusividade continuam valendo. Trocas não alteram o planejamento aprovado. O expediente continua sujeito às regras/avisos já existentes.
- A primeira confirmação fica gravada junto ao apontamento: usuário, horário, início real, equipe programada, reserva e equipe confirmada. Edições posteriores preservam esse registro; as sessões individuais continuam registrando trocas subsequentes.
- O esquema SQLite não mudou. Registros já iniciados não exigem confirmação retroativa; integrações/filas offline antigas que tentarem registrar um início sem o novo campo serão recusadas, devendo ser revisadas e reenviadas pela interface atualizada. A confirmação offline é validada quando recebida pelo servidor.

## Verificação
26 testes direcionados aprovados (7 de confirmação, 9 de admissão, 5 de exclusividade e 5 de histórico de execução). Incluem chamadas HTTP locais e verificação de baseline intacta. Sintaxe Python e JavaScript validada. A tentativa adicional de teste de início excepcional falhou na entrada física, antes da nova regra; a mesma falha foi reproduzida na V7.19.1 no mesmo ambiente. A regressão completa e a homologação visual no navegador não foram realizadas. Fixtures antigas que postam inícios sem confirmação necessitam atualização para o novo contrato.
