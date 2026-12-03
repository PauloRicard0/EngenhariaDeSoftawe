# PCM Maity — simplificação operacional — candidata

Base: V12.6.27. SQLite 16, sem migração de esquema. O backup real não acompanha o pacote. Atualizar pelo fluxo normal do PCM Server após backup, em instalação de homologação antes de produção.

## Implementação
- Rotina corretiva/preventiva suspensa: retomar sem reserva de saldo prévia, com confirmação da presença, validação de jornada e habilitação, recursos atuais, capacidade física e fila. Impedimento encerrado na mesma transação. Preserva datas originais e avanço; projeção do saldo a partir do relógio da operação. Não permite iniciar atividade em folga.
- Reforma suspensa: retomada de uma etapa com cálculo automático via motor existente quando não há reserva apta; validação de execução, box, exclusividade, entrada e autorização explícita para encerrar impedimento. Se não houver encaixe imediato, permanece suspensa. A retomada simultânea de várias etapas segue restrita.
- Reprogramação de rotina: informar início, calcular término pelos turnos e folgas; validar duração e reservas. Cascata apenas com confirmação, mantendo histórico e duração das sucessoras. Não move reservas de outras frotas. API anterior com início/fim continua válida.
- Retirada de reserva fixada: confirmação específica, sem exigir desafixar primeiro; preserva baseline e registros. Alterar outras reservas fixadas continua protegido.
- Equipe inicial de reforma preenchida com equipe de entrada, real já escolhida ou programada, nessa ordem; confirmação de início e possibilidade de edição mantidas.
- Navegação: 12 rotas prioritárias; 8 rotas complementares em Mais opções (rota ativa sempre aparece). Não altera permissões, endereços, catálogo de layout ou playlist de TV. Oficina destaca 3 camadas; outras em Mais camadas. Não há remoção de dados.
- Resumo: cards de situação substituem rosca redundante na visão interativa; análises de qualidade, ocupação, trabalho registrado e dicionário recolhidos. TV preservada. Confiabilidade: barras de distribuição com horas e percentuais; Top 10 e filtros mantidos. Agenda: exportações PDF e PowerPoint agrupadas; rolagem já preservada pela versão anterior.
- Extração do componente de navegação para módulo JS próprio; compartilhamento da validação de janela operacional na admissão/retomada de rotinas.

## Limites e próximos passos
Não é refatoração integral: não unifica completamente editor/backend de reforma e rotina, não remove rotas antigas nem implementa ativação de módulos por administrador, não substitui a arquitetura completa do app.js ou toda renderização innerHTML. Não transforma todos os indicadores em painéis laterais nem acrescenta curva mensal de confiabilidade (API atual não fornece a série). Não faz alteração automática de todas as reservas fixadas nem múltiplas retomadas de reforma. Pódios e simuladores avançados não foram recalculados. A confirmação de impacto em cascata não é uma prévia detalhada antes/depois; é consentimento seguido de validação atômica. As validações de planejamento atuais permanecem onde não houve cobertura de testes. Os gráficos não foram homologados visualmente em navegador.

## Validação
- 163 testes Python selecionados passaram na rodada prévia à atualização de metadados de versão; incluíram 6 regressões novas. Cinco scripts Node de agenda/admissão, aderência, oficina e linha do tempo passaram. Ver relatório final.
- Cópia do backup real: integrity_check ok, foreign_key_check sem violações; 235 frotas, 45 linhas operacionais projetadas e 1 ordem de rotina no corte de 30/11/2026 12h. SHA do original antes/depois idêntico. Não foram feitas operações de escrita no banco real.
- Suíte integral indisponível (freezegun ausente); navegador completo, Windows, concorrência/carga e atualização in-place não homologados. Não usar como release definitiva antes dos testes no ambiente da oficina.
