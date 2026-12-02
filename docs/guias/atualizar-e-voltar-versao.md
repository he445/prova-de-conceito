# Atualizar e voltar de versão

Cada versão (SemVer) é uma imagem de contêiner nova. Os dados (banco, lotes, cópias
corrigidas, log) ficam em `QA_DATA_DIR`, fora da imagem, e continuam valendo de uma
versão para outra.

## Atualizar

1. Publique a imagem nova (no Google Cloud, `gcloud builds submit`; veja
   [Publicar no Google Cloud](google-cloud.md)). Guarde a tag da imagem anterior.
2. Troque a imagem do serviço (no Cloud Run, uma revisão nova; num servidor, pare o
   contêiner antigo e suba o novo com a mesma pasta de dados).

Ao abrir, se a versão nova precisar mudar o banco (migração), ela primeiro grava uma
cópia em `QA_DATA_DIR/atualizacoes/qa-antes-da-<nova>-de-<anterior>-<data>.sqlite3` e só
depois atualiza. Ficam as cinco cópias mais recentes. A versão aparece no topo da
interface, em `/health` e na tela de Gestão.

## Voltar para a versão anterior

1. Volte o serviço para a imagem anterior.
2. A versão anterior percebe que o banco foi atualizado por uma versão mais nova e não
   sobe. O log diz o que fazer.
3. Com o motor parado, restaure a cópia de antes da atualização, na mesma pasta de dados:

   ```bash
   qa backup restore --before-update --data-dir /data
   ```

4. Suba a versão anterior de novo.

Nada é apagado: o banco da versão nova fica ao lado, como
`qa.sqlite3.antes-da-restauracao-<data>`. O que foi decidido na versão nova depois da
atualização fica nesse arquivo; ao reinstalar a versão nova, ele pode ser restaurado com
`qa backup restore <arquivo>`.

A versão anterior nunca abre um banco de versão mais nova: ela para antes de mexer em
qualquer coisa ([backup do banco](../especificacoes/backup-do-banco.md#troca-de-versão)).

## Ver qual instância ficou para trás

Com a pasta compartilhada de relatórios configurada (`reports_dir`), cada instância grava
a versão e o último sinal em `maquinas/<instância>.json` ao abrir e a cada hora. A
[Gestão](../operacao/gestao.md) mostra a versão de cada uma e marca como
**desatualizada** a que está numa versão anterior à mais nova em uso.
