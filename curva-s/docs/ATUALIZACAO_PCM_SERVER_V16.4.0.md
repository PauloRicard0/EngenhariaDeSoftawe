# Atualização do PCM MAITY pelo PCM SERVER

**Versão técnica 16.4.0 · versão comercial 0.9.0 · banco de dados: esquema 22**  
**Documento: 2 de dezembro de 2026**

Este manual descreve a atualização da instalação existente, especialmente da V16.3.5, com esquema 21, para a V16.4.0. O caminho desta entrega é **extrair o pacote em uma pasta nova e abrir o PCM_Server.exe dessa pasta para usar o Gerenciador de versões**. Na mudança de esquema, o PCM migra uma cópia e conserva o banco anterior.

**Condição da entrega:** testes funcionais, testes automatizados e execução no Windows não foram realizados nesta entrega, conforme solicitado. “Final” identifica o pacote entregue; não representa certificação de produção. As conferências internas de integridade, dependências e configuração do próprio PCM SERVER continuam ativas durante a atualização e a partida.

## 1. Arquivos que você deve receber

| Arquivo | Finalidade |
| --- | --- |
| `PCM_MAITY_V16.4.0_Final.zip` | Código completo. A pasta principal dentro do ZIP é `curva-s/`, que contém `PCM_Server.exe` e os arquivos necessários. |
| `PCM_MAITY_V16.4.0_Final.zip.sha256` | Valor SHA-256 do ZIP, para conferir a integridade do download. |
| `ATUALIZACAO_PCM_SERVER_V16.4.0.html` | Este manual para leitura no navegador ou impressão. |
| `ATUALIZACAO_PCM_SERVER_V16.4.0.md` | Versão em texto estruturado do manual. |

O ZIP é uma entrega de código. **Não substitua seu banco operacional por arquivos de exemplo e não copie um banco para dentro de `curva-s/`.** A instalação já configurada informa qual banco está em uso.

## 2. Qual opção do PCM SERVER utilizar

| Situação | Caminho correto |
| --- | --- |
| Instalação atual no esquema 21, atualização para esta V16.4.0 no esquema 22 e política local de assinatura não ativada | Abra o `PCM_Server.exe` da nova pasta. No **Gerenciador de versões**, escolha **Atualizar usando o banco operacional atual**. |
| Painel novo aberto sem o gerenciador aparecer automaticamente | Use **Manutenção → Gerenciar versões / migrar**. Confira se “Pacote aberto” é 16.4.0. |
| Recuperar o projeto a partir de um backup escolhido, em vez de continuar a base atual | Use **Atualizar a partir de outro backup selecionado** somente quando essa troca de origem for intencional. O backup pode ser mais antigo que a operação atual. |
| Pacote futuro assinado, com esquema igual ao da versão ativa | A **Central de atualizações**, aberta por **Manutenção → Atualizar por ZIP**, aceita esse fluxo, após conferir assinatura e esquema. |
| Política de assinatura já ativa nesta instalação | A ativação direta do pacote extraído é bloqueada. Encaminhe a entrega à TI para o procedimento de migração autorizado. |

### Assinatura e SHA-256 são coisas diferentes

O `.sha256` permite comparar os bytes recebidos com o ZIP entregue. **Não é assinatura digital nem autorização de instalação.** Esta entrega não inclui assinatura Ed25519 do responsável corporativo pelas versões.

A opção **Atualizar por ZIP** exige assinatura Ed25519 confiável e o mesmo esquema de banco. Por isso, não use esta opção com o ZIP sem assinatura nem para a passagem de esquema 21 para 22. Assinar o ZIP, por si só, também não libera uma migração de esquema nesse fluxo.

Se a instalação já tiver a política de assinatura ativa, o Gerenciador de versões também bloqueará a ativação direta. A mensagem menciona **“Política de assinatura ativa”**. O procedimento deve ser definido pela TI responsável pela instalação; este pacote não oferece uma rota alternativa de migração assinada. Preserve a chave pública e a política existente.

## 3. Preparação: registre a instalação que está funcionando

