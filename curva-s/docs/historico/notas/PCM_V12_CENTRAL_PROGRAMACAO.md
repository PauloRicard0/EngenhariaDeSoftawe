# V12.0.0 — Central de controle e programação inteligente

## Uso

1. Abra a agenda semanal da oficina (menu Programação). Ative a agenda independente somente em ambiente de teste após backup, caso ainda não esteja ativa.
2. A central apresenta KPIs do recorte visível. Expanda Liberações e impedimentos ou Simular impacto de atraso.
3. Na semana, os cartões exibem intervalos e estado; no dia, as barras usam eixo de tempo proporcional. Selecione uma frota, um box ou executantes.
4. Em Adicionar equipamento, escolha Reforma, frota e data mínima. Comparar alternativas calcula até cinco propostas distintas em um conjunto limitado de datas e estratégias; selecione uma, confira as etapas e confirme. O servidor recalcula e confere revisão e fingerprint.
5. Para frota parcialmente executada, escolha uma data futura e Reprogramar saldo restante. O motor preserva etapas concluídas e utiliza as datas reais das predecessoras. O saldo de etapa ativa é estimado proporcionalmente ao avanço físico registrado. Executantes atuais devem estar confirmados; impedimento ativo, posição confirmada incompatível ou troca de recursos ativos bloqueiam a confirmação. Não modifica apontamentos, baseline ou presença física.
6. A previsão de saída é condicional ao término da reserva vigente. Sem ocupação confirmada, reserva vigente ou com impedimento, não inventa a previsão. A simulação estende a referência em 1–20 dias úteis e identifica conflitos diretos de capacidade visível no mesmo box; não resolve cascatas, recursos humanos ou dependências. O cenário não grava alterações.

## Escopo e limitações

- Busca de alternativas limitada a cinco datas candidatas e duas estratégias; cada compactação usa horizonte de 30 dias. Não é otimização global e não desloca reservas de terceiros.
- O saldo é estimado a partir do percentual e não mede horas reais restantes. Reservas futuras exigem validação física no momento da entrada. A presença confirmada preserva a ocupação até a retomada prevista, quando o cálculo é viável.
- A simulação usa a capacidade nominal exibida, não alterações futuras de capacidade, e não tem valor de autorização operacional. Em escopo restrito, pode omitir frotas não visíveis.
- Gestão de impedimentos aproveita os registros existentes; não cria SLA, responsáveis novos ou fluxo de resolução independente.
- Normalização relacional, revisão corporativa da arquitetura, passaporte digital e gêmeo digital não foram desenvolvidos nesta entrega. A baseline, o esquema 14 e os executáveis originais foram mantidos.
- Testes dirigidos com dados fictícios: 33 Python, 3 verificações JS e teste de interface de agenda em 4 larguras. Sem homologação Windows/IIS, teste de carga ou suíte integral.
