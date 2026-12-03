# Aceite da fila operacional — V16.3.5

Revisão de **2 de dezembro de 2026**. Versão comercial **0.8.5**, esquema SQLite **21**, candidata de homologação.

Este roteiro complementa a [matriz operacional da V16.3.4](ACEITE_OPERACIONAL_V16.3.4.md). A existência de um roteiro não significa que o ensaio foi executado. O resultado automatizado é registrado separadamente em [RESULTADOS_TESTES_V16.3.5.txt](resultados/RESULTADOS_TESTES_V16.3.5.txt).

## Preparação

Extraia a entrega completa em uma pasta nova. Abra `INICIAR_PCM_LOCAL.cmd` e indique um backup para criar uma cópia independente. Confira versão, caminho da base, horário e conta ativa. Mantenha o aplicativo e a base anteriores para retorno compatível. Não use a base de produção para estes ensaios.

Na cópia, prepare uma conta operacional com apontamento e escopo de uma frota, uma conta de consulta, uma TV pareada e outra conta operacional para testar concorrência. Use frotas com etapa de box sem reserva, reserva futura, reserva vencida, preparação sem box, dependência pendente, pausa no box e pausa fora do box. Tenha também um retorno antigo, anterior à criação da fila.

## Comportamentos cobertos por automação

| Cenário | Resultado exigido | Evidência entregue |
|---|---|---|
| Inclusão sem baseline/reserva | Demanda visível; não cria plano, reserva, presença ou alocação de pessoas. | HTTP e ciclo de vida da fila |
| Box cheio ou equipe ocupada | Inclusão aceita como espera; entrada continua sujeita aos recursos. | HTTP da fila e regressões de admissão |
| Dependência ou impedimento pendente | Cartão permanece na fila com causa de bloqueio. | HTTP, ciclo de vida e Node |
| Troca de destino | Uma espera de reforma no destino escolhido; relógio original preservado. | HTTP e Node |
| Retirada da fila | Preserva apontamento, posição, baseline e reserva; leituras não recriam a mesma espera. | HTTP e ciclo de vida |
| Nova inclusão depois de retirada | Novo episódio com novo horário e versão. | Ciclo de vida |
| Entrada física | Encerra espera sem gerar início produtivo. | HTTP |
| Início conjunto recusado | Conserva fila e posição, sem gravação parcial. | HTTP |
| Pausa e saída confirmada | Retorno registrado com horário próprio, ainda bloqueado se necessário. | HTTP e ciclo de vida |
| Resolver impedimento, entrar e retomar | Mantém o início da espera até entrar; preserva avanço e baseline. | HTTP |
| Outra etapa elegível na mesma frota | Retorno pausado selecionado continua prevalecendo. | HTTP e ciclo de vida |
| Preparação concluída agora | Gera a próxima espera, sem início automático ou reserva. | Ciclo de vida |
| Correção histórica ou registro futuro | Não gera uma próxima demanda corrente por efeito colateral. | Ciclo de vida |
| Suspender e reativar | Retira da fila ativa e restaura somente a espera suspensa, preservando sua origem. | Ciclo de vida |
| Retorno legado e presença inferida | Mantém a demanda ou a conferência existente, sem gravar uma espera retroativa. | HTTP, ciclo de vida e Node |
| Reenvio idêntico | Mesma resposta e mesma espera; sem duplicação ou reinício de relógio. | HTTP e Node |
| Confirmações concorrentes | Uma confirmação vence; a outra recebe conflito e exige reabrir. | HTTP e Node |
| Consulta, TV e frota fora do escopo | Escrita recusada; projeção respeita o escopo. | HTTP |
| Alteração da fila | Próxima leitura reflete a alteração sem mudar a revisão da programação. | HTTP e migração/cache |
| Arquivamento/reset de catálogo | Encerra a espera afetada e conserva histórico; restauração não reabre o episódio. | Catálogo da fila |
| Falha de arquivamento | Rollback também preserva a fila anterior. | Catálogo da fila |
| Migração 20 → 21 | Mantém tabelas anteriores, cria fila vazia e snapshot; leitor antigo recusa esquema novo. | Migração da fila |
| Recuperação de backup | Conserva fila e recibos; alteração injetada é detectada. | Migração/recuperação da fila |

