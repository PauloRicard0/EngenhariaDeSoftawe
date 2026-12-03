# PCM 12.2.0 — Agenda operacional simplificada

## Regras
- Baseline é referência imutável. A agenda consulta suas atividades, sequência e durações, mas as reservas operacionais são independentes. Apontamentos reais não são reescritos.
- O saldo é projetado pelo percentual físico restante, nos horários úteis, preservando os recursos ativos. A projeção é calculada na consulta ao servidor; não é um processo autônomo em segundo plano.
- Reservas futuras de reforma afetadas são revalidadas e deslocadas quando há solução válida. Reservas fixadas permanecem protegidas; conflitos sem solução são sinalizados. A busca tem horizonte de 30 dias. Ordens futuras de rotina não são automaticamente deslocadas: precisam de revisão manual em caso de conflito.
- Ocupação física e produtiva são separadas. Impedimentos totais podem liberar técnicos sem liberar o box. A saída física exige registro. A fila não transforma equipamentos não agendados do plano em reservas operacionais fictícias.
- A agenda usa a grade semanal do cronograma aprovado e mantém inclusão de reforma, corretiva e preventiva, filtros e remanejamento dos serviços elegíveis. A fila retorna à Oficina 3D e mantém as visões existentes de TV e Curva S.
- A ativação inicial da agenda independente continua explícita para proteger instalações legadas; não é necessário repetir a ativação após salvá-la.

## Verificação realizada
- 57 execuções de testes unitários direcionados (incluindo casos importados): agenda operacional, saldo dinâmico, otimização, fundação operacional e manutenção de rotina.
- Verificação de sintaxe JavaScript e cenários Node de fila/TV, agenda e oficina.
- A suíte completa não foi homologada neste ambiente (dependências de teste ausentes, incluindo freezegun e ruff). Não há base operacional real no pacote. Os executáveis Windows existentes foram preservados sem recompilação ou teste no Windows.

## Homologação em cópia isolada
1. Faça backup pelo PCM e mantenha a instalação V12.1.1 intacta. Extraia o ZIP em pasta separada, usando apenas cópia de teste da base, nunca a base produtiva compartilhada.
2. Compare a baseline antes e depois. Se necessário, ative a agenda independente e inclua as frotas que serão efetivamente executadas.
3. Agende uma reforma, inicie-a, registre avanço parcial e simule/observe a passagem da janela reservada. Verifique saldo, equipe, próximas reservas afetadas e histórico.
4. Verifique impedimentos, saída física, conclusão antecipada, corretivas e preventivas. Confirme todos os boxes, inclusive vazios, na Oficina 3D e no Modo TV.
5. Teste os lançadores e a navegação no Windows, em sua rede. Só substitua a versão produtiva depois de homologar todos os fluxos com a base de teste. Para voltar, mantenha a instalação e backup anteriores.
