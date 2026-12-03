# PCM - Planejamento e Controle da Manutenção

Oficina Agrícola - Maity · Piloto na rede interna com IIS

O IIS recebe o acesso HTTPS e encaminha as requisições ao PCM em `127.0.0.1:8081` no mesmo servidor. O SQLite fica em disco local. Os endereços, caminhos e nomes abaixo são exemplos para a TI ajustar à instalação.

## 1. Preparar o servidor

- Reserve um nome no DNS interno, como `pcm.empresa.example`, e um certificado que os computadores e a TV da oficina reconheçam como confiável. O PCM usa a raiz de um site próprio, como `https://pcm.empresa.example`, pois os caminhos da aplicação começam em `/`.
- Instale Python 3.11 ou superior para a conta que vai executar a tarefa. Confira a versão do SQLite embutido usando o comando abaixo. Escolha uma versão com a correção de WAL incorporada no SQLite 3.51.3 ou nas versões de manutenção 3.50.7 e 3.44.6. [SQLite WAL](https://www.sqlite.org/wal.html#the_wal_reset_bug)
- Extraia o ZIP em `C:\PCM`. Dê à conta de serviço leitura e execução na aplicação e permissão de modificação em `C:\PCM\curva-s\dados`. A pasta contém o banco, os arquivos auxiliares do SQLite, os backups e os logs. Se houver réplica na rede, conceda à conta acesso de gravação e exclusão no compartilhamento e nas permissões NTFS para a rotação.
- Em uma atualização, encerre a instância anterior, faça uma cópia do SQLite com o comando `backup` e preserve a pasta `dados` da instalação. Em uma instalação nova, crie a primeira conta de administrador. O comando solicita a senha no Prompt.

```bat
"C:\Program Files\Python313\python.exe" -c "import sqlite3; print(sqlite3.sqlite_version)"
"C:\Program Files\Python313\python.exe" "C:\PCM\curva-s\app.py" user --db "C:\PCM\curva-s\dados\oficina.sqlite3" --name pcm-admin --role administrador
```

## 2. Iniciar o PCM

Teste o comando abaixo no Prompt. O último argumento é a pasta opcional da réplica. Use o caminho UNC se o destino estiver em um compartilhamento.

```bat
"C:\PCM\curva-s\Servidor_Oficina.cmd" "C:\Program Files\Python313\python.exe" "https://pcm.empresa.example" "\\servidor\backup\pcm"
curl.exe --fail http://127.0.0.1:8081/healthz
```

Execute a consulta a `healthz` em outro Prompt enquanto o servidor estiver rodando. A resposta esperada é `{"ok":true}`. Encerre a instância de teste com **Ctrl+C** antes de iniciar a tarefa agendada.

No **Agendador de Tarefas**, crie uma tarefa com gatilho **Ao inicializar**, usando a conta de serviço e a opção para executar mesmo sem sessão aberta. Em **Configurações**, habilite o reinício após falha, desative o limite de duração da execução e escolha **Não iniciar uma nova instância**. Se a réplica usar SMB e a tarefa rodar com uma conta que exige senha, a opção **Não armazenar senha** usa um tipo de logon sem acesso à rede. [Duração da tarefa](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit) · [Tipos de logon](https://learn.microsoft.com/en-us/windows/win32/api/taskschd/ne-taskschd-task_logon_type)

| Campo da ação | Valor de exemplo |
| --- | --- |
| Programa/script | `C:\Windows\System32\cmd.exe` |
| Adicionar argumentos | `/d /s /c ""C:\PCM\curva-s\Servidor_Oficina.cmd" "C:\Program Files\Python313\python.exe" "https://pcm.empresa.example" "\\servidor\backup\pcm""` |
| Iniciar em | `C:\PCM\curva-s` |

## 3. Configurar o site no IIS

1. Instale **URL Rewrite** e **Application Request Routing**. No nível do servidor em **Application Request Routing Cache → Server Proxy Settings**, ative **Enable proxy**. A configuração `preserveHostHeader` pode ficar como está. [Guia do ARR](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing)
2. No nível do servidor em **URL Rewrite → View Server Variables**, adicione `HTTP_X_PCM_CLIENT_IP` à lista de variáveis permitidas. A regra do site substitui o valor desse cabeçalho pelo `{REMOTE_ADDR}` observado pelo IIS. O PCM confia nele apenas no modo IIS e em conexões locais. Se houver outro proxy antes do IIS, verifique o IP observado antes de usar os registros e os limites por cliente. [Cabeçalhos no URL Rewrite](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/url-rewrite-module-20-configuration-reference#setting-request-headers-and-server-variables)
3. Crie um site dedicado e aponte a raiz para uma pasta como `C:\inetpub\pcm`. Copie somente o `web.config` desta pasta `iis` para a raiz do site. Use a autenticação anônima do IIS nesse site para que o PCM trate o login e os perfis de acesso. Confirme que a requisição vai para `http://127.0.0.1:8081`.
4. Crie o vínculo HTTPS na porta 443, com o nome do DNS e o certificado interno. Use somente o vínculo HTTPS para o PCM. Deixe a 443 acessível apenas às redes internas autorizadas e mantenha a 8081 inacessível pela rede. Depois de validar o certificado, habilite HSTS para esse site. [HSTS no IIS](https://learn.microsoft.com/en-us/iis/configuration/system.applicationhost/sites/site/hsts)
5. Valide o limite de requisição do site para aceitar o modelo de cadastro Excel de até 12 MiB. Confira o tempo limite efetivo do ARR ao testar o recálculo de sequência com um escopo representativo. O tempo desses cálculos varia com o volume e a capacidade. [Limites de requisição](https://learn.microsoft.com/en-us/iis/configuration/system.webserver/security/requestfiltering/requestlimits/)

A origem do navegador deve ser a mesma informada ao iniciador. O login e as gravações usam essa origem mesmo que o ARR encaminhe outro `Host`. Os cookies de sessão saem com `Secure` nesse modo.

## 4. Homologar o piloto

| Teste | Resultado esperado |
| --- | --- |
| Abrir `https://pcm.empresa.example/healthz` e a tela inicial de outra máquina da rede autorizada | Resposta `{"ok":true}`, certificado válido e tela de login disponível |
| Entrar, editar uma pendência em uma base de teste, recarregar e consultar o histórico | A mudança persiste e registra o usuário. O navegador envia o cookie por HTTPS |
| Importar no ambiente de teste um modelo de cadastro e recalcular um plano representativo | A prévia do Excel retorna e o recálculo termina dentro dos limites configurados |
| Consultar `dados\logs\pcm.log` após o acesso de duas máquinas e a cópia do dia | Os IPs dos clientes e o resultado do backup aparecem. O arquivo gira em aproximadamente 2 MiB e mantém cinco arquivos anteriores |
| Reiniciar o Windows e repetir a consulta da rede | A tarefa inicia o PCM e os registros permanecem no SQLite |
| Restaurar o backup em um banco separado | Cadastros, planejamento e histórico estão presentes. Sessões anteriores exigem novo login |

## 5. Conferir a cópia de recuperação

O PCM cria a cópia diária em `dados\backups` e, se configurada, transfere uma cópia à réplica. Os dois resultados aparecem separadamente no log. Restaure para um caminho novo e valide pelo PCM em outra porta. Use contas autorizadas para consultar a cópia restaurada.

```bat
"C:\Program Files\Python313\python.exe" "C:\PCM\curva-s\app.py" restore --file "C:\PCM\curva-s\dados\backups\oficina-automatico-AAAA-MM-DD.sqlite3" --db "C:\PCM\teste-restauracao\oficina.sqlite3"
"C:\Program Files\Python313\python.exe" "C:\PCM\curva-s\app.py" serve --db "C:\PCM\teste-restauracao\oficina.sqlite3" --port 8090
```

Substitua `AAAA-MM-DD` pela data da cópia escolhida e consulte a restauração em [localhost na porta 8090](http://127.0.0.1:8090). Em caso de erro `502` no IIS, confira primeiro a tarefa e o endereço local de `healthz`. O último erro do PCM fica em `dados\logs\pcm.log` quando a pasta está disponível.

## Acesso fora da rede da oficina

A publicação corporativa para outras redes deve passar pelo IIS em HTTPS com o backend em loopback. A modalidade HTTP da oficina destina-se à rede interna autorizada. A TI controla quais redes alcançam a publicação.
