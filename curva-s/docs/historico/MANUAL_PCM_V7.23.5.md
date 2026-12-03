# PCM Maity | Manual de implantação V7.23.5

**Instalação do zero, atualização e migração Direct → IIS**  
Uma instância operacional por conta Windows. Python 3.11+ (64 bits recomendado). A base deve pertencer ao PCM e estar no esquema 12; o instalador não cria banco vazio nem faz migração de esquema. Use a conta de execução definitiva do servidor desde o início. A base real não acompanha o ZIP.

## 1. Instalação do zero (modo Direct)

1. Encerre todas as instâncias anteriores do PCM. Não execute a mesma base em dois computadores. Garanta uma cópia íntegra da base e que a sincronização da origem tenha terminado.
2. Extraia o ZIP em uma pasta de trabalho, inclusive no OneDrive corporativo, com os arquivos disponíveis localmente. Coloque **apenas a base operacional** em `curva-s\dados\oficina.sqlite3`. O nome pode ser diferente se for o único arquivo SQLite válido em `dados` ou na raiz do projeto. Não coloque outras cópias na mesma pasta.
3. No Windows, execute **PCM_Server.exe** (o executável existente chama o novo código Python) ou, no terminal dentro de `curva-s`, execute:

```powershell
py -3 pcm_install.py
```

O Python detecta a base, verifica integridade e esquema, escolhe a interface privada se inequívoca, prepara uma cópia consistente local, instala `cryptography` se necessário, gera o certificado de teste de 365 dias, configura a réplica e salva a configuração persistente. A biblioteca requer acesso a um repositório Python autorizado se não estiver instalada. O PCM inicia o supervisor, que abre a aplicação no navegador após o backend responder. A primeira instalação registra a autorização explícita implícita no uso deste instalador de implantação, destinado à TI; não é uma autorização independente da empresa.

Se o Python não estiver instalado, instale Python 3.11+ aprovado pela TI; o executável não instala o interpretador. A primeira configuração não pede respostas quando existe apenas uma base válida e um IPv4 privado elegível. Se houver mais de uma base ou rede, indique explicitamente:

```powershell
py -3 pcm_install.py iniciar --banco "D:\Bases\oficina.sqlite3" --ip 192.168.3.63
```

O IP acima é exemplo; use um IP efetivamente atribuído à máquina. Para usar outra porta ou uma pasta de réplica específica, acrescente `--porta 8081 --replica "D:\PCM_Backups"`. A pasta de réplica deve ser autorizada e independente da pasta do banco. Se a pasta do projeto não estiver no OneDrive, a réplica padrão é local e não substitui uma cópia externa.

## 2. Armazenamento e atualização

| Local | Função |
|---|---|
| `%LOCALAPPDATA%\PCM-Maity\dados\oficina.sqlite3` | Banco ativo padrão (não sincronizado) |
| `%LOCALAPPDATA%\PCM-Maity\config\corporate.json` | Configuração permanente |
| `%LOCALAPPDATA%\PCM-Maity\config_last_good.json` | Última configuração gravada com sucesso |
| `%LOCALAPPDATA%\PCM-Maity\config_backups` | Configurações anteriores |
| `%LOCALAPPDATA%\PCM-Maity\certificados_teste` | Certificados e chaves locais, separados por versão |
| Pasta irmã `PCM_Backups` do projeto OneDrive | Réplicas verificadas de 30 min, diárias e de encerramento |
| Pasta do banco `corporate` e `backups` | Logs do supervisor, estado e cópias locais |

A partir desta versão, `corporate.json` não precisa ficar dentro da pasta distribuída. Configuração válida de versões anteriores é importada uma vez; o exemplo não é utilizado. Se a configuração permanente for apagada, a última cópia válida é recuperada. Se o banco configurado estiver ausente, o instalador não adota outra cópia silenciosamente. Se houver duas bases sem configuração inequívoca, escolha a operacional pelo caminho (a existente no destino padrão nunca será sobrescrita). Uma nova pasta de projeto com o mesmo usuário Windows reutiliza a mesma instalação. Para outra conta ou servidor, migre a base e configure o novo ambiente de forma controlada.

Para atualizar: pare o servidor, aguarde o backup final, arquive o pacote antigo, extraia o pacote novo e execute `PCM_Server.exe`. Não apague `%LOCALAPPDATA%\PCM-Maity`, a réplica nem os arquivos do banco operacional. O instalador não reinicializa os usuários ou o planejamento. Ao copiar a base pela primeira vez, sessões antigas são encerradas; faça novo login. A sincronização OneDrive é externa e precisa ser conferida. Certificados de teste próprios são renovados 30 dias antes de expirar, ou quando o IP muda; certificados corporativos importados não são substituídos. A confiança nos clientes continua necessária.