1. Entre no Windows com **a mesma conta que administra e executa o PCM atual**. A configuração padrão é por conta Windows; outra conta pode mostrar uma instalação vazia.
2. No PCM SERVER atual, abra **Visão geral → Conferir instalação em execução** ou **Manutenção → Detalhes e caminhos**. Anote a versão em execução, a pasta do código, o banco ativo, a URL, a porta, o modo de hospedagem e o destino dos backups. O botão **Copiar todos os detalhes** ajuda a guardar essas informações.
3. Combine uma janela de manutenção. Peça que os usuários terminem os registros em andamento. Confira os apontamentos pendentes de envio nos dispositivos antes da troca: a migração cria uma nova geração de banco e os envios da geração antiga precisarão de revisão.
4. Em **Dados e backups → Fazer backup agora**, aguarde a mensagem **“Cópia verificada”** e anote o arquivo. Se aparecer **“Cópia não confirmada”**, resolva a mensagem antes de prosseguir.
5. Clique **Parar** na barra do PCM SERVER e aguarde o encerramento e a cópia de segurança. Fechar apenas a janela não equivale a parar o supervisor. Se houver serviço externo, tarefa paralela ou outro processo que escreva no banco, a TI deve encerrá-lo na mesma janela.

O Gerenciador de versões também solicita a parada cooperativa e produz seu próprio backup antes de migrar. A cópia manual acima facilita identificar e guardar o ponto de retorno escolhido pelo responsável.

## 4. Extraia a versão nova em uma pasta permanente

1. Salve o ZIP e o `.zip.sha256` juntos. Abra o SHA em um editor de texto e compare-o com o hash calculado para o ZIP, usando uma ferramenta confiável. O valor está no arquivo fornecido; não use o hash de outro pacote com nome parecido.
2. Extraia **todo** o ZIP em uma pasta local nova e permanente. Exemplo de destino: `C:\PCM\versoes\16.4.0\`. Esse é apenas um exemplo; use a pasta autorizada na sua máquina.
3. Confirme que o executável ficou em um caminho semelhante a `C:\PCM\versoes\16.4.0\curva-s\PCM_Server.exe`, acompanhado de `corporate_server.py`, `version_manager.py`, `release.json`, `storage.py` e `static/`.
4. Mantenha a pasta da versão anterior. Não extraia por cima dela, não mova somente o `.exe` e não inicie o programa diretamente de dentro do ZIP.

O código deve permanecer no destino escolhido após a ativação. Evite pasta temporária, pendrive, compartilhamento de rede ou pasta sincronizada para o código ativo e para o banco operacional. OneDrive pode ser destino de cópias finalizadas quando já estiver configurado e autorizado.

### Conferência opcional do SHA no PowerShell

O comando abaixo é apenas uma instrução para o operador; não foi executado na preparação desta entrega. Substitua o caminho pelo local real do download. Ele só lê o ZIP.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Downloads\PCM_MAITY_V16.4.0_Final.zip'
```

Compare a coluna `Hash` com os 64 caracteres do `.zip.sha256`. Maiúsculas e minúsculas não alteram o valor hexadecimal. Se os valores divergirem, não use esse download.

## 5. Faça a troca pelo Gerenciador de versões

1. Abra **o `PCM_Server.exe` da nova pasta `curva-s`**, usando a mesma conta Windows da instalação atual.
2. No **Gerenciador de versões**, confira: **Pacote aberto: 16.4.0**, **Esquema necessário: 22**, a versão registrada/anterior e o caminho em **Banco atual**. O banco atual deve ser aquele anotado na preparação.
3. Se abrir o painel comum, use **Manutenção → Gerenciar versões / migrar**. Se “Pacote aberto” não for 16.4.0, feche esse painel e localize o executável novo. Não continue a partir de uma pasta antiga por engano.
4. Caso o IP, a porta ou o destino dos backups precise mudar, escolha **Configurar rede nesta atualização (IP, porta e backup)**. Se a rede continua igual e válida, mantenha a configuração atual. No modo IIS, mudanças de porta também precisam corresponder à configuração do proxy.
5. Clique **Atualizar usando o banco operacional atual**. Esta é a opção normal para conservar a operação mais recente. Não selecione um backup antigo apenas porque há um arquivo de backup disponível.
6. Leia **Confirmar troca**. Confirme quando a manutenção estiver autorizada e não houver outro processo gravando no banco. A confirmação informa que o supervisor anterior será encerrado, o banco será preservado e a nova versão ficará parada até você iniciar.
7. Aguarde as mensagens de encerramento, criação de backup e migração da cópia. Não feche a janela nem force o término do processo durante essa operação.
8. Na mensagem **Versão selecionada**, anote **Banco** e **Backup anterior**. O PCM informa: **“Servidor parado. Confira os dados e clique Iniciar no novo painel.”**

