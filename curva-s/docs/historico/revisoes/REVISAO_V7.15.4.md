# V7.15.4 — Permanência compacta por box

Base: V7.15.3. Alterações limitadas à apresentação da permanência e testes.
- Mesmo componente visual de estação e cartão da fila. Boxes vazios e posições inferidas não entram na lista de permanência. Posições inferidas aparecem apenas como contagem de confirmação pendente; não alteramos o cálculo de ocupação do motor.
- Por box: ocupação física confirmada/capacidade, média das horas úteis medidas, quantidade acima do planejado e fila real. A média exclui visitas sem tempo medido.
- Por frota: ícone cadastrado, identificação, técnico(s) em execução no box (se ausentes, indicação explícita), avanço físico geral pelo endpoint já utilizado nas outras páginas, atividades concluídas/total, edição da atividade local conforme permissão, horas planejadas/realizadas, desvio, entrada e saída planejada válida.
- Cores: verde abaixo de 80%, amarelo de 80% a 100%, vermelho acima de 100%, cinza sem comparação. Limites fixos nesta versão.
- Modo TV usa os mesmos cartões, sem edição; divide cada box em blocos de até 3 frotas para auxiliar a paginação.
- Sem referência: conserva a causa específica fornecida pelo backend; sem estimativas fictícias. Não altera baseline, banco ou motor.

Validação: 76 testes Python test_box*.py; testes JS check_box_permanence, check_operational_metrics e check_visible_queue; sintaxe JS. Validação visual real no navegador e teste de atualização com rotação pausada não executados nesta revisão.
