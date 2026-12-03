# PCM V12.4.1 — Homologação HTTPS com elevação controlada

## Escopo
Atualização do iniciador `Iniciar_Homologacao_PCM.exe` e seu código Go. A aplicação de negócio, SQLite e demais executáveis são os mesmos da V12.4.0. Não é um instalador de produção; não há assinatura digital de publicador.

## Modo 1 — Rede privada de teste
- Abra normalmente e confirme autorização da TI. O iniciador identifica apenas interfaces Windows com perfil Private e endereços RFC1918. Sub-redes que ultrapassem RFC1918 ou prefixos fora de /8 a /30 são rejeitadas.
- Confirme IP/interface/sub-rede. Em caso de múltiplas interfaces escolha a correta. A regra limita TCP 8081 ao IP, interface, CIDR e executável Python selecionados, com bloqueio de edge traversal. Outras regras existentes não são modificadas. Não muda o perfil de rede.
- A cópia é preparada com conta de teste exclusiva. O iniciador configura ACL da pasta da cópia e da pasta temporária do certificado para a conta executora e SYSTEM, sem herança de permissões. Use disco local NTFS autorizado; não use pasta sincronizada ou compartilhada sem autorização.
- O certificado temporário é autoassinado, com SAN do IPv4, válido por 24h a partir da geração. O console imprime SHA-256; o certificado público DER `.cer` fica junto à cópia. Confirme a impressão digital por canal confiável e use o procedimento de confiança autorizado para cada cliente. Não ignore erros TLS. Remova a confiança de teste dos clientes ao final.
- A elevação UAC é restrita ao PowerShell que registra a tarefa de limpeza e cria a regra. A tarefa de limpeza roda como SYSTEM com RunLevel Highest, com comando fixo que só remove a regra e a própria tarefa identificadas por nome aleatório. Ela não executa Python nem código do projeto. A limpeza é registrada antes de abrir a porta; o servidor continua com token normal.
- A tarefa tenta remover a regra após 24h ou na próxima inicialização do Windows. O servidor também encerra a sessão de teste após 24h de execução. No encerramento normal, aceite o segundo UAC para remoção imediata. Se houver falha, execute `Limpar_Firewall_Homologacao.cmd` depois de fechar TODOS os testes PCM. O agendador e políticas de TI podem impedir limpeza; verifique o resultado.
- Não há garantia de isolamento total se o Windows já tiver outras regras permissivas. A TI deve avaliar regras preexistentes, isolamento Wi-Fi/VLAN e escopo autorizado. Não abra portas no roteador.

## Modo 2 — Corporativo gerenciado
- Execute sem elevação. Informe IPv4 privado realmente atribuído ao computador e DNS (ou IP) constante do certificado. O nome deve resolver exclusivamente para o IPv4 selecionado; ambientes com balanceamento/IPv6 exigem ajuste específico da TI.
- Informe caminhos absolutos para certificado/cadeia e chave PEM. O iniciador verifica correspondência da chave, SAN, cadeia e validade usando confiança do Windows. A TI precisa verificar ACL da chave, cadeia confiável também nos clientes e configurar firewall TCP 8081 para os clientes previstos. Não há alteração automática de firewall, DNS ou confiança TLS.
- Teste de porta local verifica disponibilidade antes da cópia; a checagem `/healthz` valida TLS após a inicialização. Não prova acesso remoto nem conformidade das ACLs corporativas.

## Roteiro obrigatório de homologação Windows
1. Teste a recusa de iniciar o EXE manualmente como administrador; abra normalmente.
2. Modo privado: confira interface e CIDR, negue UAC e confirme que nenhum servidor iniciou; repita autorizando.
3. Verifique a regra e tarefa pelo nome PCM-Teste-Rede-* no Firewall avançado e Agendador. Confirme que não foram criadas regras Public/Domain; confira IP local, porta, programa, interface e sub-rede.
4. Confira ACL da pasta de cópia e chave temporária (conta executora e SYSTEM), impressão digital e certificado público. Teste HTTPS em cliente autorizado e não autorizado; validação de TLS sem exceções.
5. Encerre com Ctrl+C e aceite UAC; confirme ausência da regra/tarefa. Simule encerramento abrupto em rede de laboratório, confirme limpeza manual e teste limpeza por reinicialização. Verifique expiração de 24h em teste controlado.
6. Modo corporativo: teste DNS divergente, IP não atribuído, chave incompatível, caminho relativo, certificado expirado/não confiável e porta em uso. Com configuração válida, confirme ausência de UAC e de alterações no firewall.
7. Confirme cópia independente, conta exclusiva, e-mails bloqueados e baseline intacta; use roteiro operacional V12.4.0.

## Limites
Testes Go de certificado HTTPS, escopo de rede e geração de comandos de firewall/limpeza são executados em Linux; compilação cruzada Windows x64 e integridade do executável não substituem teste de execução em Windows. Não foram testados UAC, PowerShell, ACL, agendador nem acesso real por celular/PC. A cópia não é anonimizada. Se houver encerramento abrupto, a limpeza pode depender do agendador, reinicialização ou comando manual; não há promessa de remoção instantânea. O EXE não possui assinatura Authenticode. A V12.4.1 não altera a lógica da agenda.