A opção **Cadastrar/atualizar inicialização após login para esta versão** é opcional. Marque-a apenas se essa inicialização fizer parte da operação da máquina. Ela não equivale a configurar um serviço de sistema para funcionar sem login. Se a tarefa não puder ser atualizada, o painel informa o problema sem desfazer a ativação já concluída.

## 6. O que acontece com os arquivos e os dados

| Item | Comportamento esperado na passagem 21 → 22 |
| --- | --- |
| Código anterior | Permanece na pasta anterior. Não é substituído pelo novo ZIP. |
| Banco anterior | Permanece no caminho original, sem receber a migração do esquema. |
| Backup de segurança da troca | Criado em uma pasta local de arquivamento da instalação. O caminho aparece no resultado. |
| Banco ativo novo | Uma cópia é migrada para o esquema 22 em uma pasta local própria. O caminho é registrado na configuração. |
| Configuração | O endereço do banco ativo passa a apontar para a cópia migrada. Rede, hospedagem, certificados e destinos existentes são preservados, salvo as alterações escolhidas no assistente. |
| Baselines, execução e histórico | A migração conserva os registros de negócio; a troca não apaga o projeto nem inicia um cadastro vazio. |
| Contas | As contas cadastradas são preservadas. Sessões de acesso e pareamentos são limpos na cópia independente. |
| Geração do banco | A cópia migrada recebe uma identidade própria. Isso impede aplicar automaticamente envios pendentes pertencentes à base anterior. |
| Servidor | Após a troca pelo Gerenciador de versões, permanece parado até o comando **Iniciar**. |

