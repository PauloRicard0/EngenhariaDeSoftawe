# V7.18.1 — Impedimentos operacionais

Base: V7.18.0. Não há migração de banco ou alteração de baseline/motor.

- Planta 3D: indicador ! vermelho (parada total) ou âmbar (parcial), junto à placa da frota, com motivo no tooltip. Planta 2D: alerta por box.
- Painel de impedimentos ativos na Curva S e Oficina 3D, ordenado por duração útil conhecida, com edição quando autorizada. Filtro em Frotas.
- Permanência e detalhamento: sinalização da frota; permanência exibe motivo e duração. Fila: alerta associado à atividade de entrada, sem alterar critérios de admissão.
- Curva S: perdas totais registradas agrupadas por motivo e, em detalhes, grupo, equipe programada e box da atividade. Os agrupamentos usam a classificação atual da atividade, não a classificação histórica do evento.
- Modo TV: nova tela disponível em Layout e aparência > Telas da apresentação. Programações já personalizadas não são alteradas automaticamente; habilitar a tela se necessário.
- O alerta não é gerado por atraso ou predecessora não concluída. Registros legados sem início comprovado permanecem sem duração. Sem soma de horas simultâneas como se fossem tempo único de oficina.

## Validação nesta revisão
- Python: test_execution_log (5), test_plant_layout (22), test_operational_metrics (4), test_box_flow (15): 46 testes aprovados.
- JavaScript: check_impediments, check_operational_metrics, check_box_queue_logic: aprovados. Sintaxe dos módulos alterados conferida.
- Validação visual completa no navegador e regressão completa não executadas nesta revisão. Não há teste com banco operacional real.
