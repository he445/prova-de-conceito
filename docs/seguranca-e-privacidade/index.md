# Segurança e privacidade

## Dados que o sistema guarda

| O quê | Onde | Por quanto tempo |
| --- | --- | --- |
| Lote enviado pelo navegador | `QA_DATA_DIR/batches/<id>/input` | `QA_RETENTION_HOURS` (padrão 24 h); depois é apagado |
| Cópias corrigidas das páginas e log de correções | `QA_DATA_DIR/batches/<id>/corrected` | Junto com o lote |
| Relatório, sinalizações, decisões e histórico | `QA_DATA_DIR/qa.sqlite3` | Junto com o lote |
| Lote local (pasta lida no lugar) | Na pasta original | Nunca é copiado, alterado nem apagado; só o retrato e as cópias corrigidas ficam em `data_dir/batches/<id>` |
| Lote corrigido gravado em pasta | `output_dir` | Até alguém apagar |
| Cópias do banco local (decisões e auditoria, nenhuma imagem) | `backup_dir/<máquina>/<usuário>` (ou `data_dir/backups`) | As 14 mais recentes de cada máquina e usuário |
| Trava de caixa em conferência (caixa, conferente, máquina e horários; nenhum conteúdo de página) | `reports_dir/travas` (ou `data_dir/travas`) e histórico `historico.jsonl` | A trava, até a caixa ser concluída; o histórico, até a TI apagar |

O motor de demonstração (`QA_MODE=cloud`) só deve receber documentos sintéticos ou
públicos ([princípio 1](../visao-geral/principios.md)); a tela de envio avisa isso.
Documento de cliente só é processado no modo `server`, num servidor da empresa ou num
projeto do Google Cloud aprovado para isso, com os dados no Brasil
([ADR-0033](../adr/0033-preparacao-para-o-google-cloud.md)).

## Acesso

- Com `QA_API_TOKEN` definido, as rotas da API exigem `Authorization: Bearer <token>`.
  Sem ele, a API fica aberta: só para desenvolvimento local e para a demonstração com
  dados sintéticos (ADR-0010).
- **Google Cloud** ([ADR-0035](../adr/0035-terraform-e-entrega-continua.md)): contas de
  serviço com o mínimo de permissão (o motor lê só os seus segredos e buckets; a
  implantação publica imagem, cria revisão e faz backup por um papel com quatro
  permissões); implantação pela federação de identidade do GitHub, sem chave de conta de
  serviço em lugar nenhum, aceita só deste repositório e da `main`; segredos no Secret
  Manager replicados só na região; Cloud SQL sem rede autorizada, só conexões cifradas,
  pela conexão nativa do Cloud Run; buckets com acesso público bloqueado; tudo em
  `southamerica-east1`. Dados cifrados em repouso pelo Google por padrão.
- **Modo server:** token de acesso obrigatório na prática (`QA_API_TOKEN`, no Google
  Cloud vindo do Secret Manager), serviço publicado só para a rede da empresa ou atrás de
  IAP, e abrir lote por pasta só dentro de `allowed_roots` (sem elas, desligado).
- O log e o diagnóstico nunca gravam imagem nem texto de página, e mascaram caminhos
  absolutos.
- **Token de administrador** (ADR-0016): gerado por `qa admin token`, mostrado uma vez;
  só o hash scrypt fica no arquivo da máquina ou em `QA_ADMIN_TOKEN_HASH`. Cinco erros bloqueiam por um minuto. Sem
  hash, a área de administração não existe.
- `GET /health` e a interface servida na mesma origem são públicos e não expõem dado de
  lote.
- O CORS só aceita as origens listadas em `QA_CORS_ORIGINS`; servindo a interface na
  mesma origem, nenhuma origem é liberada.
- Envios são limitados por `QA_MAX_UPLOAD_MB`, e nomes de arquivo com `..` ou caminho
  absoluto são recusados.

## O original nunca é alterado

O motor só lê o lote. Correções são gravadas em cópias, e o lote corrigido é um arquivo
novo com manifesto e SHA-256 de cada página de origem e de destino
([correções](../especificacoes/corrections.md)).

## Dependências

Política e lista em [Licenças de terceiros](licencas.md).
