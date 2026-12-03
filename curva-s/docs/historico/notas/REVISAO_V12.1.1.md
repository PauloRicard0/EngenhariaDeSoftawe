# PCM Maity V12.1.1 — revisão crítica e correções

Base: V12.1.0 RC1 (esquema 15). Esta versão não altera dados nem o esquema; atualiza pela Central de atualizações.

## 1. Indicadores

| Problema | Causa | Correção | Prova |
|---|---|---|---|
| Resumo Geral: "Frotas com atraso 0"; Operação: "Frotas atrasadas 14" (mesma base) | `rows.filter(overdue)`: `.filter` passa o índice como 2º argumento e `overdue(r, cut)` comparava datas com 0, 1, 2… | `cutDay()` normaliza a data de corte em `overdue`, `done` e `realInFuture`; chamadas explícitas `row=>overdue(row)`; nome único "Frotas atrasadas" | `tests/check_metrics.mjs` recusa callbacks diretos dessas funções |
| Mesmo conceito com nomes e explicações diferentes por tela | Textos soltos em cada cartão | `INDICATORS` (static/workspace.js) é a fonte única; `indicatorHint()` põe método e fonte no `title` de cada cartão | `tests/check_metrics.mjs` |

## 2. Testes e release

- Falhavam na 12.1.0: `test_consolidation`, `test_v105_safety`, `test_network_portability`, `test_update_center` (esperavam esquema 12–14), `test_scope` (a resposta passou a listar boxes planejados; **não** havia vazamento de escopo), `test_replan` (nova exigência de `confirm_resource_review`; o teste agora prova a recusa e a confirmação), `test_onedrive_support` (conflito de réplica virou `OSError`; volta a ser `ValueError`), ruff (23 avisos em testes) e 4 verificações Node com dublês desatualizados.
- Resultado: 120 de 120 verificações (static, python, node) aprovadas.
- `release_fingerprint.py`: o relatório de `tests/run_all.py --report` grava `Código: <hash>`; `tools/empacotar_release.py` recusa o pacote se o hash não for o do código atual, se faltar alguma etapa (static, python, node) ou se houver falha.

## 3. Entrega de arquivos estáticos

`static_delivery.py` calcula a versão de build (hash de `static/`) e reescreve, em `.html/.js/.css`, toda referência a outro arquivo de `static/` para `/arquivo?v=<build>`. Pedidos com a build atual recebem `Cache-Control: public, max-age=31536000, immutable`; os demais, `no-cache`. Imports relativos (`'./util.js'`) também são normalizados para a mesma URL absoluta e versionada: o navegador identifica módulos ES pela URL, e duas grafias do mesmo arquivo criariam duas instâncias com estado separado (`tests/test_static_delivery.py` confere todos os imports servidos). O diagnóstico de rede compara com essa mesma representação. Não escreva `?v=` à mão. Medido no navegador: na segunda visita, todos os `.js` e `.css` vêm do cache, sem pedido ao servidor; só a página e os ícones da oficina (caminho montado em tempo de execução) são revalidados.

## 4. Interface

- Cabeçalho de página com uma linha de título e uma de contexto; a sincronização ("Atualiza em 0:25 · 19:40", frase completa na dica) fica no próprio cabeçalho; imprimir virou botão de ícone.
- Oficina 3D: Fila, Ocupação, Avanço e Impedimentos à vista; demais camadas em "Mais camadas"; vistas e predefinições na mesma faixa da câmera; "Vista de cima" removido (duplicava "Superior"); "Limpar seleção" só aparece com seleção.
- "Excluir todo o planejamento" em "Zona de perigo", recolhida, no fim da página.
- Agenda independente desativada: aviso de uma linha; ativação recolhida com a explicação.
- Celular: topo com menu, marca, busca e perfil; preferências, tema e Modo TV no menu lateral.
- Plurais corrigidos ("1 impedimento ativo", "no box com fila alta", "1 sugerida").

## 5. Arquitetura

- `render()` só recria menu e cabeçalho quando o HTML deles muda; a atualização automática troca apenas `#content`.
- CSS: 54 larguras de `@media` → 7 faixas (380, 480, 700, 980, 1180, 1380, 1590), arredondando para cima; varredura de 13 páginas × 16 larguras sem estouro horizontal, como na versão anterior. Tema escuro definido uma vez (antes: `style.css` e de novo em `operation.css`). Cores de status por `var(--st-*)`.
- `app.py`: `write_record` despacha por `WRITE_ROUTES` para uma função por rota (`_write_actual`, `_write_config`…), dentro da mesma transação.
- SQLite: índices `location(fleet,id)`, `session(name)`, `finance(activity)`, `cost_line(code,os)`, `cost_line(batch)` e índice parcial para saídas de box adiadas (consulta a cada 30 s). São criados em toda abertura, sem migração (`tests/test_storage_indexes.py` confere o plano de consulta).

## 6. Suíte de navegador (encontrada quebrada, reparada)

Na V12.1.0 original, **20 das 22 verificações Node com navegador falhavam** e as 13 em Python nem rodavam (exigiam Playwright para Python e um Chrome em `/usr/bin/chromium`). Nesta versão todas foram revisadas uma a uma contra a interface atual. O critério foi: quando o teste esperava algo que a interface mudou de propósito (menus, títulos, quadro compacto, ficha da frota no lugar da lista), o teste foi atualizado mantendo a intenção; quando a falha apontava um defeito, o produto foi corrigido.

