# 0035: Infraestrutura como código (Terraform) e entrega contínua sem chave

Status: aceito · Data: 2026-12-02 · Decisores: Everton Ferreira

## Contexto

Subir o web app no Google Cloud envolve uma dúzia de serviços (Cloud Run, Cloud SQL,
Cloud Storage, Secret Manager, Artifact Registry, IAM, monitoramento). Feito à mão pelo
console, o ambiente não se repete, não se revisa e ninguém sabe o que mudou. A
implantação precisa ser repetível, auditável e sem segredo de longa duração guardado no
GitHub.

## Opções consideradas

1. Console e comandos `gcloud` documentados.
2. **Terraform** para toda a infraestrutura e **GitHub Actions** com Workload Identity
   Federation para implantar.
3. Terraform aplicado também pela CI a cada push.

## Decisão

Opção 2.

**Infraestrutura** em `deploy/gcp/terraform`, com estado num bucket privado e versionado
do próprio projeto. Aplicada por uma pessoa da TI com `terraform plan` revisado; a CI
confere `terraform fmt` e `terraform validate` em todo pull request. A CI não aplica o
Terraform, porque isso exigiria dar à conta da CI poder de administrar o projeto
(opção 3).

| Recurso | Como |
| --- | --- |
| APIs | Ligadas pelo Terraform |
| Artifact Registry | Repositório Docker; mantém as 20 imagens mais recentes e apaga as de mais de 90 dias |
| Cloud Run | Serviço `qa`: geração 2, CPU sempre alocada, impulso de CPU na abertura, sonda de inicialização em `/ready` e de vida em `/health`, de 1 a 4 instâncias, afinidade de sessão |
| Cloud SQL | PostgreSQL 16 Enterprise, disco SSD que cresce sozinho, backup diário (30) e recuperação até o minuto (7 dias), só conexões cifradas, sem rede autorizada, janela de manutenção no domingo de madrugada, alta disponibilidade opcional |
| Cloud Storage | Quatro buckets (dados, lotes, relatórios, saída), acesso uniforme, acesso público bloqueado, na região; relatórios com versões |
| Secret Manager | Token de acesso, senha do banco e hash do token de administrador, replicados só na região |
| IAM | Conta do motor (Cloud SQL, leitura dos segredos, buckets, log e métricas) e conta de implantação (publicar imagem, criar revisão, backup antes da implantação por papel próprio com quatro permissões), nada além disso |
| Workload Identity Federation | O GitHub Actions troca o token OIDC do job por credencial curta, só deste repositório e da `main` |
| Monitoramento | Disponibilidade de `/health`, erros 5xx, erro no log do motor, CPU do banco, orçamento mensal com alertas em 50%, 90% e 100% |

Região padrão `southamerica-east1` (São Paulo) em tudo: dados no Brasil (LGPD).

**Entrega contínua** (`.github/workflows/deploy.yml`), chamada pela CI num push na
`main` depois de **todos** os jobs verdes (motor em SQLite e em PostgreSQL, interface,
celular, servidor, contrato, documentação, imagem e Terraform), no ambiente `producao`
do GitHub (aprovação manual opcional):

1. entra no Google Cloud pela federação de identidade (nenhuma chave existe);
2. monta a imagem e publica no Artifact Registry com a tag do commit;
3. faz um backup do Cloud SQL ("antes da implantação <commit>");
4. cria a revisão nova **sem tráfego**, com a tag `candidata`; ela só fica pronta se
   conectar ao banco e migrar;
5. confere `/health`, `/ready` e a interface pela URL da candidata;
6. passa 100% do tráfego para ela.

Voltar é passar o tráfego para a revisão anterior (segundos), e, se a versão nova tiver
migrado o banco, restaurar o backup do passo 3
([operação no Google Cloud](../operacao/google-cloud.md)).

O Terraform ignora mudanças da imagem do serviço: quem troca a imagem é a entrega
contínua, e o resto da configuração do serviço é do Terraform.

## Consequências

- Um ambiente novo (homologação, por exemplo) é outro `terraform apply` com outro
  `environment`.
- Sem as variáveis do Google Cloud no repositório, o job de implantação não roda: a CI
  continua verde num fork ou antes da configuração.
- Senhas geradas pelo Terraform ficam também no estado: o bucket do estado é privado,
  versionado e só a TI lê.
- O Terraform foi escrito sem acesso a um projeto do Google Cloud; a primeira aplicação
  precisa ser acompanhada, e o job `terraform` da CI confere formato e validação.
