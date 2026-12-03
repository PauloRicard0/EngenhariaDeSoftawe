# Mapa estrutural e dependências — PCM V16.3.2

## Escopo e reprodução

Fotografia gerada em **02/12/2026 07:12:51 — America/Sao_Paulo (UTC−03:00)**. Inventário automatizado de todos os arquivos elegíveis do pacote, com caminho, tamanho, linhas e SHA-256; parsing de Python e JavaScript e leitura dirigida dos pontos de integração. **Não houve leitura manual integral, inspeção visual, navegador ou execução dos iniciadores Windows nesta análise.**

Os caminhos abaixo são relativos à raiz do pacote. `METRICAS_E_DEPENDENCIAS.json` contém o inventário, o grafo de importações, a tabela de rotas e as ocorrências CSS completas. Os scripts da auditoria somente leem fontes e escrevem estes dois relatórios; não importam o aplicativo nem abrem SQLite.

```bash
python codigo/docs/auditoria-v1632/auditar_estrutura.py --original ../audit_input_v1632
```

Ferramentas usadas: Python 3.12.16; Node v24.22.3; Acorn 8.18.0. O helper JavaScript usa o Acorn já embutido no Node, com `--expose-internals`. Essa dependência é da auditoria, não do PCM. Se a distribuição do Node não expuser esse parser, o script para com erro explícito; não substitui o resultado por regex.

Exclusões: Git, caches, ambientes e dependências instaladas, diretórios de dados/backup/log temporários, bancos SQLite e seus journals, temporários e os dois arquivos de saída para evitar autorreferência. O conteúdo de `codigo/docs/auditoria-v1632/` é inventariado como anexo e fica separado da base comparável; métricas de linguagem e família abaixo usam a base comparável. Rodadas futuras podem mudar contagens se outros arquivos forem alterados.

Base original: `/workspace/scratch/4b18555ac158/audit_input_v1632`. Árvore atual: `/workspace/scratch/4b18555ac158/pcm_v16_3_2`. Hash do conjunto comparável atual: `ad66b2fa9f88afa14cfe8553bfef0b802ecf02e311bb8140dd1157ce0b357d6d`.

## Inventário e famílias

| Medida | Original | Atual |
|---|---:|---:|
| Arquivos comparáveis | 741 | 798 |
| Tamanho comparável, bytes | 24699035 | 25312091 |
| Python | 341 | 362 |
| JavaScript (.js/.mjs/.cjs) | 170 | 187 |
| CSS | 18 | 18 |
| HTML | 5 | 5 |
| Go | 4 | 4 |
| CMD/PowerShell | 6 | 6 |
| Testes e ferramentas de teste | 263 | 282 |
| Documentação e evidências | 137 | 155 |
| Terceiros e suas licenças | 33 | 33 |

Incluindo os anexos disponíveis desta auditoria, o inventário atual contém 804 arquivos (sem os dois outputs autorreferentes). Papéis não são aditivos: um teste Python conta em Python e em testes; uma licença de terceiro também conta como documentação.

| Família/diretório | Arquivos atuais | Bytes | Papel principal |
|---|---:|---:|---|
| `[raiz do pacote]` | 5 | 16396 | Entrada local de homologação, orientação e empacotamento. |
| `codigo/.github/` | 1 | 2105 | Automação CI. |
| `codigo/[módulos e arquivos da raiz]` | 170 | 16695713 | Servidor HTTP, regras, persistência, administração, manifestos e binários Windows. |
| `codigo/corporate_source/` | 6 | 30764 | Fontes Go dos iniciadores Windows e script de compilação. |
| `codigo/docs/` | 109 | 621434 | Documentação, histórico e resultados gravados. |
| `codigo/iis/` | 3 | 13461 | Provisionamento e instruções de IIS. |
| `codigo/qrcode/` | 25 | 96071 | Pacote Python de terceiro incluído no projeto. |
| `codigo/static/` | 159 | 5301824 | SPA modular, CSS, imagens, oficina 3D e exportações. |
| `codigo/tests/` | 281 | 1832885 | Testes Python/Node, scripts de navegador e QA. |
| `codigo/tools/` | 3 | 16731 | Ferramentas de manutenção, manual, integridade e release. |
| `codigo/vendor/` | 3 | 294573 | Wheels para leitura/exportação Excel. |
| `validacao/` | 21 | 269819 | Evidências e relatórios históricos de validação. |
| `validacao_v163/` | 4 | 51916 | Evidências e relatórios históricos de validação. |
| `validacao_v1631/` | 4 | 37792 | Evidências e relatórios históricos de validação. |
| `validacao_v1632/` | 4 | 30607 | Evidências e relatórios históricos de validação. |

