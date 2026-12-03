# V7.17.1 — Correção do editor de impedimentos
- O evento da caixa de seleção agora é tratado também no diálogo de edição, fora do elemento raiz. Os campos de motivo, abrangência e detalhe são exibidos ao marcar; o motivo é obrigatório. Desmarcar limpa os campos e salvar encerra a ocorrência.
- A lista de motivos utiliza a mesma configuração normalizada do cadastro de metas, com os padrões existentes quando necessário. A seleção previamente gravada continua disponível.
- Ao abrir o editor e ao voltar de uma confirmação, o estado visual e a obrigatoriedade são sincronizados.
- Instruções explícitas no editor: marcar e salvar abre; desmarcar e salvar encerra; trocar o motivo e salvar encerra o anterior e abre o próximo. Alterações de detalhe/abrangência também iniciam nova ocorrência conforme regra existente.
- Não altera o motor, a baseline, o banco ou as regras de cálculo de horas. Apenas o momento do salvamento (recepção no servidor) é registrado; não permite datas retroativas.
