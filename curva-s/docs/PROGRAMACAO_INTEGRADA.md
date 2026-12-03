# Programação integrada — guia corrente

## Modelo de operação

O plano aprovado é a referência imutável da reforma e da Curva S. A programação operacional é independente da baseline: inclui reservas da reforma, corretivas e preventivas, além de serviços de centro de custo. A execução real é o registro de avanço, conclusão, impedimentos e movimentação física. Uma etapa concluída não libera por si só uma vaga se a frota permanece no box.

1. Abra Cronograma e programação. Consulte o quadro semanal por grupo e dia, e expanda as atividades quando necessário.
2. Crie a ordem de rotina com frota, modalidade, O.S., descrição, prioridade e etapas. A reforma usa as atividades cadastradas; não duplique suas etapas em ordens de rotina.
3. Defina especialidade, box, executantes e janela. A rotina suporta janelas de múltiplos dias quando validadas pelo motor de calendário e disponibilidade. Folgas, ausências, turnos, dependências e conflitos restringem reservas.
4. Simule e confirme a proposta. Alternativas e arraste de etapas podem exigir nova prévia se o estado mudou. A reserva não altera a baseline e não comprova entrada física.
5. Uma etapa liberada pode iniciar depois da janela original se a admissão, disponibilidade do box, frota, executantes e escala permitirem. A janela original permanece como referência de aderência.
6. Registre progresso, impedimentos, suspensão/retomada e saldo conforme a modalidade. Na conclusão da rotina, confirme permanência ou saída física. Não suponha liberação apenas pela conclusão técnica.
7. Consulte fila, permanência, quadro semanal, exportações e indicadores na respectiva tela. Previsões são condicionais e não equivalem a autorização de entrada.

## Atualização e limites

Use uma cópia verificada da base em instalação separada. A V14.0.0 mantém o esquema SQLite 16 da V13.2.1. Preserve o histórico, backup, pasta anterior e fila offline; sincronize ou exporte pendências antes de mudar versão ou origem. Não reabra uma base de esquema superior numa versão inferior. HTTPS remoto de produção e assinatura corporativa Ed25519 para a Central de atualizações continuam obrigatórios. O pacote candidato não contém assinatura oficial.

Os fluxos de persistência ainda são distintos; não há solver global ou motor único completo de todas as transições. As tabelas relacionais ainda são projeções dos documentos legados. Homologação de usuários simultâneos, dispositivos, navegadores e infraestrutura Windows/IIS permanece necessária. Consulte `V14.0.0-CONSOLIDACAO.md`.