## 3. Comandos Python

Execute sempre a partir da pasta `curva-s`, usando a mesma conta Windows do servidor.

| Comando (`py -3 pcm_install.py ...`) | Efeito |
|---|---|
| `iniciar` ou sem argumento | Prepara e abre o painel, com partida automática por padrão |
| `preparar` | Configura, sem iniciar o servidor |
| `iniciar --sem-navegador` | Supervisor em primeiro plano, sem GUI; use outro terminal para parar |
| `diagnostico` | Mostra configuração e estado do processo |
| `parar` | Solicita encerramento normal, aguarda liberação do banco |
| `iis --url ... --pasta-iis ...` | Para o supervisor se estiver ativo, prepara proxy e troca o modo |
| `direct --ip ... --iniciar` | Volta ao modo Direct e abre o painel de partida |
| `verificar-iis` | Confere backend local e HTTPS público com TLS confiável |
| `manual` | Abre este manual HTML |
| `--help` | Lista as opções |

`PCM_Server.exe` mantém o painel de parada, diagnóstico, backup, configuração manual, restauração e manual. Se ocorrer erro, não force o processo nem ignore a mensagem: revise o diagnóstico e os logs. Se a porta ainda estiver ocupada, aguarde o encerramento das conexões e tente novamente, ou escolha uma porta livre aprovada. Não utilize `iniciar.py` ou outro iniciador antigo para abrir a base de produção.

## 4. Direct versus IIS

**Direct:** navegador → HTTPS/IP:8081 → servidor Python → SQLite local. Certificado PEM de teste é gerado e gerenciado pelo PCM. Para produção, utilize certificado confiável administrado pela TI, firewall restrito às redes autorizadas e identidade adequada de serviço.

**IIS:** navegador → HTTPS/DNS:443 → IIS/ARR → HTTP 127.0.0.1:8081 → servidor Python → o mesmo SQLite local. TLS é encerrado no IIS. O backend não escuta na rede. A URL pública deve ser a real, sem caminho adicional. O Python não é executado dentro do IIS; o IIS é proxy reverso.

### 4.1 Pré-requisitos de infraestrutura

- IIS instalado no mesmo Windows do backend, com módulos de administração `WebAdministration` e `IISAdministration`, URL Rewrite 2 e Application Request Routing (ARR) para a opção automática.
- Nome DNS interno aprovado, resolvendo para o servidor, e certificado corporativo válido com chave privada em `Cert:\LocalMachine\My` e SAN compatível com o DNS.
- Uma conta de execução autorizada com acesso à pasta local do PCM e à réplica. Para provisionar o IIS, abra um terminal elevado **na mesma conta** ou faça a configuração de IIS separadamente e mantenha a aplicação na conta original.
- Porta HTTPS publicada liberada apenas nas redes autorizadas. Backend 8081 exclusivamente loopback. Nunca publique a pasta do código ou da base como raiz de site.
- Política de execução deve permitir o script assinado/aprovado pela TI. Se a execução do script PowerShell estiver bloqueada pela política, use o procedimento manual; o Python não desativa a política.

### 4.2 Migração automática (IIS e módulos já instalados)

No PowerShell elevado, consulte certificados disponíveis:

```powershell
Get-ChildItem Cert:\LocalMachine\My | Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey
```

Substitua os três valores de exemplo (DNS, diretório e thumbprint) pelos valores aprovados:

```powershell
py -3 pcm_install.py iis --url "https://pcm.seudominio.interno" --pasta-iis "C:\inetpub\PCM-Maity" --provisionar-iis --thumbprint "THUMBPRINT_HEXADECIMAL_DE_40_CARACTERES" --iniciar
```

O comando faz pré-verificações administrativas, prepara `web.config` em raiz dedicada, encerra o PCM com segurança, configura o backend em loopback, cria backup da configuração IIS, habilita o proxy ARR no nível do servidor, permite a variável `HTTP_X_PCM_CLIENT_IP`, cria um pool dedicado e um site HTTPS com SNI e certificado indicado, e inicia o PCM. O provisionador usa comandos nativos PowerShell chamados pelo Python. Não substitui sites, pools ou vínculos existentes; diante de conflito, interrompe. As duas alterações globais (ARR e variável permitida) são explicitamente autorizadas pelo parâmetro `--provisionar-iis`. Se houver falha, revise a configuração global e o backup IIS; o programa não restaura a configuração global automaticamente porque pode haver outras alterações simultâneas. A configuração anterior do PCM é recuperada em caso de falha do provisionamento se a base permanecer a mesma; reinicie conforme o modo anterior. O site criado pode precisar de revisão/limpeza manual se a falha impedir a remoção automática.