## Concentração do código próprio

Maiores arquivos próprios, incluindo os binários entregues (terceiros e anexos desta auditoria excluídos):

| Arquivo | Bytes | Tipo |
|---|---:|---|
| `codigo/Iniciar_Homologacao_PCM.exe` | 8223232 | `.exe` |
| `codigo/PCM_Parar.exe` | 2680832 | `.exe` |
| `codigo/PCM_Diagnostico.exe` | 1802752 | `.exe` |
| `codigo/PCM_Server.exe` | 1802752 | `.exe` |
| `codigo/static/app.js` | 807197 | `.js` |
| `codigo/app.py` | 213092 | `.py` |
| `codigo/static/style.css` | 166527 | `.css` |
| `codigo/MANUAL_GERAL_PCM.html` | 129670 | `.html` |

Maiores fontes próprias de execução, separadas de binários, testes e documentação:

| Arquivo | Bytes | Linhas físicas |
|---|---:|---:|
| `codigo/static/app.js` | 807197 | 10246 |
| `codigo/app.py` | 213092 | 3331 |
| `codigo/static/style.css` | 166527 | 2241 |
| `codigo/static/routine-ui.js` | 107245 | 433 |
| `codigo/corporate_server.py` | 91406 | 1206 |
| `codigo/motor.py` | 79846 | 1570 |
| `codigo/static/office.js` | 64862 | 1402 |
| `codigo/routine_maintenance.py` | 63830 | 979 |
| `codigo/static/operation.css` | 56078 | 823 |
| `codigo/static/components.css` | 53162 | 492 |
| `codigo/static/routine.css` | 42538 | 160 |
| `codigo/reliability.py` | 40044 | 697 |
| `codigo/static/plant.css` | 37305 | 474 |
| `codigo/static/design-system.css` | 34704 | 308 |
| `codigo/static/plant-editor.js` | 31488 | 561 |

Linhas físicas não medem complexidade de forma isolada: arquivos compactados ou com muitas instruções por linha distorcem essa comparação. `app.py` concentra o transporte e a orquestração de várias gravações; `static/app.js` concentra estado, composição de páginas e eventos. Essa concentração recomenda extrações graduais com contratos e regressões, sem remover funcionalidades.

## Percurso da execução e limites entre camadas

```mermaid
flowchart TD
  A["Iniciadores locais / Windows"] --> B["app.main / servidor HTTP"]
  B --> C["static_delivery: index → boot → app.js"]
  C --> D["Módulos de tela e ações"]
  D --> E["/api/*: sessão, permissões e escopo"]
  E --> F["Domínios de planejamento e operação"]
  F --> G["Store.db / SQLite"]
  G --> H["Auditoria, revisões e projeções"]
  H --> D
```

