# PCM Maity — evolução aprovada

## V11.5.0 — primeira entrega, pré-homologação

A baseline é a referência histórica; a agenda operacional é a referência de reservas e admissões; o realizado é a evidência de execução. A agenda independente permanece opt-in. Não ativar em produção antes de revisar a transição e cadastrar as reservas necessárias. A atualização preserva o esquema 14 e não inclui dados produtivos. Fazer backup e testar restauração antes de atualizar.

### Aceite específico

- Com a agenda independente desativada, preservar o comportamento legado.
- Com agenda ativada, frota sem reserva não deve ser automaticamente liberada por datas da baseline. Reserva futura não libera entrada antecipada. Exceção autorizada continua possível.
- Confirmar posição inferida não cria automaticamente uma nova reserva. Confirmar entrada e apontamentos com a equipe operacional; técnico indisponível exige revisão, não substituição silenciosa.
- Testar agenda por equipe, clique em célula vazia, filtros, arraste e oficina. Células vazias são convites para consultar, não prova de disponibilidade.
- Conferir filas e seus motivos. Tempo mostrado é corrido desde a reserva/liberação registrada, não HH nem tempo útil.

## Roadmap ainda não implementado

| Fase | Escopo | Aceite |
|---|---|---|
| Fundação complementar | Normalização relacional da agenda com migração e rollback, revisão de concorrência, proteção de reservas em todos os caminhos de apontamento, versão de recursos estáticos, testes de restauração | Baseline idêntica antes/depois; transações atômicas e concorrência comprovada; importação de backups legados |
| V12.0 | Central operacional, redesenho completo da agenda, multisseleção, preview de conflitos, desfazer/refazer, múltiplas alternativas de alocação, horizonte ajustável, saldo de reforma em andamento, reserva para corretivas, caminho crítico, folgas, nivelamento, horizonte congelado, equipes principais e empréstimos, pesos de otimização | Alternativas calculadas com restrições verificáveis; nenhuma alteração sem confirmação; sem perda de regras existentes |
| V12.1 | Previsão de saída e efeito cascata, reprogramação localizada, tratamento de materiais/impedimentos, Curva S com baseline/realizado/programação/tendência, alertas acionáveis | Projeções identificadas como estimativas, premissas visíveis, nenhuma alteração da baseline ou do realizado; testes de cenários com atrasos e paralelismo |
| V12.2 | Gêmeo digital com camadas, passaporte da frota, fila inteligente completa, experiência mobile específica, design system, menus e painéis contextuais, eficiência HH e demais indicadores, perfis do modo TV | Estados semânticos e acessíveis, desempenho em dispositivos reais, indicadores com definições e fontes consistentes |
| V13.0 | Monólito modular, API convencional, atualização segmentada/SSE, segurança, hospedagem supervisionada, HTTPS/IIS, logs e recuperação, teste de carga e permissões | Homologação em Windows e ambiente produtivo representativo; migrações reversíveis; restauração comprovada e suíte integral aprovada |

## Limitações desta entrega

Não houve teste em ambiente Windows/IIS, navegador real ou base operacional da empresa nesta rodada. Os executáveis do pacote original foram mantidos, não recompilados. Os módulos `test_box_pressure` e `test_box_exit` não puderam ser carregados por ausência de freezegun. Testes direcionados disponíveis constam de docs/resultados/RESULTADOS_TESTES_V11.5.0.txt. Não é release de produção homologada.
