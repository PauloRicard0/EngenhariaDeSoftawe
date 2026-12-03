# PCM Maity — Planejamento e Controle da Manutenção

**Versão 16.4.0 (comercial 0.9.0) · SQLite esquema 22 · entrega final.**

Sistema de planejamento e operação da oficina: reformas, corretivas/preventivas, centros de custo, fila, presença nos boxes, execução, Curvas S, confiabilidade, programação, TV, Oficina 3D e auditoria. O núcleo usa Python e SQLite; a interface usa módulos JavaScript sem etapa de build.

**Testes não executados nesta revisão, por solicitação do usuário.** O pacote não possui certificação de produção nem assinatura Ed25519 corporativa. Resultados de versões anteriores não validam este código.

## Comece por estes documentos

| Documento | Conteúdo |
| --- | --- |
| [Manual de atualização pelo PCM SERVER](docs/ATUALIZACAO_PCM_SERVER_V16.4.0.html) | Caminho correto para ativar 16.4.0 e migrar o banco em cópia, com preservação da instalação anterior. |
| [Notas da entrega final](docs/V16.4.0-ENTREGA-FINAL.md) | Correções aplicadas, definições dos indicadores, mudanças de comportamento e limites. |
| [Manual geral](MANUAL_GERAL_PCM.html) | Operação atual e referências históricas identificadas. |
| [LEIA-PRIMEIRO-V16.4.0.txt](LEIA-PRIMEIRO-V16.4.0.txt) | Instrução inicial curta, inclusive assinatura e migração. |
| [CHANGELOG](CHANGELOG.md) | Alterações por versão. |

## Atualizar uma instalação existente

Receba `PCM_MAITY_V16.4.0_Final.zip` e `PCM_MAITY_V16.4.0_Final.zip.sha256`. Extraia o ZIP completo em uma pasta local nova e permanente. A raiz é `curva-s/`; use o **PCM_Server.exe dessa nova pasta**, na mesma conta Windows da instalação atual.

No **Gerenciador de versões**, confira versão, esquema e banco e escolha **Atualizar usando o banco operacional atual**. O passo a passo inclui backup, parada, migração de uma cópia e início explícito. **Não execute `app.py` diretamente para substituir a partida corporativa.**

A **Central de atualizações → Atualizar por ZIP** aceita apenas pacote assinado e o mesmo esquema de banco; não executa a passagem 21 → 22. O `.sha256` verifica integridade e não substitui assinatura. Uma instalação com política `release-signing-public.pem` ativa também bloqueia a ativação direta; mantenha a chave/política e encaminhe à TI para procedimento autorizado.

## O que esta versão consolida

- Programação conserva atendimento suspenso; reativação reconcilia fila e atendimento.
- Reformas seguem independentes da previsão. Retomadas de rotina e centro de custo deixam de reprogramar reservas implicitamente.
- Fila distingue episódio e destino atual, registra períodos conhecidos e permite prioridade justificada sem reserva. Elegibilidade individual e vagas reais aparecem separadas.
- HH usa jornada individual e calendário capturado por sessão; legado desconhecido permanece estimativa identificada.
- Curva S principal mantém o escopo aprovado fixo. Desvio financeiro compara escopo orçado, com valores sem referência e pendências separados.
- Referência financeira pode ser aprovada independentemente da baseline física, com distribuição explícita.
- Confiabilidade explicita frotas cobertas, eventos, coorte do MTTR, metas por grupo e divergências entre PCM e fonte importada.
- Permissões mostram herança; novas exceções técnicas têm prazo e revisão de regras. Catálogo visual e diagnóstico de carregamento foram corrigidos.

Preservados: funções, temas, navegações, exportações, baselines, dados e histórico. Não houve remoção ampla de CSS ou de documentos sem aprovação. A decomposição integral dos módulos maiores e a medição histórica completa da elegibilidade da fila permanecem como evolução técnica; esta entrega não afirma uma reescrita completa da arquitetura.

## Código, arquivos históricos e ferramentas

`release.json` identifica versão 16.4.0, esquema 22, canal e condição de testes; `VERSION` conserva o número comercial 0.9.0. `ENTREGA-V16.4.0.json` registra o escopo e os limites, sem substituir o hash do ZIP.

As ferramentas e os testes existentes permanecem no código para manutenção futura, mas não foram executados na preparação desta entrega. Os executáveis Windows fornecidos permanecem sem recompilação. A documentação antiga abaixo é preservada como histórico: seus iniciadores locais, números, resultados de testes e condições de homologação pertencem às versões citadas.

---

## Registro histórico do README até V16.3.5

> As orientações desta seção foram escritas para versões anteriores. Para instalar/atualizar a entrega atual, use os documentos 16.4.0 acima. Relatórios antigos não comprovam validação desta entrega.

