# Backup do banco

Decisões, auditoria, numeração digitada, histórico de configuração e de travas vivem no
banco do motor. Esta página é o backup do **SQLite** (`data_dir/qa.sqlite3`): se o
servidor ou o disco pifar, os dados sumiriam, então no modo `server` o motor copia o
banco para `backup_dir`.

Com **PostgreSQL** (Cloud SQL) a cópia do motor fica desligada: o Cloud SQL faz backup
automático diário (30 guardados), guarda o log de transações para voltar a qualquer
minuto dos últimos 7 dias, e a entrega contínua faz um backup antes de cada implantação
([operação no Google Cloud](../operacao/google-cloud.md#restaurar-o-banco)).

## Quando

- **Uma vez por dia:** a cada minuto o motor confere a cópia mais nova; com mais de
  24 horas (ou nenhuma), faz uma. Logo ao subir também confere.
- **Ao parar** o motor (também no SIGTERM do Cloud Run), sempre.

## Como

- A cópia usa a **API de backup do SQLite**: é consistente mesmo com o motor
  gravando no mesmo instante.
- Vai para `<backup_dir>/<instância>/servidor/qa-AAAAMMDD-HHMMSS.sqlite3` (horário UTC),
  gravada num arquivo `.part` e renomeada no fim: uma cópia interrompida nunca parece
  pronta.
- Ficam as **14 cópias mais recentes** de cada instância; as mais antigas são
  apagadas na cópia seguinte.
- Sem `backup_dir`, as cópias ficam em `data_dir/backups/<instância>/servidor` (protegem
  contra banco corrompido, não contra o disco pifar).
- Com `backup_dir` fora do ar, a cópia do dia vai para `data_dir/backups`, a falha vira
  aviso no [Diagnóstico](../operacao/diagnostico.md) e a pasta compartilhada é tentada
  de novo depois de uma hora (não a cada minuto).

O que não entra: miniaturas, cópias corrigidas das páginas e recortes, que são cache
com prazo ([retenção](../seguranca-e-privacidade/index.md)) e se refazem a partir do
lote original.

## Restaurar

Com o motor **parado**, com a linha de comando `qa` (no contêiner,
`/app/engine/.venv/bin/qa`), apontando para a mesma pasta de dados:

```text
qa backup list            # cópias desta instância
qa backup list --all      # de todas as instâncias (servidor novo)
qa backup restore --latest
qa backup restore /mnt/copias/qa-sp/servidor/qa-20261112-180000.sqlite3
qa backup now             # uma cópia agora
```

`restore`:

1. Recusa se o motor estiver no ar com esta pasta de dados (trava `instance.lock`).
2. Confere a cópia: `PRAGMA integrity_check` e as migrações gravadas nela. Cópia
   corrompida, ou de uma versão **mais nova** do motor, é recusada sem mexer em nada.
3. Se já existe banco, guarda-o ao lado como
   `qa.sqlite3.antes-da-restauracao-AAAAMMDD-HHMMSS`.
4. Copia a cópia para `data_dir/qa.sqlite3` (num arquivo temporário renomeado no fim) e
   aplica as migrações que faltam, se a cópia for de uma versão anterior.

Num **servidor novo**, rode `backup list --all`, escolha a cópia do servidor antigo e
restaure. Ao subir, decisões e auditoria estão de volta; as caixas que o servidor antigo
tinha travado são retomadas pela renovação, desde que ninguém as tenha
assumido ([trava por caixa](trava-por-caixa.md)).

## Troca de versão

- Ao abrir, antes de qualquer migração, o motor compara as migrações gravadas no banco
  com as que conhece:
  - **faltam migrações** (versão nova): copia o banco para
    `data_dir/atualizacoes/qa-antes-da-<versão nova>-de-<versão anterior>-<data>.sqlite3`
    pela API de backup e só então migra; ficam as cinco cópias mais recentes;
  - **o banco tem migração que esta versão não conhece** (alguém voltou para a versão
    anterior): não abre e não mexe em nada. O log diz para restaurar, com o motor parado,
    a cópia de antes da atualização (`qa backup restore --before-update`), a mais
    recente que esta versão consegue abrir; o banco atual fica ao lado.
- Cada versão que abre o banco fica registrada (`program_versions`, migração 0012), para
  a cópia dizer de qual versão veio.
- `qa backup restore --before-update` faz a mesma restauração pela linha de comando.

Guia passo a passo: [Atualizar e voltar de versão](../guias/atualizar-e-voltar-versao.md).

## Privacidade

As cópias têm o mesmo conteúdo do banco: decisões, nomes de conferentes e nomes de
arquivos, nenhuma imagem de página. Seguem as regras de retenção e LGPD do banco local;
o acesso à pasta compartilhada é definido pela TI.
