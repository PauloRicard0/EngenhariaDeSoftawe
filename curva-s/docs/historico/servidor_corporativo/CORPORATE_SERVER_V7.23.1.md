# PCM Maity — Corporate Server 7.23.1

## Início rápido
1. Extraia a nova versão em pasta local não sincronizada (ex.: C:\PCM\curva-s). Encerre a versão anterior antes de copiar os dados. Faça backup.
2. Copie a pasta `dados` da versão anterior ou selecione um banco PCM existente e autorizado, em disco local fixo.
3. Abra `PCM_Server.exe` (Python 3.11+ com Tkinter instalado). Clique em **Configurar servidor**. Se não houver corporate.json, o assistente abre automaticamente.
4. Escolha `direct` (sem IIS) ou `iis`. Use Procurar para o banco e Detectar IP para listar endereços locais. Escolha a interface aprovada pela TI. Em IIS o Python usa 127.0.0.1; a origem HTTPS é a URL publicada pelo IIS. Em direto, a origem HTTPS e porta devem corresponder ao certificado e servidor autorizados. Selecione certificado e chave PEM fornecidos pela TI.
5. Selecione uma pasta de réplica de backups existente, fora da pasta de dados, autorizada e preferencialmente em outro armazenamento. Confirme autorização da TI somente se ela existir.
6. Clique Diagnosticar. Corrija os itens ERRO e valide os itens VERIFICAR com TI. Clique Salvar configuração. O JSON é gravado atomicamente na pasta do executável. A configuração não é salva com verificações críticas pendentes.
7. Volte ao painel e clique Iniciar. Para testar em casa, utilize Homologação em rede (iniciador já existente, cópia independente, sem e-mail); não utilize o modo de produção sem autorização.

## Proteções e limites
- Caminhos relativos são resolvidos em relação à pasta do arquivo de configuração, não ao diretório de trabalho.
- Não cria banco vazio. Rejeita caminhos reconhecidos como OneDrive e bancos incompatíveis. A identificação de outras soluções de sincronização exige avaliação da TI.
- Não abre portas no firewall, não instala certificados nem concede privilégios. O diagnóstico de PEM comprova que o par pode ser carregado; não comprova cadeia confiável, validade temporal, DNS ou acesso remoto.
- Diagnóstico de porta é momentâneo; verificação de escrita na réplica usa arquivo temporário. A autorização é declaratória. Não substitui aprovação da TI.
- Não altera configuração enquanto o supervisor existente detém o lock do banco configurado. Não substitui a verificação de outras instâncias iniciadas por outros meios.
- O assistente usa o mesmo executável lançador da 7.23.0, que executa o script Python atualizado. Não exige nova compilação do EXE.
- Mantém atualização em staging, backups, restauração em arquivo separado e schema 12. A homologação Windows/IIS, teste remoto, carga, regressão integral e assinatura digital continuam pendentes.
