# PCM Maity V12.5.6 — comercial 0.2.1

**Candidata à homologação, não release de produção.** SQLite esquema 16, protocolo 1. Não contém banco de produção.

## Revisão implementada

- Programação por executante: tabela operacional imune à conversão automática em cartões, cabeçalhos e primeiras duas colunas fixos, divisórias, alinhamento centralizado, leitura de HH por pessoa e dia. Em telas estreitas, rolagem horizontal interna preserva a grade. Cartão compacto com texto completo no tooltip e detalhe por clique.
- Quadro semanal: cartões em uma coluna interna sem sobreposição, horário, frota, atividade, tipo/duração e executantes; coluna A programar some quando não existe demanda. Saldo ativo recebe destaque; etapas futuras reprogramadas não são marcadas como atrasadas apenas por mudança da reserva da frota.
- Por dia: linha do tempo e controles existentes preservados. Filtros visíveis inicialmente, botão Limpar filtros independente, seleção e edição encerráveis com Esc; também fechamento de TV por Esc (primeiro sai da tela cheia se necessário). Mantém validações de reserva e baseline.
- Ocupação: capacidade nominal útil pelo calendário, escala, ausências e limite da equipe. Horas ocupadas calculadas pela união dos intervalos de cada técnico dentro dos turnos; almoço não conta, sobreposições e horas fora da escala são avisadas. O recorte dos técnicos define a capacidade exibida, mas as reservas desses técnicos fora do filtro continuam ocupando seus horários. O saldo de HH não garante vaga física. Totais de aderência/conflitos são globais e identificados; perfis restritos não recebem totais globais. Duração por modalidade em detalhamento de demanda pode diferir do total ocupado deduplicado. Os cálculos consideram o cadastro operacional atual; testar empréstimos, mudanças de vigência e escalas reais na homologação.
- Fila: Web e TV renderizam apenas estações com fila positiva, sem alterar prioridade de admissão; ordenação visual padrão por maior espera, ordenação de entrada disponível na Web. Contagem de boxes cadastrados mantida. Permanência: apenas visitas/serviços relevantes, dimensões e margens reduzidas, métricas e horários mantidos. Não confundir serviço paralelo com ocupação física.
- TV: filtros e opção limpar quando ativos; mantém seleção durante a rotação e atualização, preserva ocupação física no escopo autorizado; fila e permanência continuam telas separadas. Se excederem a altura, a navegação existente percorre o conteúdo por rolagem em incrementos antes de avançar. Não é garantia de que qualquer quantidade de equipamentos caiba numa única tela. O layout não descarta fichas para caber.

## Comparação com a Versão 0 original

Comparação automatizada de inventário dos arquivos extraídos e dos nomes de funções e ações `data-action`/`data-routine` em app.js, routine-ui.js, agenda-timeline.js, week-grid.js e tv-layout.js: nenhum arquivo de código original ausente e nenhum nome de função ou ação original removido nessas áreas. Isso não prova paridade funcional/visual total. Corrigidas regressões identificadas nos prints: responsividade da tabela, estrutura dos cartões, escopo da ocupação e filtros; preservados controles, recursos de gravação e histórico. Alteração intencional: não mostrar boxes vazios na fila. O gêmeo digital, passaporte, projeções relacionais e demais mudanças de 12.5.5 permanecem.

## Testes e limites

- 72 testes Python de agenda aprovados em 8 módulos.
- 39/39 verificações lógicas Node aprovadas, incluindo regressões de ocupação e filtro, três modos de agenda, filas, TV, passaporte/gêmeo.
- 16 cenários estáticos Chromium de geometria de agenda (claro/escuro; 1366, 1024, 768, 390 px) passaram sem sobreposição dos elementos verificados.
- 8 cenários estáticos Chromium da fila/permanência em telas separadas e acesso ao último cartão aprovados.
- Smoke test HTTP real bloqueado por política do navegador do ambiente (ERR_BLOCKED_BY_ADMINISTRATOR). Sem banco operacional, Windows/IIS nem homologação integral. freezegun e ruff indisponíveis. Testes de geometria são fixtures; não são prova de renderização de todo banco real.

## Atualização

Se a versão ativa for 12.5.5 (esquema 16), o ZIP é candidato para atualização de mesmo esquema pelo PCM Server. Faça backup e teste em instalação de homologação antes de produção. Se a versão ativa for 12.5.4 ou anterior (esquema 15), siga a migração para 16 em cópia separada descrita no guia anterior; não force a Central de atualizações a aceitar mudança de esquema. Preserve dados/configurações e não exclua a versão anterior. Se o atualizador instalado ainda tiver o bug HTTP, use o gerenciador da versão corrigida e o procedimento documentado de transição. Não substitua manualmente o SQLite.