A base padrão da instalação costuma ser `%LOCALAPPDATA%\PCM-Maity\`. Nesse local ficam a configuração, o registro da versão ativa e as pastas de dados. Instalações com raiz autorizada diferente podem usar outro caminho; **os caminhos exibidos no seu painel prevalecem sobre os exemplos deste manual**.

Na instalação padrão, os arquivos gerados pela troca ficam sob:

| Conteúdo | Caminho relativo à raiz da instalação |
| --- | --- |
| Configuração ativa | `config\corporate.json` |
| Registro da versão ativa | `atualizacoes\ativa.json` |
| Banco migrado | `dados-versoes\versao-<identificador>\oficina.sqlite3` |
| Arquivo de segurança da troca | `instalacoes_arquivadas\versao-<identificador>\` |
| Backup anterior dentro desse arquivo | `banco-antes.sqlite3` |
| Configuração anterior dentro desse arquivo | `corporate-antes.json` |

O identificador é gerado pelo PCM. Não é necessário criar essas pastas nem editar os JSON manualmente.

## 7. Inicie a versão ativada

1. No painel novo, clique **Iniciar**. O próprio PCM confere banco, configuração, porta e certificado antes da partida.
2. Na janela **Confirmar banco operacional**, confira o caminho do **banco migrado**, não apenas o nome `oficina.sqlite3`, e confirme a origem correta.
3. Aguarde o estado de servidor iniciado. Em **Visão geral**, confira **VERSÃO EM EXECUÇÃO**; em **Detalhes e caminhos**, confira **Supervisor**, **Base ativa** e **Código em execução**. O supervisor deve indicar 16.4.0 e o código deve apontar para a pasta nova.
4. Clique **Abrir PCM**, entre novamente e atualize as páginas já abertas nos navegadores. Use uma recarga completa quando persistir a interface antiga. Preserve o armazenamento do navegador se houver registros pendentes.
5. Refaça o pareamento das TVs quando solicitado. No aplicativo, confira os envios pendentes vinculados à geração antiga antes de decidir como reconciliá-los; não os recrie em lote sem verificar se já chegaram ao banco.

**Não use `app.py` diretamente como atalho de partida em produção.** O PCM SERVER mantém o controle da versão ativa, da configuração, da parada e das cópias. Também não mantenha versões antigas e novas gravando simultaneamente em bancos diferentes como se fossem a mesma operação.

O nome do atalho ou da pasta não comprova qual versão está em execução. Um iniciador antigo pode redirecionar para a versão registrada. Use sempre os campos do supervisor e os caminhos completos como referência.

## 8. Ajustes operacionais após a atualização

Esses ajustes são escolhas de cadastro e método; a atualização não decide por você quais frotas têm cobertura completa ou quais usuários podem aprovar exceções.

| Área | O que revisar |
| --- | --- |
| Confiabilidade | Em **Importar O.S. e critérios**, confira **Cobertura confirmada de**, **Até (inclusive)** e **Frotas incluídas na cobertura**. Uma cobertura antiga sem a lista de frotas exige confirmação da população. **Preencher com as frotas ativas do cadastro** apenas auxilia o preenchimento: revise a lista antes de salvar. |
| Cobertura da fonte | Use **Reconfirmar esta cobertura com a importação atual** somente quando a fonte realmente contiver todas as paradas do intervalo. Novas frotas não herdam confirmação histórica automaticamente. |
| MTBF e MTTR | Revise categorias de falha, vínculos entre O.S. e o mesmo evento de falha, o período/coorte selecionado e as metas por grupo. O encerramento no PCM é conciliado com a fonte importada; não transforma automaticamente toda manutenção em falha. |
| Financeiro | Revise o escopo e a base de distribuição de novas referências orçamentárias. Custos sem orçamento comparável ficam identificados separadamente do desvio do escopo orçado. Referências existentes permanecem preservadas. |
| Curva S | O acompanhamento principal usa o escopo aprovado fixo. Acréscimos e visão operacional continuam disponíveis, com identificação própria. Mudanças de percentuais em relação à visão consolidada anterior devem ser interpretadas por essa diferença de escopo. |
| Jornadas e HH | Confira os turnos cadastrados e os vínculos dos colaboradores. Novas sessões guardam o calendário individual. Intervalos antigos sem jornada histórica comprovada aparecem como estimativa; a atualização não inventa esse histórico. |
| Permissões | Confira direitos efetivos, incluindo os herdados das permissões amplas antigas. Desmarcar uma autorização específica não revoga um direito ainda concedido por `approve` ou `plan`. Delegações novas continuam optativas. |
| Exceções técnicas | Novas autorizações têm validade padrão de 24 horas para iniciar, ajustável até 7 dias. Autorizações legadas ficam identificadas. O uso dentro do prazo continua registrado para a mesma execução. |
| Fila e atendimento | Programar não reativa silenciosamente um atendimento suspenso. Reativação, retirada da espera e saída física são ações diferentes. Confira o estado e a próxima ação exibidos para cada frota. |

## 9. Se a troca for interrompida

### Interrupção no Gerenciador de versões

Abra novamente o **PCM_Server.exe da pasta nova**. Se houver uma transação de troca pendente, o gerenciador apresenta **Recuperar troca interrompida (preservar bancos)**.

1. Mantenha os serviços externos encerrados.
2. Leia a proposta de restaurar a configuração anterior.
3. Confirme a recuperação pelo botão do gerenciador.
4. Aguarde **“Configuração anterior recuperada. Bases preservadas. Inicie a versão anterior explicitamente.”**
5. Abra explicitamente a versão anterior e confira o banco original antes de voltar à operação.

Esse fluxo recupera a configuração de uma troca interrompida. Não mescla dados, não apaga os bancos e não substitui uma restauração planejada depois que a versão nova já recebeu lançamentos. Preserve os arquivos criados, mesmo se a migração tiver falhado antes de concluir.

### Interrupção de uma atualização assinada pela Central

Transações iniciadas na Central têm outro fluxo: **Manutenção → Atualizar por ZIP → Recuperar atualização interrompida**. Use a recuperação correspondente à operação que foi iniciada. Não remova arquivos de bloqueio ou de transação manualmente para forçar a partida.

## 10. Retorno à versão anterior após uma atualização concluída

O esquema 22 não deve ser aberto pela aplicação antiga de esquema 21. **Executar o `.exe` anterior sobre o banco novo não é um procedimento de retorno.**

Se for necessário voltar depois de ativar a V16.4.0, encerre a operação e envolva o responsável pela instalação. Preserve a pasta do código anterior, o banco original, o backup anterior e o banco novo com todos os lançamentos já recebidos. O retorno exige selecionar explicitamente código e banco compatíveis, em procedimento controlado.

Se houve qualquer lançamento depois da migração, a base anterior está desatualizada. Voltar a ela sem conciliação perde esses lançamentos da operação ativa. O PCM não transfere automaticamente registros do esquema 22 para o 21 e o botão de recuperação de troca pendente não executa essa conciliação.

Antes de confirmar a troca, **Continuar na versão anterior (sem alterações)** permite abandonar o novo pacote. Essa opção não é um downgrade de banco já migrado.

## 11. Mensagens e soluções

| Mensagem ou situação | Significado e próximo passo |
| --- | --- |
| “Política de assinatura ativa” | A instalação exige o procedimento autorizado pela TI. Preserve a chave e a política. Esta entrega sem assinatura não pode ser ativada diretamente nesse ambiente. |
| “Assinatura Ed25519 obrigatória” ou solicitação de `.zip.sig` | Foi usado **Atualizar por ZIP** com uma entrega sem assinatura. Para este pacote e migração, siga o Gerenciador de versões quando a política local permitir. |
| “Migração de esquema não suportada pela atualização automática” | A Central só aceita o mesmo esquema. A passagem 21 → 22 pertence ao Gerenciador de versões, respeitada a política de assinatura. |
| “Existe uma atualização pendente” | Há operação anterior não concluída. Abra a recuperação correspondente; não inicie outro processo nem apague `pendente.json`. |
| “O servidor ainda está encerrando” | A parada segura não terminou dentro do prazo. Aguarde e consulte as mensagens do supervisor. O gerenciador não força o encerramento do processo. |
| Banco ocupado ou “Encerre todas as instâncias” | Outro supervisor, serviço ou processo ainda mantém o banco aberto. Identifique-o com a TI antes de prosseguir. |
| “Configuração mudou” | Outro processo alterou a instalação durante a preparação. Reabra o gerenciador e confira os caminhos novamente. |
| “IPv4 anterior indisponível” | Use **Configurar rede nesta atualização (IP, porta e backup)**. Escolha a interface autorizada presente na máquina. |
| Porta ocupada | Confira se o servidor antigo encerrou e se outro serviço usa a porta. Altere a configuração somente com conhecimento do modo de hospedagem e do proxy, quando houver. |
| Certificado incompatível, vencido ou ausente | Revise os certificados autorizados pela TI e a URL correspondente em **Acesso e rede → Certificados HTTPS**. A atualização não concede confiança a um certificado por conta própria. |
| Destino dos backups indisponível | Confira o disco, a pasta e o acesso da mesma conta Windows. Use o assistente para uma mudança autorizada de destino; os backups antigos permanecem no local anterior. |
| Dependências da nova versão indisponíveis | A ativação não concluiu. Guarde a mensagem completa. Confira o Python usado pelo iniciador, as dependências existentes e se a extração incluiu todos os arquivos. |
| Versão em execução continua antiga | Confira **Pacote aberto**, **Código em execução** e **Base ativa**. Abrir ou extrair um ZIP não ativa a nova versão. |
| Painel indica “não configurado” apesar de o PCM existir | Confira a conta Windows utilizada e a raiz autorizada da instalação. Não crie um projeto vazio para contornar a configuração ausente. |
| Navegador mostra a interface anterior | Atualize a página após confirmar o supervisor 16.4.0. Não apague armazenamento com envios pendentes. |
| Indicador sem cobertura confirmada | Revise a população e o intervalo da fonte no painel de Confiabilidade. Ausência de cobertura não deve ser tratada como 100% de disponibilidade. |
| Aviso de HH estimado | O intervalo é antigo e não contém calendário histórico comprovado. O aviso identifica a limitação; não indica perda dos apontamentos. |

Para encaminhar uma ocorrência, use **Manutenção → Detalhes e caminhos → Copiar todos os detalhes** e **Manutenção → Visualizar logs**. Inclua a mensagem completa e os caminhos da versão e do banco; não envie senhas, chaves privadas ou cópias do banco sem autorização.

## 12. Limites e referência técnica

Este documento foi elaborado pela leitura dos fluxos implementados em `version_manager.py`, `corporate_server.py`, `pcm_install.py`, `update_center.py`, `project_migration.py`, `onedrive_support.py`, `network_portability.py` e `preflight.py`. Os nomes de botões reproduzem o código desta versão.

Nenhuma atualização da instalação real, execução do PCM SERVER, migração do banco do usuário, ensaio de restauração ou suíte de testes foi realizada na preparação desta entrega. O manual explica o procedimento; o resultado no computador de operação depende da configuração e dos controles locais existentes.
