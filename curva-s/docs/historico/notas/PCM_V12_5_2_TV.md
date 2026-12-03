# V12.5.2 — TV separada e conclusão por grupo

Base: V12.5.1 Hotfix Compatibilidade Boxes. Mudança exclusivamente visual e de rotação TV. O esquema SQLite 15 e as regras da baseline não mudaram.

## Alterações
- Fila por box e Permanência por box são itens independentes na playlist; não há mais eliminação automática de Permanência quando Fila está presente. Configurações explícitas de playlist são respeitadas. Para exibir as duas, marque ambas no layout ou no perfil TV.
- Uma tela em largura total por painel, com rolagem interna preservada durante atualização e avanço automático em listas longas. Os cartões são os mesmos renderizadores da Web; não se perde equipamento nem box sem fila.
- Conclusão por grupo: cartões responsivos, percentual de frotas finalizadas (não avanço físico ponderado), contagem finalizadas/total e contagens para finalizadas, em reforma e não iniciadas. A barra representa as três situações. Clique no nome do grupo na Web mantém o detalhamento existente.
- Os painéis da Web continuam separados no conteúdo da Oficina/Curva S. Não foram criadas novas rotas Web.

## Verificação
- Renderização real dos componentes com amostra de 120 frotas e 17 grupos; seis cenários de dimensão Chromium (1024x600 a 1920x1080), sem cortes e com um quadro para conclusão por grupo.
- Oito cenários Chromium para os painéis separados (dois temas e quatro resoluções); todos os cartões acessíveis sem paginação adicional.
- Testes de preferências TV, fila e permanência em Node; sintaxe JS; testes Python de configuração TV, versão e entrega estática.
- A validação usa componentes reais com dados de teste, não uma execução HTTP completa com o banco da oficina. Windows, IIS e homologação integral continuam pendentes. Esta revisão não resolve outras pendências arquiteturais da V12.5.1.