### 4.3 Migração manual (IIS já administrado ou opção automática indisponível)

```powershell
py -3 pcm_install.py iis --url "https://pcm.seudominio.interno" --pasta-iis "C:\inetpub\PCM-Maity"
```

No IIS Manager:

1. No servidor, abra Application Request Routing Cache → Server Proxy Settings e habilite Enable proxy.
2. Em URL Rewrite → View Server Variables, permita `HTTP_X_PCM_CLIENT_IP`. O proxy sobrescreve esse cabeçalho com o endereço observado no IIS.
3. Crie site dedicado apontando para a pasta com **somente** `web.config`. Use um application pool dedicado (No Managed Code). Mantenha autenticação anônima para o PCM fazer login e perfis. O proxy encaminha para `http://127.0.0.1:8081` (ou a porta escolhida).
4. Configure vínculo HTTPS com DNS real, certificado corporativo e SNI quando aplicável. Não use a pasta do projeto nem a do banco como raiz IIS. Não deixe HTTP público para o PCM.
5. Inicie pelo `PCM_Server.exe` ou `py -3 pcm_install.py iniciar`. O servidor deve escutar exclusivamente em `127.0.0.1` no modo IIS.
6. Valide limites de upload e timeout ARR para os arquivos Excel e recálculos reais; teste com base de homologação. Consulte também `iis/GUIA_IIS.md` para detalhes adicionais (use os comandos novos deste manual para o backend).

### 4.4 Validação e reversão

```powershell
py -3 pcm_install.py verificar-iis
```

O comando confere o backend e consulta `/healthz` na URL HTTPS pública, com validação TLS normal. Teste de outro dispositivo, autenticação, gravação de uma pendência em homologação, sessão, recálculo e backup. Erro 502: verifique o backend, o ARR, o `web.config` e os logs. Não desative a verificação TLS para contornar um certificado inválido.

Para voltar a Direct, interrompa o site PCM dedicado no IIS para evitar apresentar um proxy sem backend; não pare sites alheios. Execute:

```powershell
py -3 pcm_install.py direct --ip 192.168.3.63 --iniciar
```

O comando retorna ao modo direto com o mesmo banco e reutiliza o PEM válido compatível. Se necessário, cria novo certificado **de teste** gerenciado pelo PCM. O site IIS e seus certificados não são removidos automaticamente. Confira as regras de firewall e a nova URL. O backend não deve ficar aberto em dois modos simultaneamente.

## 5. Continuidade operacional e limites

- Para iniciar após o boot sem sessão interativa, configure uma tarefa do Agendador de Tarefas com a conta de serviço autorizada e `python.exe` + caminho absoluto de `pcm_install.py iniciar --sem-navegador`; use a pasta do projeto como diretório inicial e política de instância única, sem limite de duração. O OneDrive precisa de um cliente de sincronização operante nessa conta; para servidor sem sessão, prefira réplica corporativa gerenciada, por exemplo SMB autorizado, e teste permissões e recuperação.
- A instalação não modifica firewall, DNS, política de execução, confiança global dos certificados, direitos administrativos nem instala automaticamente extensões de IIS. Esses requisitos dependem do ambiente Windows. O PEM autoassinado não é certificado corporativo confiável.
- Restore: selecione uma cópia íntegra no painel “Restaurar em cópia” e valide separadamente. Nunca sobrescreva a base ativa. A recuperação de configuração não recupera arquivos apagados de banco que não possuem backup.
- O instalador e a troca do backend foram testados em Linux com SQLite de demonstração e pasta simulada OneDrive. A execução nativa Windows, provisionamento efetivo do IIS/ARR, confiança TLS de clientes e sincronização remota devem ser homologados no ambiente alvo.

## Referências técnicas Microsoft

- [Proxy reverso com URL Rewrite e ARR](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing)
- [New-IISSite](https://learn.microsoft.com/en-us/powershell/module/iisadministration/new-iissite)
- [Referência de URL Rewrite](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/url-rewrite-module-configuration-reference)
- [WebAdministration](https://learn.microsoft.com/en-us/powershell/module/webadministration/)
