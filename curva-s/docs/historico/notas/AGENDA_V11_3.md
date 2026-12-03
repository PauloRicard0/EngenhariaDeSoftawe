# V11.3.0 RC1 — Redesenho operacional

## Regras
- Baseline e Curva S continuam exclusivas da reforma. Reservas operacionais são gravadas em settings, com revisão otimista da base. Ativação é explícita; não duplica automaticamente o plano antigo.
- Busca de reforma valida até 14 dias corridos a partir da data solicitada, sem trocar executantes ou remover esperas. Não programa uma etapa já iniciada. Falha de janela nunca autoriza gravar sem validação.
- Manutenção de rotina reserva presença física continuamente, mas técnicos nos slots de trabalho. Dados legados sem slots permanecem conservadores. Cenários antigos precisam ser recalculados.
- Visões por frota, box e executante são recortes da mesma agenda. Pico por box refere-se a reservas visíveis e capacidade nominal, não disponibilidade garantida. Linhas vazias não equivalem a recursos livres. Janela real exige validação do servidor.
- Congelamento de semana exige planejador sem restrição de frota; uma referência por semana, não editável na interface. Não bloqueia alterações futuras na agenda. Aderência exibida conta conclusões com fim previsto e realizado na semana, não mede execução de horas parciais. Em rotina legada, se assinatura da etapa divergir, aparece como item a reconciliar. Não há IDs estáveis de etapa em todas as ordens.

## Limites e etapas seguintes
1. Compactação inteligente, substituição nominal autorizada, saldo de atividade em execução, busca global de recursos e reprogramação de excesso real não implementados.
2. Fila e admissão ainda usam referências existentes; não há publicação automática ou deslocamento do aprovado. Não confundir a agenda com ordem de entrada física.
3. Arraste move a proposta de dia, não permite redimensionar duração por pixel ou edição multisseleção. Visualização mensal, copiar semana, exportações próprias, undo e impressão por equipe pendentes. Mantido o comando de impressão existente.
4. Padronização foi focada na agenda; as demais páginas não foram redesenhadas. Testes de geometria não constituem homologação de funcionalidade de todas as páginas.
5. Suíte integral depende de freezegun; Windows, dispositivos, concorrência prolongada e rede corporativa pendentes.