| Ponto | Fonte e relação observada |
|---|---|
| Entrada de homologação local | `INICIAR_PCM_LOCAL.cmd` procura Python 3.11+ e chama `iniciar_local.py`; `start()` prepara a cópia isolada, desabilita e-mail/sincronização nesta execução e chama `app.main(["serve", ...])`. |
| Servidor | `codigo/app.py:main`, `http_transport.BoundedServer` e `API.route`. A rota `/healthz` verifica uma conexão; demais recursos públicos passam por `static_delivery.serve`. |
| Navegador | `static/index.html` carrega `/boot.js` como módulo; o bootstrap faz `import("/app.js")`. `static_delivery.rewrite` adiciona versão aos assets; o front organiza a navegação em `page-registry.js` e módulos de domínio. |
| API | `access.ROUTES` registra método, caminho e permissões; `access.authorize` acrescenta papel/telas; `scope` restringe frotas. `API.route` despacha consultas, autenticação e fronteiras específicas. |
| Gravação geral | `API.write_record` abre a transação, revalida sessão e autorização, e escolhe os métodos de `API.WRITE_ROUTES`. As verificações de versão/presença pertencem aos respectivos domínios. |
| Rotina e agenda | `/api/routine` → `routine_api.handle/_execute` → `routine_maintenance`, `routine_lifecycle`, `routine_presence` e `operational_agenda`; várias operações são ações do mesmo endpoint, não rotas HTTP separadas. |
| Persistência | `storage.Store.db` usa `BEGIN IMMEDIATE` para gravação, chaves estrangeiras e rollback; `Store.hold`/`TransportMixin.send_data` diferem a entrega da resposta até o commit. Não há ORM ou serviço de banco separado na árvore. |
| Projeções e cache | `operational_state.ProjectionCache`, `state_read_cache.StateCache` e `state_delta.DeltaCache` se apoiam em identidade/revisão, escopo e contexto de consulta; cache não substitui validação no caminho de escrita. |
| Backup e restauração | `backup_engine`/`backup_worker` coordenam cópias; `storage.copy_database` usa a API de backup SQLite; `recovery_check` valida cópia de ensaio; `project_migration` coordena restauração sob exclusão. |

### Mapa dos domínios

| Domínio | Módulos representativos | Dados/contrato principal |
|---|---|---|
| Cadastro e calendário | `catalog`, `config_sections`, `shift_catalog`, `workhours`, `motor` | `settings`, `maintenance_structure`, `activity`; turnos e equipes alimentam capacidade. |
| Plano aprovado e simulação | `motor`, `planning`, `replan`; `app.API.simulation` | `baseline`, pedidos/revisões e cenários; plano aprovado protegido por triggers. |
| Reforma e presença | `execution_fields`, `execution_log`, `start_confirmation`, `reform_physical`, `physical_registry`, `physical_occupancy` | `actual`, `location`, reservas de entrada e registro físico; execução e presença têm contratos distintos. |
| Agenda independente | `operational_agenda`, `agenda_storage`, `agenda_lifecycle`, `live_agenda`, `operational_calendar` | Reservas normalizadas `agenda_*`; projeção operacional separada da baseline. |
| Rotina/centro de custo | `routine_maintenance`, `routine_lifecycle`, `routine_presence`, `routine_projection`, `cost_center` | `routine_order` e dados do centro de custo; compatibilidade física e executores compartilhados. |
| Dependências e paralelismo | `precedence_exception`, `operational_dependencies`, `executor_exclusivity`, `admission_staff` | Autorizações excepcionais não substituem capacidade física, disponibilidade de equipe ou segurança. |
| Custos | `costs`, `financial_sources`, `finance_integrity`; `static/financial-model.js` | `finance`, `cost_batch`, `cost_line`, `cost_plan`; importação e conciliação. |
| Confiabilidade | `reliability`, `excel_preview`, `static/reliability.js` | `work_order*`; indicadores calculados a partir de O.S. importadas e configurações. |
| Contas e segurança | `access`, `scope`, `account_lifecycle`, `network_security`, `http_transport` | `users`, `session`, políticas, escopo e auditoria. |

O JSON lista declarações SQL encontradas como texto de fonte. Essa lista não substitui o esquema efetivo de um banco: existem migrações, extensões e tabelas criadas por módulos auxiliares, e os testes também contêm SQL de fixtures. Nenhum banco operacional foi aberto para produzir este mapa.