Sistema web da Oficina Agrícola Maity para planejar e acompanhar a reforma de frotas (Reforma Safra 26/27): cronograma semanal, Curva S,
fila e fluxo por box, apontamentos em campo, Modo TV, Oficina 3D, custos e auditoria. O servidor é Python só com a biblioteca padrão e
SQLite; a interface é JavaScript puro, sem etapa de build.

[Auditoria e homologação da V15](docs/AUDITORIA-V15.md)

**Versão 16.3.5 (comercial 0.8.5)** — candidata à homologação, esquema SQLite 21. [Fila operacional de reformas](docs/V16.3.5-FILA-OPERACIONAL.md) · [Melhorias anteriores](docs/V16.3.4-OPERACAO-E-MELHORIAS.md) · [Resultados da versão](docs/resultados/RESULTADOS_TESTES_V16.3.5.txt) · [Alterações](CHANGELOG.md).

A programação organiza a previsão das reformas e não impede a entrada, o início ou a continuidade por ausência de reserva, janela futura ou vencida. O serviço pode começar a partir do cadastro, mesmo sem plano aprovado, desde que os recursos reais e as dependências técnicas estejam válidos. A baseline e as reservas permanecem preservadas. Uma suspensão explícita do atendimento exige reativação; retirar apenas a reserva não suspende o serviço.

**Colocar na fila**, **Alterar espera** e **Retirar da fila** registram a demanda operacional de uma reforma, com etapa, box, horário e histórico próprios. Não exigem programação, vaga ou equipe livre. Retornos após saída durante pausa aparecem com seu impedimento; a entrada física encerra a espera. O cronômetro da espera registrada usa seu próprio início, e referências antigas da programação ficam identificadas. A migração para o esquema 21 mantém os dados anteriores e não transforma todas as frotas cadastradas em fila.

Gestor e Encarregado com apontamento podem operar nas telas e frotas liberadas, incluindo retirada física e retomada, sem adquirir permissão de programar. Autorizações específicas de entrada, exceções técnicas, correção de O.S., revisão de conflitos históricos e gestão do atendimento são opcionais por usuário. Novas contas e contas existentes não recebem automaticamente essas autorizações.

A confirmação de entrada conserva a etapa e os executantes selecionados. Quando a política permite, o editor completo e o início rápido confirmam presença e início na mesma transação; a entrada separada permanece disponível. A retomada não recalcula a agenda. Reprogramar o saldo continua sendo uma decisão própria de programação, com prévia e revalidação.

A retirada física continua disponível depois da pausa, com o motivo de eventual bloqueio. Entrar no box, iniciar trabalho, pausar e retirar têm decisões próprias. Corretivas e preventivas permitem confirmar a entrada antes do início, mantendo a vaga ocupada sem gerar horas produtivas. Movimentação, agenda e substituição validam presença, concorrência, confirmação e serviços paralelos antes de gravar.

Administração possui um cadastro central de **Turnos**, reutilizado na seleção de jornada dos colaboradores. Horários antigos podem ser agrupados em uma conversão explícita. A tela de dependências distingue proteção contra exceções e liberação desta execução, com nomes de etapas e ações aplicáveis à seleção.

A revisão reúne programação com plano/reserva/real, Curva S financeira rastreável, disponibilidade por grupo versus meta/MTBF/MTTR, controles responsivos e diagnóstico de instalação/backup/recuperação. A telemetria do navegador registra somente medidas locais, sem dados dos apontamentos ou credenciais. Para o pacote de homologação local, abra `INICIAR_PCM_LOCAL.cmd` na raiz extraída e siga `LEIA-PRIMEIRO.txt`. O arquivo da empresa é copiado antes da migração.

**V14.3.0 — qualidade e pré-produção:** [escopo, critérios, limites e homologação](docs/V14.3.0-QUALIDADE.md).

**V14.1.2 — navegação direta:** [escopo e validação](docs/V14.1.2-NAVEGACAO.md).

**V14.1.1 — refinamento de interface:** [alterações e validação](docs/V14.1.1-INTERFACE.md).

**V14.1.0 — consolidação operacional:** [escopo, operação e limitações](docs/V14.1.0-OPERACIONAL.md).

**Correções operacionais 14.0.1 (histórico):** [escopo e testes](docs/V14.0.1-CORRECOES.md).

**Consolidação parcial — não homologada:** [escopo e testes](docs/V14.0.0-CONSOLIDACAO.md).

**Evolução integrada:** [V13.2.0](docs/V13.2.0-EVOLUCAO-INTEGRADA.md). Preserve a fila IndexedDB antes de rollback.

