# PCM 12.4.0 — Roteiro de homologação

**Candidata à homologação, não release de produção.** Base: 12.3.0. SQLite esquema 15. O pacote não contém o banco real, credenciais ou certificados. Executáveis Windows mantidos da versão anterior. A agenda independente ainda requer ativação explícita em instalações legadas, para não trocar a fonte de programação sem confirmação.

## Preparação

1. Guarde o pacote anterior e solicite à TI backup consistente do SQLite (não copie apenas o arquivo principal de um servidor ativo). Verifique o SHA-256 do ZIP.
2. Extraia em pasta separada; use `LEIA-ME-HOMOLOGACAO.txt` e `Iniciar_Homologacao_PCM.exe` para criar a cópia isolada e desativar o envio de e-mails. Não execute `app.py` diretamente com a cópia. Não restaure a cópia de teste em produção.
3. Confirme que a baseline, atividades, apontamentos, usuários e configurações originais continuam preservados no ambiente original. O iniciador desativa os usuários copiados e cria administrador exclusivo de teste.
4. Instale as dependências de desenvolvimento em ambiente de teste autorizado (`python -m pip install -r requirements-dev.txt`, `npm ci`, Playwright e navegador conforme `tests/run_all.py --help`). Execute `Rodar_Testes.cmd --browser` e, opcionalmente, `python tests/qa_agenda_homologacao.py` com Playwright instalado. Teste Windows, HTTP/HTTPS autorizados, IIS quando utilizado, telas e modo TV. Só aprove após a suíte completa e os testes manuais passarem.

## Casos de aceite (marcar e registrar evidência)

| Caso | Resultado esperado |
|---|---|
| Antecipar reforma de fevereiro para dezembro | Agenda muda; baseline e Curva S oficial não mudam por mera reserva. |
| Avanço de 50%, término vencido | Saldo continua nas próximas janelas; histórico não é reescrito. |
| Reforma ativa conflita com corretiva futura | Projeção desloca somente a reserva futura afetada quando encontra janela validada; compromisso original permanece. |
| Suspender reforma, corretiva e preventiva mantendo no box | Presença física mantida; mão de obra liberada; dependências bloqueadas. |
| Suspender e retirar do box | Vaga liberada; saldo e realizado preservados; frota não volta sozinha à fila apta. |
| Retomar saldo com data/horário | Verificação de box, equipe, duração, escala e conflito; confirmar entrada física. |
| Reprogramar etapa futura da reforma | Etapa e sucessoras afetadas mudam; etapas independentes e baseline não mudam. |
| Retirar etapa de rotina | Dependentes tratados; identidade estável e histórico de compromissos preservados. |
| Sem janela em 90 dias | Aviso e revisão manual; sem vaga ou técnico ficticiamente reservado. |
| Aderência por equipe, setor e grupo | Adiamento não melhora artificialmente o compromisso original; verificar extras e retiradas. |
| Fila, Oficina 3D, TV | Todos os boxes, inclusive vazios; ocupação física separada de reserva futura; suspensos visíveis. |
| Dois usuários tentando reservar o mesmo recurso | Segunda alteração conflitante rejeitada; nenhum dado parcial ou duplicado. |
| Reinício e backup/restauração de teste | Reservas, saldo, auditoria e baseline mantidos. |

## Limites técnicos

A busca de saldo e deslocamento automático tem horizonte finito de 90 dias; sugestões rápidas de rotina ainda têm janela menor. Reprogramação de rotina por etapa/retomada recebe datas e horários do operador e valida no servidor. Reservas fixadas, atividades já iniciadas e conflitos insolúveis exigem decisão do operador. O deslocamento automático é uma projeção calculada, não sobrescrita do compromisso histórico. A mudança de etapa de reforma recusa cadeias incompatíveis com dependências e capacidade. Refatoração focada nos módulos de agenda; não é reescrita integral do sistema.

## Evidências disponíveis

Ver `resultados/RESULTADOS_TESTES_V12.4.0.txt`. Testes direcionados e Node aprovados. Suíte geral parcial: freezegun e ruff indisponíveis; duas regressões identificadas durante a execução foram corrigidas e retestadas. Navegação local bloqueada pela política do ambiente de teste. Banco real e Windows/IIS não homologados. A aprovação de produção permanece bloqueada até a validação integral.
