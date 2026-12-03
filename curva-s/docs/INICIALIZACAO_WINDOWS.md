# Inicialização automática com conta Windows

## Configuração

1. Atualize a instalação para esta versão. Confirme o banco e a versão ativa no PCM Server.
2. Faça backup e pare o servidor de forma cooperativa. Feche outros iniciadores PCM.
3. Abra **Atualizações → Inicialização com Windows**. Consulte a tarefa existente.
4. Selecione **Ao entrar no Windows** ou **Ao ligar o computador (sem login interativo)**. Informe `DOMÍNIO\usuário` ou `COMPUTADOR\usuário` (conta existente, autorizada pela TI). O botão Usar conta atual preenche a identidade atual.
5. Ajuste a espera (0–300 segundos), as tentativas de reinício da tarefa (0–5, intervalo de um minuto) e a contingência local opcional. A espera é um atraso fixo do Agendador, não detecção automática de rede. A recuperação interna do supervisor continua funcionando.
6. Clique **Cadastrar** e confirme. Para partida ao ligar, o próprio `schtasks.exe` solicita a senha em um console Windows (`/RP *`); não digite a senha no PCM. A janela pode exigir permissões administrativas para registrar a tarefa. Se a política impedir o cadastro, solicite à TI; não eleve a conta de execução nem desative políticas.
7. Clique **Consultar tarefa** para conferir o modo efetivamente registrado, a conta (pode ser exibida como SID), a espera e o comando. **Testar partida** solicita a execução da tarefa cadastrada, com o servidor parado. A confirmação do Agendador não comprova disponibilidade: aguarde o estado Online, confira o `/healthz` e o log.
8. Faça um ensaio de reinicialização do Windows em manutenção, sem login, e teste acesso remoto autorizado. Confirme cópia local, réplica e desligamento normal. Para manter o PCM desligado após reiniciar, pare o servidor e use **Remover**. Não utilize Encerrar tarefa do Agendador como substituto do encerramento cooperativo.

## Proteção e permissões

- Não cria usuário Windows, não configura login automático, não deixa a área de trabalho desbloqueada, não instala serviço nativo e não grava senha em arquivo/configuração/argumentos. O Windows gerencia as credenciais da tarefa com modo `Password` no gatilho de boot; após login é `InteractiveToken`. Mantém `LeastPrivilege`, tarefa única `PCM-Maity-Logon` e `IgnoreNew`. O cadastro substitui a tarefa anterior somente após confirmação explícita. O CLI legado preserva uma tarefa já cadastrada.
- A conta precisa de direito de logon em lote quando exigido, leitura e execução do Python e código, leitura/escrita dos dados, logs, configuração e backups, leitura dos PEM. Use conta de menor privilégio; a TI deve proteger ACLs do código, do interpretador, do diretório da instalação e dos ponteiros de versão de alterações por usuários não autorizados. Não execute uma conta privilegiada sobre código gravável por contas menos privilegiadas. O Python pode ser instalado apenas para a conta original; nesse caso, peça instalação autorizada acessível à conta de execução e recadastre a tarefa.
- A instalação continua no diretório original (geralmente `%LOCALAPPDATA%\PCM-Maity` da conta que configurou o PCM). A tarefa executa `startup\startup_runner.py` nesse diretório, com `--home` e raiz de fallback explícitos. O inicializador consulta o ponteiro ativo da instalação vinculada. Mudança para outro computador exige instalação e configuração próprias. O painel e o PCM_Parar usam as permissões da conta Windows que os abriu.
- A atualização preserva a tarefa e o inicializador estável, que acompanha a versão ativa. Se a configuração da tarefa, o diretório da instalação ou o Python mudar, recadastre. Retorno a versão anterior sem suporte ao inicializador independente bloqueia a partida e exige recadastro. Atualização pendente impede partida. Não apague diretórios da instalação nem edite ponteiros manualmente.
- Para rede, prefira UNC `\\servidor\compartilhamento\pasta`. Unidades mapeadas como X: e sincronização OneDrive podem depender da sessão interativa; valide sob a conta da tarefa. A contingência local permite prosseguir quando a criação da pasta de réplica falhar, mantendo os backups locais e registrando a falha de publicação. Não redireciona a réplica automaticamente e não garante sincronização de cloud. Caminho de banco inválido, IP indisponível, certificado incompatível ou acesso negado aos dados impedem a partida; a tarefa não escolhe outro IP nem certificado por conta própria.
- O log fica em `logs\scheduled-startup.log` dentro da instalação vinculada (rotação simples em 2 MiB na próxima partida). O histórico de execução do Agendador também deve ser consultado quando o processo não consegue nem abrir o log. Diagnósticos não devem ser compartilhados publicamente.

## Homologação

1. Após o boot da máquina de teste, confira o **Tempo online** e o **Serviço web** no PCM Server. Uma porta indisponível, por si só, indica que o endereço não está livre para uma nova partida.
2. Abra o PCM_Parar da mesma entrega, confira a instalação indicada e aguarde a confirmação do encerramento e do backup. Em outra execução, repita com **Parar** no PCM Server. No IIS, confira a parada do backend local e o estado do acesso pelo endereço publicado.
3. Se a conta não puder consultar a tarefa ou acessar os dados da instalação, registre a mensagem e peça à TI para conferir a conta, a tarefa e as permissões do diretório.

A validação automatizada inclui o XML do Agendador, simulação de chamadas do Windows, interface Tk no Linux e ensaio de partida e encerramento em servidor HTTP local com perfis simulados. A validação das credenciais, ACL NTFS, GPO, rede corporativa e IIS requer o ambiente Windows da implantação.
