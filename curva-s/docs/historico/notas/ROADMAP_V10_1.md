# Roadmap aprovado — consolidação e evolução do PCM

## Entrega RC1
Navegação, atalhos por perfil, busca autorizada, editor de apresentação de blocos (título simples, largura na grade, ordem no contêiner), ocupação observada, dicionário inicial e bloqueio de falhas no workflow. Testes selecionados, não homologação integral. Sem migração SQLite.

## Pendências por fase
| Fase | Escopo | Critério de aceite |
|---|---|---|
| Estabilidade | Modularizar app.js e CSS progressivamente; executar suíte integral e corrigir regressões | Windows, navegador, TV e Android aprovados; comparação de indicadores e base HF04 |
| Experiência | Evoluir atalhos em filas de trabalho por perfil, editor visual mais amplo, PCM Mobile e QR físico | Permissões aplicadas na API, acessibilidade, testes de sincronização e conflitos |
| Oficina | Prontidão, materiais/ERP, limites WIP, histórico de estados e tempo improdutivo, inspeção e liberação técnica | Dados explícitos, estados auditáveis, sem transformar estimativas em horas medidas |
| Planejamento | Baseline original x vigente x compromisso x projeção, horizonte congelado, cenários com objetivos, caminho crítico com restrições | Comparação com HF04; capacidade, precedência, dupla fixa e calendário preservados |
| Arquitetura | Cache por domínio e revisão, atualização seletiva do DOM, ambiente produção/homologação/teste/recuperação, backup independente | Sem vazamento de escopo, sem dados obsoletos, teste de carga e restauração |
| Ciclo de vida | Múltiplas safras, manutenção na safra e ERP | Migração reversível ensaiada em cópia; ativo permanente e intervenções por ciclo |

Não executar mudanças estruturais sobre a base operacional sem cópia de homologação, plano de reversão e aceite. A Curva S oficial não foi substituída pela estimativa linear. Nenhum registro de material, qualidade ou tempo improdutivo foi inventado. A entrega não contém base de produção.