### Iniciadores Windows

| Artefato | Fonte/encaminhamento |
|---|---|
| `PCM_Server.exe` / `PCM_Diagnostico.exe` | `corporate_source/main.go` chama `corporate_server.py`; o nome do executável seleciona diagnóstico. `corporate_source/build.py` compila o servidor e copia o mesmo binário para diagnóstico. |
| `PCM_Parar.exe` | `corporate_source/parar/main.go`; procura Python e chama `pcm_parar.py`, que valida a configuração e solicita encerramento autorizado. |
| `Iniciar_Homologacao_PCM.exe` | `corporate_source/homologacao/main.go`; prepara e serve a homologação por `pcm_homologacao.py`, com escolha de rede/certificado. |
| CMDs e IIS | `Servidor_Oficina.cmd` e `PCM_Gerenciador_Instalacao.cmd` abrem o gerenciador; `iis/provisionar.ps1` atende implantação IIS. `Rodar_Testes.cmd` aciona a verificação. |
| Compilação/verificação | `corporate_source/build.py`, `go.mod` e `SHA256SUMS`. Presença e código-fonte não comprovam execução em Windows, assinatura ou validade operacional dos binários. |

## Imports e superfície HTTP

Python: **362 arquivos analisados por AST**, 3502 registros de importação e 1458 arestas locais únicas (arquivo → arquivo). JavaScript: **187 arquivos analisados**, 567 importações AST, incluindo imports dinâmicos literais e reexports; 87 módulos alcançáveis desde `boot.js`, incluindo carregamento sob demanda.

Estar fora desse fechamento de imports não prova código sem uso: `mobile-check.js`/`mobile-module.js` entram por outra página HTML e `pptxgen-bundle.js` é inserido como script por `agenda-page-export.loadPptx`. Os demais caminhos fora do fechamento constam no JSON para rastreio, sem indicação automática de remoção. Há também imports de teste construídos por expressões; eles são listados separadamente e não resolvidos por adivinhação.

Referências locais ausentes: Python **0 candidatos**, JavaScript **0 imports literais**. Erros de parsing: Python **0**, JavaScript **0**. Dependências Python externas sem classificação: **0**. Esses números cobrem caminhos declarados estaticamente; expressões construídas em runtime são registradas como limite da análise.

O parser identificou 0 correspondências textuais `import(...)` que não são importações executáveis no AST (por exemplo, dados de teste). Elas aparecem separadas no JSON e não contam como arquivos faltantes. Importações com `/nome.js` são resolvidas contra `codigo/static/`, pois são URLs servidas pelo PCM.

O registro `access.ROUTES` contém **85 pares método/caminho** (16 GET e 69 POST), **81 caminhos distintos**. `API.WRITE_ROUTES` cobre 30 handlers; outras rotas têm despachos específicos. A tabela completa e as chamadas literais `api(...)`/`fetch('/api/...')` estão no JSON; chamadas indiretas e ações de `/api/routine` não devem ser tratadas como endpoints ausentes.

### Dependências externas e opcionais

| Dependência | Classificação observada |
|---|---|
| `qrcode`, Three.js, PptxGenJS/JSZip | Fontes/bundle e licenças entregues na árvore. O bundle PPTX não implica que exista um arquivo JSZip separado. |
| `openpyxl`, `defusedxml`, `et_xmlfile` | Três wheels em `vendor/`; `excel_preview.use_bundled_reader` adiciona os arquivos ao `sys.path`. Não são imports locais quebrados. |
| `cryptography` | Dependência externa de certificados/assinaturas. Os imports estão nesses caminhos funcionais; disponibilidade deve ser validada na implantação que usar tais funções. |
| `PIL`, `lxml`, `png`, `colorama` | Backends/CLI opcionais do pacote QR ou QA de interface nativa; fallback/contexto consta no grafo. Não foram confundidos com módulos próprios faltantes. |
| `freezegun`, `ruff`, `puppeteer-core`, Playwright | Ferramentas de teste; `requirements-dev.txt` e `package.json` separam esses requisitos do runtime. Node não é requisito do servidor PCM. |
| `markdown` | Somente geração do manual HTML por `tools/gerar_manual_html.py`. |
| `msvcrt`, `winreg`, `node:*` | Bibliotecas de plataforma/stdlib; não são dependências Python locais ausentes no Linux. |

