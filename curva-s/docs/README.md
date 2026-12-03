# Documentação do projeto

**Entrega atual: V16.4.0 / comercial 0.9.0 / esquema 22. Testes não executados, por solicitação do usuário.**

## Para ler primeiro

| Documento | Para quê |
|---|---|
| [`V16.4.0-ENTREGA-FINAL.md`](V16.4.0-ENTREGA-FINAL.md) | Escopo implementado, conceitos dos indicadores, migração 22 e limites da entrega sem testes |
| [`ATUALIZACAO_PCM_SERVER_V16.4.0.html`](ATUALIZACAO_PCM_SERVER_V16.4.0.html) | Atualização pelo novo PCM_Server.exe, backup, migração em cópia e recuperação |
| [`ATUALIZACAO_PCM_SERVER_V16.4.0.md`](ATUALIZACAO_PCM_SERVER_V16.4.0.md) | Fonte em Markdown do manual de atualização |
| [`V16.3.5-FILA-OPERACIONAL.md`](V16.3.5-FILA-OPERACIONAL.md) | Histórico 16.3.5: fila independente, inclusão/retirada, retorno e migração 21 |
| [`ACEITE_FILA_V16.3.5.md`](ACEITE_FILA_V16.3.5.md) | Evidências e roteiro históricos da 16.3.5; não validam a 16.4.0 |
| [`auditoria-v1632/AUDITORIA_E_PLANO.md`](auditoria-v1632/AUDITORIA_E_PLANO.md) | Diagnóstico crítico, sugestões de remoção pendentes, design system e plano de ação original da 16.3.2 |
| [`auditoria-v1632/MAPA_ARQUITETURA.md`](auditoria-v1632/MAPA_ARQUITETURA.md) | Árvore, famílias, módulos e dependências auditados |
| [`V16.3.2-FLUXO-FISICO.md`](V16.3.2-FLUXO-FISICO.md) | Entrada, pausa, saída, paralelismo e roteiro de aceite |
| [`MANUAL_GERAL_PCM.html`](../MANUAL_GERAL_PCM.html) | Manual de instalação, operação, segurança, atualização e IIS (na raiz: o instalador o abre) |
| [`CHANGELOG.md`](../CHANGELOG.md) | O que mudou em cada versão, com caminho para as notas originais |
| [`TESTES.md`](TESTES.md) | Como rodar os testes, o relógio fixo, `--at`, e o estado das verificações de navegador |
| [`RELEASE.md`](RELEASE.md) | Como fechar uma versão: número, changelog, resultados, executáveis e ZIP |
| [`../iis/GUIA_IIS.md`](../iis/GUIA_IIS.md) | Piloto atrás do IIS |
| `../LEIA-ME-HOMOLOGACAO.txt`, `../LEIA-ME-PCM-PARAR.txt` | Acompanham `Iniciar_Homologacao_PCM.exe` e `PCM_Parar.exe` |

## Resultados dos testes de cada versão

`resultados/RESULTADOS_TESTES_V<versão>.txt` — um arquivo para cada versão que o teve, de 7.18.0 em diante (algumas versões
intermediárias não geraram um). Esses relatórios pertencem às versões nomeadas.

A 16.4.0 não possui relatório de testes aprovados: a execução foi dispensada pelo usuário. O empacotador tradicional `tools/empacotar_release.py` conserva suas exigências para releases validadas; elas não foram alteradas para simular aprovação nesta entrega.

Os arquivos históricos presentes foram preservados para rastreabilidade. Não interprete um resultado de versão anterior como evidência de funcionamento da entrega atual.

## Histórico

As notas versionadas de V10 a V12 estão em [historico/notas](historico/notas/).

`historico/` guarda o que foi escrito para versões anteriores, sem alteração de conteúdo (só o `README_ate_V8.0.2.md` ganhou um aviso
no topo):

| Pasta ou arquivo | Conteúdo |
|---|---|
| `historico/README_ate_V8.0.2.md` | o README do projeto até a V8.0.7, com notas por assunto e por versão (98 KB) |
| `historico/revisoes/` | `REVISAO_V7.15.1` a `REVISAO_V7.21.3` e `REVISAO_CONSOLIDADA` |
| `historico/servidor_corporativo/` | `CORPORATE_SERVER_V7.23.0` a `V7.23.4` |
| `historico/SEGURANCA_E_MONITORAMENTO_V7.22.0.md` | notas da V7.22.0: desempenho e segurança |
| `historico/MANUAL_PCM_V7.23.5.*` | manual de implantação anterior, substituído pelo Manual geral |
| `historico/LEIA-ME-CORRECAO.txt` | nota da correção de inicialização da V7.23.2 |

## Onde foi parar cada arquivo (V8.0.7 → V8.0.8)

| Estava na raiz | Está agora |
|---|---|
| `README.md` | `docs/historico/README_ate_V8.0.2.md` (o novo `README.md` é curto e aponta para os documentos) |
| `RESULTADOS_TESTES_V*.txt` | `docs/resultados/` |
| `REVISAO_*.md` | `docs/historico/revisoes/` |
| `CORPORATE_SERVER_V*.md` | `docs/historico/servidor_corporativo/` |
| `SEGURANCA_E_MONITORAMENTO_V7.22.0.md`, `MANUAL_PCM_V7.23.5.*`, `LEIA-ME-CORRECAO.txt` | `docs/historico/` |
| `MANUAL_GERAL_PCM.*`, `LEIA-ME-HOMOLOGACAO.txt`, `LEIA-ME-PCM-PARAR.txt`, `LICENSE-three.txt` | continuam na raiz |
