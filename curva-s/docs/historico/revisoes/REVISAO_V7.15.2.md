# PCM Maity — V7.15.2

Base: V7.15.1. Sem alteração de motor, baseline, esquema SQLite ou regras de movimentação.

- Permanência agrupada por box, mantendo horas úteis, identificação e técnicos em execução; resumo inclui quantidade sem comparação.
- Sem comparação: a visita atual precisa de entrada confirmada e de uma referência inequívoca na baseline aprovada. A interface diferencia ausência de baseline, ausência de visita naquele box, múltiplas visitas sem vínculo e ausência de entrada/registro. O tempo realizado permanece visível, sem barra artificial de 100% quando não existe meta.
- A planta 3D mostra nomes curtos dos técnicos em execução junto à placa da frota (nome completo no tooltip); placa permanece visível no hover. Respeita as opções de exibição de técnicos e placas; seleção de rótulos evita colisões. Técnicos de uma atividade vinculada a outro box não são atribuídos à placa atual.
- Tipografia numérica compartilhada: família configurável do sistema, algarismos alinhados, escala comum para KPIs e indicadores secundários, preservando escala da TV e impressão. Sem alteração de precisão, unidades ou cálculo.
- Testes: 76 testes Python de boxes aprovados, testes JS de fila e indicadores executados, sintaxe JS verificada. Ensaio completo de interface e validação da instalação real não realizados. Banco operacional das frotas 2049 e 1989 indisponível; motivo individual depende dos registros reais.