### Módulos próprios com maior número de importadores no runtime

| Módulo | Arquivos próprios que o importam |
|---|---:|
| `codigo/motor.py` | 44 |
| `codigo/box_release.py` | 28 |
| `codigo/storage.py` | 26 |
| `codigo/routine_maintenance.py` | 24 |
| `codigo/planning.py` | 21 |
| `codigo/standards.py` | 20 |
| `codigo/audit.py` | 18 |
| `codigo/pcm_install.py` | 17 |
| `codigo/operational_errors.py` | 15 |
| `codigo/corporate_server.py` | 14 |
| `codigo/corporate_setup.py` | 13 |
| `codigo/operational_agenda.py` | 13 |

Os números incluem imports dentro de funções e condicionais; não são contagens de execução, nem prova de ciclo carregado simultaneamente. Testes e terceiros são separados da medida de dependência do runtime.

## CSS: ordem e sobreposição

A ordem é a declarada em `static/index.html`. O navegador ainda considera media queries, container queries, especificidade, herança e `!important`; uma folha posterior não vence todas as regras anteriores automaticamente.

| Ordem | Folha | Media no link | Ocorrências de seletores |
|---:|---|---|---:|
| 1 | `style.css` | `all` | 2120 |
| 2 | `plant.css` | `all` | 436 |
| 3 | `operation.css` | `all` | 671 |
| 4 | `completed.css` | `all` | 67 |
| 5 | `numeric-standard.css` | `all` | 121 |
| 6 | `refinement.css` | `all` | 230 |
| 7 | `executive.css` | `all` | 268 |
| 8 | `office-digital.css` | `all` | 172 |
| 9 | `performance.css` | `all` | 39 |
| 10 | `routine.css` | `all` | 541 |
| 11 | `interface.css` | `all` | 234 |
| 12 | `access.css` | `all` | 18 |
| 13 | `components.css` | `all` | 665 |
| 14 | `responsive.css` | `all` | 96 |
| 15 | `design-system.css` | `all` | 436 |
| 16 | `reliability-stories.css` | `all` | 42 |
| 17 | `print.css` | `print` | 87 |

Nas folhas carregadas pelo índice foram encontrados **5095 seletores exatos distintos**; **131 aparecem em mais de uma folha**; **80 possuem alguma propriedade comum com valor literal diferente**. O JSON conserva arquivo, linha, contexto e propriedades. A folha `mobile-check.css` pertence ao diagnóstico independente e não entra nessa cascata.

| Seletor exato | Número de folhas | Propriedades comuns com valores diferentes |
|---|---:|---|
| `.week-entry` | 4 | color, min-height |
| `:root` | 4 | font-variant-numeric |
| `.stay-ticket footer` | 3 | gap, padding-top |
| `.tv-mode .top` | 3 | flex-wrap, position |
| `dialog` | 3 | border-radius |
| `.agenda-bar` | 3 | nenhuma |
| `.queue-ticket` | 3 | nenhuma |
| `.rel-heat` | 3 | nenhuma |
| `.weekly-fleet-card` | 3 | nenhuma |
| `.office-3d-signs .office-fleet-plate` | 2 | gap, max-width, padding, text-align, white-space |
| `#shell.tv-mode .tv-exec-groups .exec-groups` | 2 | align-content, gap, grid-auto-rows, grid-template-columns |
| `.compact-queue-grid .ticket-name small` | 2 | overflow, text-overflow, white-space |