**Resultado: 35 de 35 verificações aprovadas** (22 Node com puppeteer e 13 Python com Playwright, que nunca tinham rodado), em 7,7 min, com `CHROME_PATH=/opt/pw-browsers/chromium` em Linux. Limite do ambiente de teste: o contêiner não tem IPv4 privado de rede local, então `check_tv_preferences_browser` rodou com `PCM_BROWSER_LOCAL_ONLY=1` (mesmo roteiro em 127.0.0.1, sem a parte `--lan-http`). Na homologação na rede da oficina, rode-o sem essa variável.

Como rodar (Linux; no Windows, aponte `CHROME_PATH` para o Chrome instalado):

```
npm install
pip install playwright        # só o pacote (mesma versão do Playwright do npm); não é preciso baixar navegador
CHROME_PATH=/caminho/do/chromium python tests/run_all.py --only browser
```

### Defeitos reais encontrados pela suíte e corrigidos no produto

| Defeito | Correção |
|---|---|
| A aba "Cronograma detalhado da reforma" nunca abria: a página Semana reescrevia o endereço de volta para a Agenda | `WEEK_AREAS` preserva as abas da Semana no endereço |
| Com a agenda independente desativada, o slide "Cronograma da semana" da TV ficava vazio, embora o plano tivesse atividades | A TV mostra a semana do plano aprovado, com o subtítulo "Plano aprovado (agenda independente desativada)" |
| Na TV (somente leitura), botões de gravação apareciam nos cartões de etapa e não faziam nada | Ocultos no modo TV (Apontar avanço, Editar registro, Nova data prometida, Iniciar/Concluir, Cobrança) |
| Em tablet e celular a faixa de abas da página escondia abas fora da tela | A faixa quebra linha abaixo de 1180 px |
| Os controles do editor da planta ficavam encobertos pelo rodapé fixo ao receber foco | `scroll-margin-bottom` nos controles (WCAG 2.2, 2.4.11) |
| A atualização parcial podia manter nós antigos de `#content` e rodava também na TV | `#content` é substituído por um elemento novo; a TV continua com o redesenho próprio |
| Tema e preferências no menu lateral do celular não fechavam o menu | Fecham o menu ao abrir |
| **Oficina 3D com 535 chamadas de desenho (orçamento do projeto: 500)** | Peças clicáveis de cada máquina e técnico mescladas por material (`mergePickParts`), mantendo o clique e o destaque: **255 chamadas** |

### Infraestrutura de teste

- **Relógio fixo:** servidores de teste e páginas usam o mesmo instante (quinta-feira, 14:00 em São Paulo; `tests/support.py` e `tests/browser_clock.mjs`, conferidos por `check_browser_clock.mjs`). Antes, o resultado dependia da hora em que a suíte rodava (expediente, atrasos e filas mudavam). `PCM_QA_REAL_CLOCK=1` volta ao relógio real.
- **Executor sem travar:** a saída de cada verificação vai para arquivo e o grupo de processos é encerrado ao final; antes, um servidor de teste órfão segurava o pipe e o `run_all.py` esperava para sempre.
- Verificações Python aceitam `CHROME_PATH` (antes, `/usr/bin/chromium` fixo em parte delas).
- Corrida no login (digitar antes de o formulário montar) corrigida em todas as verificações.

### Fila duplicada no quadro de boxes (removida)

O cartão do box aberto mostrava a fila duas vezes: na coluna da fila e no painel do box embutido ("Fila de entrada"), com dois botões Entrar iguais para a mesma frota. O painel embutido agora mostra só a ocupação e as frotas no box; a fila fica apenas na coluna do cartão. Quando o box escolhido não tem cartão no quadro (por exemplo, escondido pelo filtro "Só boxes com fila ou pendência"), o painel isolado continua mostrando a fila, porque ela não aparece em outro lugar. `check_box_queue` e `check_frotas_boxes` conferem que a fila aparece uma vez só.

## 7. Não feito nesta versão (próximos passos, por ordem de retorno)

1. **Dividir `static/app.js` (9 mil linhas) por página.** Com o cache imutável, o ganho de carga é pequeno (204 KB gzip, baixados uma vez por versão); o ganho é de manutenção. O caminho seguro: extrair primeiro as páginas com pouco estado compartilhado (Histórico, Desempenho, Segurança, Custos) para módulos com `import()` sob demanda, recebendo um objeto de contexto explícito, uma página por versão, com a suíte de navegador a cada passo.
2. **Dados por página e envio de mudanças (SSE).** Hoje cada cliente recebe o estado completo (~240 KB com 15 frotas de demonstração) a cada ciclo; o ETag evita retransmitir quando nada muda.
3. **Campos do JSON em colunas.** `activity`, `actual` e `finance` guardam o registro em `data TEXT`; o código carrega tudo para o Python. Colunas reais só trazem ganho junto com consultas por página (item 2).
4. **Paleta:** ainda há ~150 cores fixas e 72 `!important` em camadas de CSS (`refinement.css`, `numeric-standard.css`, `responsive.css`); consolidar exige revisão visual com a equipe.
5. **Tela inicial do encarregado no celular** ("Minhas frotas → apontar"), a validar com quem aponta em campo.
6. Homologação em Windows/IIS e com usuários reais continua obrigatória.
