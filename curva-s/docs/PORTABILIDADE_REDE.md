# V11.2.1 RC1 — Portabilidade e adaptação de rede

## Atualização bloqueada por WinError 10049

O erro significa que o endereço de escuta não está atribuído à máquina. O Gerenciador de versões oferece agora **Configurar rede nesta atualização (IP, porta e backup)**. Ao detectar IPv4 privado anterior indisponível, solicita escolha antes da atualização. Selecione a interface autorizada pela TI; com múltiplas interfaces não haverá escolha automática. Em modo assistido, uma única interface pode ser sugerida, mas exige confirmação. Em modo fixo, escolha manualmente outra interface. Não se abre 0.0.0.0 nem se altera firewall.

1. Extraia o pacote em pasta permanente e abra PCM_Server.exe. Pare a instalação anterior ou autorize o encerramento no assistente. Não execute duas instâncias de produção.
2. Selecione rede, nome do perfil, porta e destino de réplica. O botão Testar porta pode indicar conflito se o supervisor anterior ainda estiver em execução; a validação final ocorre após o encerramento.
3. Se HTTPS direto, use o IPv4 atual na URL ou DNS autorizado compatível com o PEM. Se necessário, selecione certificado e chave local autorizados. Certificados de teste gerenciados podem ser renovados mediante confirmação. Gerar novo certificado de teste exige confirmação separada e preserva o par anterior; não concede confiança aos dispositivos. IIS mantém origem e porta do proxy; alterações são responsabilidade da TI.
4. Se a pasta de backup da empresa não estiver acessível, selecione explicitamente um destino local. Se a réplica secundária também estiver indisponível, limpe-a ou selecione outro destino autorizado. Os destinos anteriores ficam no perfil salvo. Não existe sincronização bidirecional entre computadores.
5. Confirme a seleção, escolha Atualizar usando o banco operacional atual (ou outro backup explicitamente autorizado) e confirme a manutenção. Migração em cópia quando o esquema difere; o banco original permanece preservado. Se a validação falhar, não inicie servidores até conferir a configuração ativa ou recuperar a troca interrompida.
6. Inicie e confira a nova URL. Abra novamente PCM Connect para obter o QR atual. Valide /healthz no servidor e em cada dispositivo.

## Troca de rede sem atualizar o projeto

Encerre o servidor. Em Rede e hospedagem → Perfis de rede / trocar IP, carregue um perfil salvo ou defina outro. Confirme; o assistente verifica a porta, o destino de backup e o certificado aplicável antes de persistir a configuração. A seleção não modifica o banco, a modalidade HTTP/HTTPS/IIS ou as regras de segurança. A detecção é feita na partida do painel; não há troca de interface ao vivo com servidor em execução. Perfis são locais à instalação e guardam caminhos, não chaves nem cópias de bancos. Reabra PCM Connect após a alteração.

## Restrições

- Teste de porta é local e não demonstra acesso do Android, TV, VLAN ou Wi-Fi. DNS, certificado confiável, permissões SMB e firewall dependem da TI. A ausência de rede corporativa exige escolha de destino alternativo; não há failover silencioso de configuração.
- Quando uma máquina diferente assume a produção, gere e transfira um backup consistente do servidor anterior e desative-o antes de usar o novo. As bases não se mesclam automaticamente.
- Esquema 14 mantido. Da V11.2.0, pode-se instalar ZIP pela Central de atualizações quando a instalação já funciona e usa esquema 14; para resolver uma falha de migração de esquema 13, abra diretamente o pacote extraído.
- Testes em Linux com sockets reais e Tk virtual; validação no Windows/SMB/OneDrive corporativo ainda pendente.
