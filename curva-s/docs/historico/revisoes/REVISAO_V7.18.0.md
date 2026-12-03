# V7.18.0 — Refatoração, desempenho e revisão técnica

Base: V7.17.1. Objetivo: reduzir custo de leituras e cálculos sem modificar o algoritmo de alocação, o peso físico das etapas ou a ordem operacional aprovada. Nenhum banco real da Maity foi fornecido. Os testes usam bases temporárias e dados sintéticos.

## Alterações

- `freshness.py`: cálculo de horas úteis por semanas completas, dias de borda e feriados, com os mesmos turnos e limite de observação anteriores. 300 casos aleatórios comparados à implementação diária de referência.
- `box_release.py`, `box_time.py`, `app.py`: uma única construção das visitas planejadas e uma única fila por leitura de estado; os demais cálculos reutilizam esses dados no mesmo snapshot. Não há cache compartilhado de dados operacionais.
- `storage.py`, `audit.py`: índices `(fleet,id)` e `(entity,record_key,id)`, seleção de último movimento por frota no SQLite, consulta de histórico de avanço restrita às atividades selecionadas, em lotes parametrizados de 500. Preservação da ordem dos registros por atividade. Migração de esquema 9 para 10 cria índices; não exclui nem transforma registros de negócio.
- `execution_log.py`: reutilização do contexto de escalas e ausências ao resumir sessões de executantes numa leitura. Não muda a atribuição de horas ou a baseline.
- `static_delivery.py`: cache limitado (128 entradas) apenas para arquivos públicos, invalidado por tamanho/data de alteração; gzip negociado, ETag por representação, Vary e revalidação. Não comprime nem armazena respostas autenticadas nesse cache.
- `static/refinement.css`: ajustes de largura, alinhamento e quebra de texto, ícones proporcionais, números tabulares, cards da fila e permanência adaptados à largura disponível, controles de overflow. A folha é carregada após as existentes, para preservar os temas. O ajuste não reescreve todos os componentes CSS/JS legados.

## Medições locais (não são benchmark da oficina)

1. 1.000 intervalos longos (aproximadamente um ano), mesmo resultado agregado (2.091.850 h): referência diária 1,0679 s; rotina nova 0,0125 s. O resultado depende do intervalo e hardware; não representa redução de tempo do planejamento completo.
2. Tamanho bruto → gzip: app.js 563.794 → 171.105 bytes; three.js 1.272.972 → 263.040; style.css 154.342 → 32.454; operation.css 47.983 → 10.161. Valores da medição durante a revisão, podem diferir marginalmente dos arquivos finais.
3. HTTP de teste: conteúdo gzip decodificável, ETag retorna 304, sessão não autenticada retorna 401.
4. Chromium isolado: 17 cartões fictícios, 1920×1080, 1366×768, 1024×768; nenhum cartão atravessou limite de página e sem overflow horizontal. Não prova que todas as telas, a planta WebGL e a TV com dados reais estejam corretas.

## Riscos e prioridades de evolução

| Prioridade | Risco verificado no código / limitação | Próxima ação |
|---|---|---|
| Alta | Um técnico pode ter sessões simultâneas em atividades distintas; a soma global de HH pode duplicar esforço. Não há validação transversal de exclusividade de sessões no salvamento. | Alerta/validação de conflitos com tratamento de apoio, antes de bloquear registros de produção. |
| Alta | Horários de impedimentos e trocas são prospectivos, baseados no salvamento; registros offline/retroativos podem não coincidir com o acontecimento real. | Editor de intervalos com justificativa, auditoria e validação de sobreposição. |
| Alta | Escalas e ausências são consultadas conforme o cadastro vigente; mudar uma escala pode mudar cálculos históricos. | Versionar calendários e escalas aplicáveis ao evento; separar legado e medido. |
| Alta | Horas de atividade com rastreamento incompleto são estimativas; não são evidência de tempo produtivo medido. | Manter cobertura explícita; validar índices de produtividade com RH/PCM. |
| Alta | O motor de planejamento não foi reescrito. Uma otimização de algoritmo sem comparação das alocações pode alterar prioridades, continuidade, duplas e datas. | Perfil de execução com base representativa anonimizada; comparação de resultados e tempo antes/depois. |
| Média | `app.py` e `static/app.js` concentram muitas funções; várias telas dependem de um estado global extenso. | Extrair módulos por domínio em etapas, depois de ampliar cobertura E2E. |
| Média | O histórico de sessões/impedimentos fica no JSON de cada apontamento e aumenta com o uso. | Avaliar tabelas de eventos com migração reversível e retenção de auditoria. |
| Média | Atualização periódica reconstrói partes da interface e da planta 3D; tempo dinâmico pode invalidar a resposta mesmo sem alteração manual. | Medir frame rate e memória em TV real; atualizar somente os componentes alterados. |
| Média | A ordem de espera não é uma trava absoluta de admissão. | Definir exceções justificadas antes de impor FIFO obrigatório. |
| Média | SQLite tem um escritor por vez. | Manter o banco em disco local do servidor com WAL; testar concorrência e backup/restauração. |

## Implantação e rollback

1. Encerrar o servidor antigo, gerar cópia consistente do banco pelo mecanismo de backup da aplicação e guardar o ZIP anterior.
2. Testar a nova versão em uma cópia isolada da base, nunca no banco principal de imediato.
3. Preservar a pasta de dados; executar a aplicação nova, conferir login, aprovação vigente, quantidade de atividades, movimentações, impedimentos e percentuais.
4. Conferir Modo TV, resolução e atualização pausada, e o editor de atividades com técnicos reais.
5. Se precisar retornar à versão anterior, restaurar o backup anterior à migração, em vez de abrir o banco de esquema 10 com código antigo.

## Como repetir os testes

Na raiz `curva-s`, com Python, pytest e Node instalados:

```sh
python -m pytest -q
python -m pytest -q tests/test_refactor_718.py
node --experimental-default-type=module tests/check_visible_queue.mjs
node --experimental-default-type=module tests/check_box_permanence.mjs
```

Para geometria isolada (opcional, Playwright e Chromium): `python tests/qa_tv_geometry.py CAMINHO_CHROMIUM`.
Para teste de navegador conectado: iniciar `python tests/qa_demo_server.py 21718` e em outro processo executar `python tests/qa_refactor_browser.py http://127.0.0.1:21718 CAMINHO_CHROMIUM`. A execução conectada foi bloqueada no ambiente desta revisão por ERR_BLOCKED_BY_ADMINISTRATOR; não é aprovação visual completa.
