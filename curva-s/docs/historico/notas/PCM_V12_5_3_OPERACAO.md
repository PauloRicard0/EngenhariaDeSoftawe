# V12.5.3 — Agenda em Operação e conclusão da reforma

- Menu Operação passa a conter Agenda operacional (`#week`), sem mudar permissões, preferências ou esquema 15. A consulta do cronograma aprovado mantém a aba exclusiva de administrador.
- Manutenções finalizadas considera exclusivamente etapas de reforma; rotinas corretivas/preventivas não completam nem impedem o encerramento de uma reforma. Catálogo legado sem modalidade é tratado como reforma.
- Fila e permanência continuam separadas na TV. A lógica da fila e da Curva S não foi alterada nesta atualização.

## Diagnóstico na cópia do backup de 27/11/2026
Corte simulado: 28/11/2026 11:10, UTC-03. Baseline vigente: 18/01/2027 a 19/05/2027, 9.134 h de peso físico; 112 h realizadas equivalentes (1,2262%), planejado 0%. 20 etapas encerradas, 5 em andamento (todas 0%), 4 apontamentos não iniciados; nenhuma frota integralmente encerrada. Nenhuma etapa externa ao plano computada neste cenário.

Realizado diário: 21/11 36 h; 23/11 24 h; 24/11 4 h; 25/11 40 h; 26/11 8 h. A implementação `motor.physical` e `progress.progress_points` apropria deltas de avanço nas datas dos registros auditados, inclusive fim de semana (36 h em 21/11), e não linearmente em dias úteis. Isso não representa HH efetivamente trabalhadas. Reprogramações operacionais não alteram o peso físico aprovado. O cálculo permanece como estava, para avaliação antes de mudança metodológica.

Agenda independente desativada no backup; zero reservas gravadas e zero ordens de rotina. Modo legado: sete demandas de admissão (seis em Reboques e uma em Transbordos) antecipadas em relação ao plano. Simulação da agenda independente: sete demandas vencidas recuperadas para exibição, nenhuma imediatamente autorizada pela admissão nesse cenário. Futuras entradas são separadas da fila real; fluxo legado permite antecipação após liberação de predecessora quando a frota já iniciou.

## Testes e limites
53 testes unittest direcionados aprovados (live_agenda, v1251_admission, physical_weight, legacy_box_specialty); dois scripts Node de conclusão e menu aprovados; sintaxe de app.js e completed.js aprovada. O módulo test_box_pressure não pôde ser importado por falta de freezegun. Sem nova homologação HTTP, Windows, IIS ou suíte integral. Banco real não incluído no pacote. O diagnóstico usou cópia temporária; original não modificado.
