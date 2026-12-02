# Trava por caixa

Dois conferentes não conferem a mesma caixa ao mesmo tempo. A pasta original é só
leitura, então a trava fica na pasta compartilhada de relatórios (`reports_dir`), que
todas as instâncias do motor enxergam ([relatório por caixa](relatorio-por-caixa.md)).
Decisão em [ADR-0019](../adr/0019-trava-por-caixa-na-pasta-compartilhada.md).

Vale no modo `server` com `allowed_roots`, para lote aberto por pasta do servidor
(`box_locks` em `capabilities`). No web app vários conferentes usam o mesmo motor: a
trava leva o nome de quem abriu o lote (`reviewer` em `POST /local-batches`, o nome
digitado na entrada), guardado com cada caixa travada
([ADR-0032](../adr/0032-web-app-com-as-funcoes-do-programa.md)).

## Quais caixas o lote trava

As caixas são as mesmas do relatório por caixa (a primeira pasta do documento, ou o
próprio lote quando o documento está na raiz), calculadas pela lista de arquivos antes
da análise, com a regra do [layout do lote](batch-layout.md):

| Arquivo | Documento | Caixa |
| --- | --- | --- |
| `CX0412/PROC-001/0001.tif` | `CX0412/PROC-001` | `CX0412` |
| `CX0414/processo.pdf` ou TIFF multipágina | `CX0414/processo` | `CX0414` |
| `Processo 1/0001.tif` (página única) | `Processo 1` | o lote |
| `0001.tif` na raiz | o lote | o lote |

Arquivos reservados (`numbering.json`, `manifest.csv`, `index.csv`), ocultos e de
formato não aceito não contam.

## A trava

Um arquivo JSON por caixa, `<reports_dir>/travas/<caixa>.lock`, com:

| Campo | Conteúdo |
| --- | --- |
| `box` | Caixa |
| `reviewer` | Conferente que abriu o lote |
| `machine` | Instância do motor (`QA_INSTANCE_NAME`, a revisão do Cloud Run ou o nome do servidor) |
| `since` | Quando a caixa foi aberta |
| `renewed_at` | Última renovação |
| `batch_id` | Lote que travou a caixa |
| `program_version` | Versão do motor |
| `taken_over_from` | Só quando a trava foi assumida: quem tinha, onde, desde quando e última renovação |

Criar usa abertura exclusiva: duas instâncias que tentam ao mesmo tempo não ganham as
duas. Renovar e assumir gravam num temporário e renomeiam.

**Dona da trava:** a mesma pessoa na mesma instância (nome da instância e do
conferente, sem diferenciar maiúsculas). Abrir de novo a própria caixa é permitido, mesmo com a trava
antiga; o lote anterior solta a caixa na renovação seguinte.

## Ciclo

1. **Abrir o lote** (`POST /local-batches`): para cada caixa, lê a trava.
   - Sem trava, ou trava própria: trava e segue.
   - Trava de outra pessoa ou instância, renovada há até dez minutos: **recusa** com 409 e
     a frase "Caixa 0412 em conferência por fulano, na máquina X, desde 14:05 de
     12/11/2026". Nada é aberto. Trava viva nunca é assumida.
   - Trava de outra pessoa sem renovação há **mais de dez minutos**: abandonada (o
     motor parou ou caiu). Recusa com 409 e `can_take_over`; abrir de novo com
     `take_over` assume a caixa.
   O lote só abre se todas as caixas puderem ser travadas.
2. **Renovar:** a cada minuto, enquanto o motor está no ar, `renewed_at` de cada
   caixa travada é atualizado, em nome de quem a travou. Ao subir, a primeira renovação
   retoma as travas de antes.
3. **Concluir:** quando o relatório da caixa é gerado (todas as sinalizações da caixa
   decididas), a trava é apagada. Folha inserida depois numa caixa concluída
   ([folha inserida](folha-inserida.md)) trava a caixa de novo, em nome de quem abriu o
   lote; travada por outra pessoa, a inserção é recusada com 409.
4. **Parar o motor** não apaga a trava: sem renovação, ela vira abandonada em dez
   minutos e pode ser assumida. Ao subir de novo, o motor retoma a trava se ninguém a
   assumiu.
5. **Lote apagado** pela retenção ou **análise que falhou**: as travas do lote são soltas.

## Trava assumida

Assumir grava a nova trava com `taken_over_from` e registra o fato em três lugares:

- no histórico do lote que assumiu (`taken_over`, com a trava anterior);
- em `<reports_dir>/travas/historico.jsonl`, uma linha por fato, visível de qualquer
  instância;
- no lote que perdeu a caixa: na renovação seguinte o motor vê a trava de outra pessoa,
  marca a caixa como **perdida** (`lost`, com quem assumiu) e mostra o aviso no painel
  do lote. As decisões já tomadas nele continuam no banco.

## No banco central (Cloud SQL)

Com PostgreSQL (`QA_DATABASE_URL`), a trava fica na tabela `box_lock_store` do banco, uma
linha por caixa, e vale para todas as instâncias do motor; criar usa a chave primária
(criação exclusiva) e o histórico fica em `box_lock_events`. Não há pasta de travas nem
aviso de trava local ([ADR-0034](../adr/0034-cloud-sql-cloud-storage-e-varias-instancias.md)).

## Sem pasta compartilhada

Com SQLite e sem `reports_dir`, as travas ficam em `<data_dir>/travas` e valem só nesta
instância; o painel do lote avisa. Com a pasta configurada mas fora do ar, a trava também é gravada
aqui; quando a pasta volta, a renovação a passa para a pasta compartilhada (ou marca a
caixa como perdida, se outra pessoa a travou nesse meio-tempo).

## Rotas

- `POST /local-batches` com `take_over` opcional; 409 no formato
  `box-locked.schema.json` (cada trava em `box-lock.schema.json`).
- `GET /batches/{batch_id}/box-locks` (`box-locks.schema.json`): cada caixa com estado
  (`held`, `lost`, `released`), onde a trava vale (`shared` ou `local`), quem assumiu
  (quando perdida) e o histórico das travas do lote.

## Limites conhecidos

- O tempo de abandono compara o relógio desta instância com o horário gravado pela
  outra. Os servidores sincronizam o relógio (NTP; no Google Cloud, automático); uma
  diferença grande de relógio pode adiantar ou atrasar o abandono.
- A trava evita conferência simultânea; ela não junta as decisões de dois bancos.