**Interpretação:** há risco de manutenção por múltiplas camadas e repetição, especialmente ao padronizar botões, diálogos, responsividade e impressão. Não foi demonstrado defeito visual por esse levantamento. Regras para mídia/TV/densidade/print podem ser intencionais; unificação ou remoção exige verificação visual e funcional específica. O scanner não procura seletores diferentes que atinjam o mesmo elemento e não calcula o estilo final.

## Comparação estrutural com o original

Na base comparável: **57 arquivos adicionados**, **103 alterados**, **0 removidos**, **638 idênticos** por SHA-256. Entre fontes Python/JS/CSS/HTML/Go/CMD/PowerShell: 38 adicionadas, 95 alteradas e 0 removidas. Lista nominal completa no JSON.

Registro HTTP: **0 pares método/caminho adicionados** e **0 removidos**. Preservar caminhos ou nomes de arquivo não comprova equivalência de comportamento; essas evidências são de continuidade estrutural. Regressões e mudanças contratuais devem ser lidas nos relatórios de teste e na auditoria funcional.

| Família funcional | Situação estrutural dos arquivos representativos |
|---|---|
| Turnos centralizados e calendário de pessoas | `shift_catalog.py`: adicionado; `shift-catalog-ui.js`: adicionado; `workhours.py`: idêntico; `motor.py`: idêntico; `operational_calendar.py`: adicionado |
| Curva S financeira, custos e desvios | `financial-model.js`: adicionado; `costs.js`: alterado; `physical-chart.js`: alterado; `costs.py`: alterado; `financial_sources.py`: adicionado |
| Confiabilidade, grupos e metas | `reliability.py`: alterado; `reliability.js`: alterado; `reliability-context.js`: adicionado; `reliability-stories.css`: idêntico |
| Pausa, presença, saída física e entrada confirmada | `reform_physical.py`: adicionado; `agenda_lifecycle.py`: alterado; `physical_registry.py`: alterado; `physical_occupancy.py`: alterado; `routine_presence.py`: adicionado; `routine_lifecycle.py`: alterado; `physical-actions.js`: adicionado |
| Dependências, paralelismo e capacidade | `precedence_exception.py`: idêntico; `operational_dependencies.py`: alterado; `executor_exclusivity.py`: alterado; `app.js`: alterado; `routine-dependencies.js`: adicionado |
| UI, navegação e padronização | `app.js`: alterado; `design-system.css`: alterado; `page-registry.js`: adicionado; `maintenance-dialog.js`: alterado |
| API, permissões, transações e cache | `app.py`: alterado; `access.py`: alterado; `storage.py`: alterado; `http_transport.py`: alterado; `state_read_cache.py`: adicionado; `state_delta.py`: idêntico; `operational_state.py`: idêntico |
| Instalação Windows, backup e recuperação | `corporate_server.py`: alterado; `backup_engine.py`: alterado; `backup_worker.py`: adicionado; `recovery_check.py`: alterado; `project_migration.py`: alterado; `main.go`: idêntico |

Essa comparação localiza as áreas preservadas e alteradas; não repete o parecer funcional da auditoria. Não houve proposta automática de excluir módulos, páginas, testes ou bibliotecas.

## Limites e uso do mapa

O inventário cobre arquivos elegíveis, não o comportamento de toda entrada possível. Imports dinâmicos não literais, carregamento por `sys.path`, dados produzidos em execução e dependências de plataforma exigem contexto; a análise registra o que consegue resolver e não transforma ausência no ambiente de auditoria em bug do produto. Artefatos de validação históricos são documentos, não evidência de execução nesta rodada.

Use este mapa para escolher extrações pequenas de `app.py`/`static/app.js`, localizar consumidores de um módulo e identificar folhas CSS a conferir em conjunto. Preserve os contratos de autorização, concorrência, transação e separação entre plano, execução, reserva e presença física. Reavalie os números executando o script após qualquer alteração na árvore.
