# PCM — Cronogramas e programação operacional

## Regras
- A agenda possui as visões por dia, por executante e quadro de quatro semanas. Todos os modos usam reservas operacionais, não alteram a baseline. O quadro mostra manutenções com ocupação na semana (inclusive continuidades), e não somente inícios. Sua carga global por setor não é filtrada.
- O cronograma aprovado fica disponível na área de programação apenas para administradores, com endpoint próprio e proteção no servidor. A baseline ainda pode ser consultada por funcionalidades autorizadas, como indicadores e planejamento; isso não é uma política de confidencialidade integral dos dados originais.
- Aderência: compromisso original auditado, vencimento na semana selecionada, agrupamento por grupo e setor. Os filtros de frota, modalidade, grupo, classe, setor, equipe, box e executante são aplicados à referência original (classificação da frota pelo cadastro atual).
- Para nova corretiva ou preventiva: escolher frota, modalidade, OS, descrição, prioridade, etapas, especialidade, box, horários e equipe. O filtro de elegibilidade não garante disponibilidade; a gravação revalida as restrições e não grava ordens inválidas. Histórico executado continua protegido.
- Placas 3D identificam Reforma, Corretiva ou Preventiva. Não houve mudança de esquema SQLite nem recompilação do inicializador HTTPS.

## Homologação manual
1. Com administrador, conferir as duas telas; entrar como encarregado e confirmar que o cronograma aprovado não aparece. Tentar o endereço #cronograma-reforma.
2. Alternar as três visões da agenda; conferir a mesma reserva, horários, filtros e ocupação semanal. Conferir continuidade de uma frota de uma semana para outra.
3. Criar corretiva ou preventiva de duas etapas; mudar especialidade e box, verificar lista de executantes e seleção. Tentar reservar técnico ocupado e verificar o motivo e a ausência de gravação parcial. Corrigir e salvar.
4. Confirmar entrada física das três modalidades e verificar as placas na oficina 3D.
5. Reprogramar atividade atrasada e verificar que os indicadores usam prazo original, não a data deslocada. Conferir grupo, setor e filtros.
6. Conferir baseline original, fila por box, Modo TV e os procedimentos de HTTPS da 12.4.1 usando cópia do banco real.

## Validação
106 testes Python direcionados aprovados (36 rotina, 39 agenda, 23 agenda viva, 5 agenda operacional, 3 versão), incluindo testes HTTP de permissões e elegibilidade. Duas verificações Node direcionadas aprovadas, incluindo as três visões e aderência. Sintaxe dos módulos JS e Python alterados verificada. A suíte integral, o navegador real, a execução Windows e a base real não foram homologados nesta atualização.
