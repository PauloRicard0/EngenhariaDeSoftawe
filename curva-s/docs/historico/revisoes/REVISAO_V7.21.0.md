# V7.21.0 — Oficina Digital

Base: V7.20.0. Revisão restrita ao frontend, sem mudanças no backend, baseline, geometria cadastrada (`oficina-planta.json`), permissões, movimentações ou esquema SQLite.

## Visual e interação
- Operação ao vivo (ortográfica quase horizontal), Isométrica e Superior, sobre a mesma geometria. A planta 2D permanece disponível. Presets, enquadramento, foco de box e navegação opcional pelos blocos (10 s) com respeito a pausa da TV, visibilidade e redução de movimento.
- Placas compactas: frota, percentual físico proveniente de `fleet-progress`, contagem de atividades separada, barra, impedimentos total/parcial e borda tracejada para entrada sugerida. Nomes fixos junto aos bonecos; o posicionamento busca evitar sobreposição. Em cenas muito densas ou com zoom que deixa a frota fora do quadro, algumas placas podem ficar ocultas: usar foco de box ou bloco.
- Inspeção lateral ao selecionar box ou frota, com ocupação confirmada/sugerida, fila, avanço geral, etapa atual/próxima, executantes, permanência em dias úteis, horas programadas e estimadas, motivo de impedimento e atalhos existentes. Oculta quando nada selecionado, preservando área da planta. Sem deslocamento automático ao fluxo.
- Camadas adicionais: impedimentos, equipes e demanda programada de sete dias corridos (exclui fila atual; não é previsão de capacidade). Mantidas fila, ocupação, avanço, permanência e atividades.
- Reboques/caminhões com reforços laterais, detalhes e sinalização; demarcações do piso discretas. Não é levantamento arquitetônico nem modelo em escala.
- Vista em tela cheia e fallback 2D quando cena 3D não disponível. O fullscreen do elemento pode ser encerrado na reconstrução periódica da página.

## Performance e limites
A alteração de seleção, câmera e percentual não recria a cena. A atualização geral do estado ainda reconstrói a página e a cena, reaproveitando a configuração da câmera. Não foi implementada a atualização incremental de meshes/técnicos quando muda o estado. Não há alegação de ganho de FPS medido. Não alteramos a estrutura física dos boxes nem incluímos novos espaços de manutenção. A prévia usa dados fictícios e Canvas 2D, não é uma imagem da base operacional.

## Validação
42 testes Python direcionados (planta/aparência, fluxo e permanência); 6 scripts JS existentes aprovados e 1 novo script aprovado. O script check_box_permanence.mjs apresenta a mesma falha de fixture na V7.20.0 (impedimentBadge ausente no contexto VM), não corrigida nesta revisão. Teste isolado real no Chromium (Canvas 2D) de 12 frotas e 12 técnicos em quatro resoluções: 24 identificações visíveis, sem colisões ou cortes de etiquetas; cliques, presets, barra, contagem, ícones de impedimento, posições sugeridas e descarte da cena. Sem homologação integrada do navegador com o servidor, WebGL real, regressão completa ou banco de produção. Testar em cópia do banco antes de publicar no IIS.
