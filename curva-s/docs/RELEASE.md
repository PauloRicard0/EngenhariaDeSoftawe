# Como fechar uma versão

Cada versão é um ZIP com a pasta `curva-s/` na raiz, instalável pela Central de atualizações (manual, seção 10). O que decide se a
versão está pronta está em `tools/empacotar_release.py`; esta página é a ordem de trabalho.

## 1. O número da versão

O número vive **só** em `release.json`:

```json
{"version":"8.0.8","schema":12,"update_protocol":1,"channel":"pre-homologacao"}
```

`update_center.packaged_version()` o lê; o diagnóstico de rede e a janela do Corporate Server o usam a partir dali. Nenhum outro
arquivo de código repete o número (`tests/test_release_version.py` confere). `schema` tem de ser igual ao `SCHEMA_VERSION` de
`storage.py`, e a Central só aceita versões maiores que a instalada, com o mesmo esquema do SQLite. Se o esquema mudar, a Central recusa
o pacote: a migração é um procedimento à parte (manual, seção 11, "migração em cópia").

## 2. O que escrever

- `CHANGELOG.md`: uma seção `## <versão> — <data> — <título>`, com Corrigido, Adicionado, Alterado e **Limites desta versão**. Os limites
  são obrigatórios na prática: diga o que não foi testado.
- `MANUAL_GERAL_PCM.md` **e** `.html`: uma seção `V<versão>` para o que a TI ou o operador precisam saber.

## 3. Rodar a bateria e guardar o resultado

```
python tests/run_all.py --jobs 2 --report docs/resultados/RESULTADOS_TESTES_V<versão>.txt
python tests/run_all.py --only python --jobs 2 --at "2027-03-06 03:00"     # outro dia e hora
```

Edite o arquivo gerado e acrescente, com as suas palavras, o que foi conferido à parte e o que **não** foi (Windows, IIS, executáveis,
usuários). O empacotador recusa um arquivo que não cite a versão na primeira linha ou que registre falha. O estado das verificações de
navegador está em `docs/TESTES.md`.

## 4. Os executáveis (só se o código Go mudou)

Os `.exe` ficam na raiz e são feitos a partir de `corporate_source/`. Os que acompanham o pacote foram compilados com o Go 1.23.2;
outra versão do Go gera binários diferentes byte a byte.

```
python corporate_source/build.py            # compila e regrava o SHA256SUMS
python corporate_source/build.py --check    # só confere se os .exe batem com o SHA256SUMS
```

`PCM_Diagnostico.exe` é o mesmo programa de `PCM_Server.exe`: o nome do arquivo escolhe a tela. Sem mudança no Go, não recompile: o
`SHA256SUMS` registra o que foi entregue e o empacotador confere cada `.exe` contra ele. Quem recompilar deve usar o Go da versão
acima, para chegar o mais perto possível dos binários entregues, e testar o `.exe` novo em Windows antes de entregá-lo.

## 5. Empacotar

```
python tools/empacotar_release.py --check                 # só confere
python tools/empacotar_release.py --nome Descricao-Curta  # grava dist/PCM-Maity-V<versão>-Descricao-Curta.zip e o .sha256
```

Fica de fora tudo o que é de cada instalação ou gerado: bancos, certificados, chaves, `dados` (menos o `LEIA-ME.txt`), logs, backups,
`__pycache__`, `node_modules`, `.ruff_cache`, `.git` e `dist`. O ZIP é reproduzível (mesmos arquivos, mesmos bytes) e
`PCM-Maity-V<versão>.zip.sha256` guarda o hash para conferir depois da cópia.

## 6. Antes de entregar à TI

- Instale o ZIP em uma cópia da base real, com a Central de atualizações, e confira o rollback (manual, seção 10).
- Confira em Windows o que o Linux não cobre: `PCM_Server.exe`, `PCM_Parar.exe`, inicialização automática, certificado e o IIS.
- Guarde o `.sha256` junto do ZIP.

Use a versão de Ruff fixada em requirements-dev.txt. Atualize README.md e VERSION ao alterar a versão comercial. O relatório distribuído é o da revisão empacotada. Use o job de navegador e a homologação Windows/IIS antes da publicação corporativa.
