# V10.2.0 RC1 — cinco prioridades

1. Homologação: testes direcionados de domínio, migração, layout e metadados. Não executada suíte integral (freezegun indisponível), nem Windows/IIS/Android/TV reais. Não aprovar produção.
2. PCM Mobile: entrada `/mobile#actions`, layout mais compacto e reuso de pesquisa, escopo, formulários e fila de apontamentos existente. Não é PWA; não garante abrir offline, nem carrega somente dados mínimos. Teste real de celular pendente.
3. Prontidão: checklist declaratório por frota, inclusive materiais e ferramentas, com autor, versão e justificativa. Não integra ERP, estoque, quantidades ou reservas; não bloqueia admissão automaticamente.
4. Liberação: administrador registra/revoga após conferência e teste funcional. Todas as atividades ativas devem ter 100%, encerramento, datas válidas e sem impedimento. Alterações do escopo ou apontamento exigem revisão. Não altera a conclusão física nem movimentação. Histórico por auditoria. A política de delegação da liberação precisa de validação da oficina.
5. Arquitetura: módulo de domínio separado, módulo de apresentação e cache de visitas planejadas limitado à baseline, identidade e revisão da configuração. Não cacheia sessões nem posições físicas. Ainda não há benchmark ou modularização integral.

## Migração — não utilizar diretamente na produção

- Preserve V10.1.0 e exporte backup do esquema 12 após parar o servidor.
- Use outra máquina/conta Windows para homologar, com destino independente de réplicas e rede autorizada. Não execute simultaneamente duas instâncias da mesma base operacional.
- Extraia o pacote em pasta separada. Abra Gerenciador de instalação > Iniciar projeto a partir de backup; selecione explicitamente o arquivo. A restauração guiada aceita esquema 12 ou 13, verifica integridade e migra a cópia temporária; a origem não muda. Um banco operacional existente é arquivado. Não utilize atualização automática entre esquemas diferentes.
- O backup não garante atualidade só pelo nome/data do arquivo. Confira data, conteúdo e origem. O esquema 13 não abre na V10.1.0: para voltar, pare o servidor e restaure o backup anterior usando o código anterior; registros posteriores à migração exigem reconciliação.
- Testar usuários/escopos, atividades, liberação, reabertura, auditoria, backup e restauração e acesso móvel com uma cópia representativa antes da implantação.
