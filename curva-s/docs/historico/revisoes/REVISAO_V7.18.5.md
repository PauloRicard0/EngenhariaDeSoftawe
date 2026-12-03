# V7.18.5 — Auditoria de movimentações físicas

Base: V7.18.4. Antes de instalar, desligue o servidor e faça backup do SQLite e dos arquivos de aplicação. Migração 10 → 11 acrescenta `location_correction` e a visão `location_effective`; não apaga nem altera as linhas originais de `location`. Use a nova aplicação com o banco migrado; para voltar à versão anterior, restaure também o backup do banco.

## Operação
- Administrador com permissão Cadastros: Oficina > Fluxo por box > Auditoria de movimentações, ou Frotas > detalhe da frota > Histórico de movimentações.
- Consulta geral sinaliza entradas automáticas antigas, visitas inferiores a 5 minutos, posição sugerida sem confirmação, box incompatível e box sem atividades planejadas pendentes. Sinalizações são indícios, não prova de erro.
- Consulte uma frota; confirme uma visita válida, ajuste entrada/saída, ou invalide uma visita incorreta. A confirmação em lote está limitada às visitas suspeitas da frota selecionada (até 200).
- Cada alteração exige justificativa, registra usuário/data e possui proteção contra edição concorrente. Invalidação também desconsidera a saída exclusiva seguinte; em transferência direta, a entrada seguinte é mantida. A visita anterior pode voltar a valer; confira a posição física após salvar. Alterar a entrada seguinte altera a saída da visita precedente se houver transferência direta. Vínculos de substituição impedem invalidação automática. Saída de visita aberta deve ser registrada no fluxo normal.
- Horários futuros e inversões cronológicas são recusados. Nova posição registrada, quando restaurada pela correção, passa pela validação de compatibilidade e capacidade.
- As consultas de posições, permanência, histórico de tempo nos boxes e conclusão de atividades usam a visão efetiva. Nenhum apontamento físico, hora trabalhada, cadastro ou baseline é regravado. Uma atividade em andamento sem entrada pode continuar produzindo posição *sugerida* (não é entrada confirmada; não soma permanência); a política antiga de reserva de vaga para posição inferida foi mantida por compatibilidade.
- Não há comando de reversão de uma invalidação nesta versão: confira antes de salvar. Os originais permanecem para auditoria; novas entradas válidas podem ser registradas normalmente.

## Testes
10 testes da auditoria, incluindo API HTTP real e autorização; 76 testes de boxes; 4 testes da refatoração (90 testes no total). Sintaxe Python/JS verificada. Teste de migração em SQLite temporário. Não houve homologação visual em navegador, regressão integral ou análise do banco de produção.