**Importante:** API remota de produção exige HTTPS; a Central de atualizações exige assinatura Ed25519 e `cryptography`. Esta candidata é distribuída sem assinatura oficial. Leia [Estabilização V13.1.3](docs/V13.1.3-ESTABILIZACAO.md) antes de instalar.

## Instalar e operar

O guia de referência é o **[Manual geral](MANUAL_GERAL_PCM.html)** (fonte em `MANUAL_GERAL_PCM.md`): instalação do zero, armazenamento e
atualização, certificados, inicialização automática no Windows, diagnóstico, Central de atualizações e a migração Direct → IIS
(`iis/GUIA_IIS.md`).

Em resumo: Windows, Python 3.11 ou superior (64 bits), ZIP extraído em uma pasta fixa com permissão de gravação, e execução de
`PCM_Server.exe`. Ao abrir uma versão superior, use o Gerenciador de versões para confirmar a troca e a migração em cópia, quando necessária. Preserve AppData, os backups e as pastas anteriores; confira o caminho operacional na configuração.
`PCM_Parar.exe` encerra o servidor; `LEIA-ME-HOMOLOGACAO.txt` e `LEIA-ME-PCM-PARAR.txt` acompanham os executáveis de homologação e de parada.

## Para quem mantém o código

```
python -m pip install -r requirements-dev.txt     # freezegun e ruff, nas versões fixadas
python tests/run_all.py                           # análise estática + testes Python + verificações Node
python tools/empacotar_release.py --check         # a release está pronta para virar ZIP?
python tools/medir_operacao.py --saida medicao.json # ensaio HTTP em base sintética descartável
```

- **Testes:** [docs/TESTES.md](docs/TESTES.md) — o executor único, o relógio fixo, `--at`, a etapa de navegador e o estado atual das
  verificações. No Windows, `Rodar_Testes.cmd`.
- **Release:** [docs/RELEASE.md](docs/RELEASE.md) — versão (`release.json`), CHANGELOG, resultados, executáveis e ZIP.
- **Documentos antigos** (revisões, resultados de cada versão, notas do servidor corporativo): [docs/README.md](docs/README.md).

### Mapa do código

| Onde | O quê |
|---|---|
| `app.py` | servidor HTTP e API (`ThreadingHTTPServer`), sessões, permissões e entrega dos arquivos de `static/` |
| `storage.py` | SQLite (modo WAL), contas, esquema (`SCHEMA_VERSION`) e cópias de segurança |
| `account_lifecycle.py`, `local_admin.py` | sessões deslizantes, TVs pareadas, senha temporária, códigos de recuperação; administração local de contas (PCM Server/CLI) |
| `backup_engine.py`, `preflight.py` | catálogo, retenção e ensaio das cópias; verificação antes de iniciar |
| `config_sections.py` | gravação de cadastros por seção (edição concorrente) |
| `motor.py`, `planning.py`, `planning_process.py` | motor de programação da reforma; cenários e publicação da baseline; cálculo em processo separado |
| `box_release.py`, `scope.py`, `access.py`, … | regras de box, escopo por frota e permissões; um módulo por assunto |
| `reform_physical.py`, `routine_presence.py`, `physical_registry.py` | validações de saída, visitas físicas de rotina e projeção compartilhada de presença |
| `static/physical-actions.js`, `static/maintenance-dialog.js`, `static/design-system.css` | apresentação de presença, confirmações, comandos e escala visual comum |
| `static/` | interface (módulos ES carregados pelo navegador, sem bundler); `three.js` e `LICENSE-three.txt` são de terceiros |
| `static_delivery.py` | entrega de `static/` com versão de build (hash do conteúdo) e cache imutável; não use `?v=` manual |
| `release_fingerprint.py` | impressão digital do código gravada no relatório de testes e conferida pelo empacotador |
| `pcm_install.py`, `corporate_server.py`, `update_center.py` | instalação, supervisor do servidor corporativo e Central de atualizações |
| `corporate_source/` | fontes Go dos executáveis do Windows; `build.py` os recompila e confere o `SHA256SUMS` |
| `iis/` | `web.config`, guia e script de provisionamento para publicar atrás do IIS |
| `tests/` | testes Python (`test_*.py`), verificações Node e de navegador (`check_*`), executor (`run_all.py`) |
| `tools/` | ferramentas de manutenção (`empacotar_release.py`) |
| `release.json` | a versão do pacote: única fonte do número |

O sistema em si não depende de nenhum pacote além da biblioteca padrão; `requirements-dev.txt` e `package.json` são só dos testes.

O inventário integral do ZIP original e o mapa de relações entre módulos estão em `docs/auditoria-v1632/`. O relatório distingue defeitos corrigidos, dívida estrutural ainda presente, sugestões de remoção aguardando aprovação e verificações que dependem de navegador/Windows reais.