Os nomes dos arquivos e os totais efetivamente executados constam no relatório canônico. Uma aprovação por Node não comprova o layout renderizado em um navegador.

## Jornada visual a executar na oficina

1. Em **Frotas**, abra uma reforma fora do box e use **Colocar na fila**. Confira etapa, destino, observação opcional e consequência da confirmação. Repita sem reserva semanal.
2. Abra a **Oficina/Fluxo por box** e a TV. Confira a mesma frota, a etapa escolhida, a origem da espera, o motivo atual e as contagens. Use rótulos longos e vários cartões.
3. Altere o destino para outro box compatível. A demanda deve aparecer no novo destino sem duplicar a reforma; o início da espera deve permanecer igual.
4. Mantenha uma predecessora ou um impedimento pendente. O cartão deve continuar visível em **Aguardando liberação**. Resolva a causa e confira a atualização das condições de entrada.
5. Confirme a entrada sem iniciar. A espera deve se encerrar e a presença deve ocupar o box. Inicie com a equipe real, registre progresso e pause permanecendo no box: a vaga deve continuar ocupada.
6. Confirme a saída física. Confira a nova espera de retorno. Resolva o impedimento mantendo a pausa, registre o retorno e retome. O avanço e a referência aprovada devem permanecer.
7. Em outra frota, use **Retirar da fila**, atualize a tela e abra outra sessão. A espera não deve reaparecer apenas por existir previsão. Confira que a programação e o serviço permanecem.
8. Inclua novamente, suspenda o atendimento e reative. Confira a retirada temporária da fila ativa e a preservação do instante original. O tempo é corrido, não HH produtiva.
9. Abra a mesma espera em duas sessões. Confirme uma alteração em cada: a segunda deve pedir nova conferência. Em falha de rede, repetir o mesmo comando não deve duplicar o registro.
10. Confira um retorno anterior à migração. Se o início não for conhecido, a interface deve dizer isso; não deve usar uma previsão futura como hora real da espera.

### Interface e acessibilidade

Teste Chrome/Edge desktop, largura de celular e toque, temas claro/escuro, densidades existentes e TV na resolução efetivamente usada. Verifique foco por teclado, rótulos de campos, mensagens de erro, carregamento, botões desabilitados durante envio, rolagem do diálogo e retorno do foco. Confirme que botões e textos não se sobrepõem e que um destino indisponível continua identificado com ação de revisão.

Na TV, mantenha um ciclo representativo da rotina e confira atualização, paginação, legibilidade e memória. Os comandos de alteração não devem aparecer na sessão pareada. A Oficina 3D e os demais painéis também precisam da verificação prolongada prevista na matriz geral.

## Registro do aceite externo

| Ensaio | Situação nesta entrega | Responsável / data / evidência |
|---|---|---|
| Jornada visual no Chrome/Edge | Não executada neste ambiente | |
| Celular, toque, teclado, temas e densidades | Não executado neste ambiente | |
| TV/3D em uso prolongado | Não executado neste ambiente | |
| Perfis e escopo na cópia corporativa | Não executado com a base corporativa | |
| Relógio e sequência de frotas reais | Não conciliado com a oficina | |
| Windows: iniciar, parar, reiniciar e recuperar | Não executado nativamente neste ambiente | |
| Atualização oficial assinada | Fora do pacote de homologação; seguir processo de produção | |

Os executáveis Windows originais permanecem no pacote e são comparados por SHA-256. A conferência do ZIP, dos manifestos e da revisão do código verifica a integridade da entrega; não substitui as linhas de aceite externo acima.
