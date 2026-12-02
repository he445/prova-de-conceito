# 0032: Web app com as funções do programa desktop

Status: aceito · Data: 2026-12-02 · Decisores: Everton Ferreira

## Contexto

O motor e a interface evoluíram no repositório do programa desktop (`app-beta`, versão
1.3.0): numeração lida da imagem, orientação, relatório por caixa, Gestão, Diagnóstico,
trava por caixa, liberação por processo, metadados do Decreto, configurações por estação,
cópia do banco, Corrigir pasta, Aprovar tudo e outras. Este repositório continua sendo o
**web app**: nada é instalado na estação, e o motor roda num servidor, que vai para o
Google Cloud ([ADR-0033](0033-preparacao-para-o-google-cloud.md)). Os dois repositórios
continuam separados; o que muda é que o web app passa a ter as mesmas funções.

Parte do que o programa desktop faz depende da estação: janela pywebview, usuário do
Windows como revisor, porta local com código de uso único, pastas do sistema
(`%LOCALAPPDATA%`), arquivo do usuário editado pela tela, pasta local lida no lugar.

## Opções consideradas

1. Juntar o histórico dos dois repositórios e manter o desktop desligado por configuração.
2. Trazer o motor, o contrato, a interface e a documentação do programa, tirar o que só
   existe na estação e dar a cada função desktop um equivalente de servidor.

## Decisão

Opção 2. O que o programa faz na estação vira, no web app:

| No programa desktop | No web app |
| --- | --- |
| Janela pywebview, `QA.exe`, PyInstaller, uma instância por usuário | Removido; o navegador abre o endereço do servidor |
| Revisor = usuário do Windows (`os_session`, `GET /session`) | Tela de entrada com o nome (e o token, se houver) |
| Código de uso único e `POST /session/exchange` | Removido; token de acesso por `QA_API_TOKEN` |
| Abrir lote numa pasta local ou de rede | Abrir lote numa pasta **do servidor**, só no modo `server` e só dentro de `allowed_roots` (compartilhamento montado ou bucket do Cloud Storage montado) |
| Trava por caixa com o usuário do Windows | A mesma trava, com o nome de quem abriu o lote guardado com cada caixa (`reviewer` em `POST /local-batches`; migração `0015`) |
| Configuração em cinco camadas, editável pela tela | Padrões, arquivo `QA_CONFIG_FILE` (opcional) e variáveis `QA_*`; a aba **Servidor** mostra cada valor e a origem, só para leitura |
| Cópia diária do banco da estação | Cópia diária e ao parar, no modo `server` |
| Versão de cada máquina na Gestão | Versão de cada instância do motor (`QA_INSTANCE_NAME` ou a revisão do Cloud Run) |
| Volta de versão por janela | Log com a instrução e `qa backup restore --before-update` |

- **Modo pela variável `QA_MODE`:** `cloud` (demonstração, padrão) ou `server`. As
  capacidades em `/health` dizem à interface o que mostrar; as telas nunca comparam o modo
  (teste `no-mode-checks`).
- **Um motor por pasta de dados:** no modo `server`, o motor trava `data_dir` ao subir
  (`instance.lock`); um segundo motor na mesma pasta não abre.
- **Contrato 0.20.0:** saem `/session`, `/session/exchange` e `/desktop/focus`, o modo
  `desktop` e a capacidade `os_session`; `local-batch-request` ganha `reviewer`.

## Consequências

- O web app passa a ter as funções do programa 1.3.0, com o mesmo motor e as mesmas
  regras; a suíte de conformidade é a mesma.
- O roteiro de ponta a ponta `ui/e2e/servidor.cjs` (entrada, configurações, abrir pasta
  do servidor, revisão, relatório, salvar em pasta, diagnóstico, sequência, folha
  inserida e o manual do conferente) roda na CI no lugar do roteiro desktop.
- Mudança feita no `app-beta` não chega aqui sozinha: cada função nova precisa ser
  trazida, com o equivalente de servidor quando ela depender da estação.
- [ADR-0011](0011-programa-desktop.md) não se aplica a este repositório. [ADR-0013](0013-lote-local-lido-no-lugar.md),
  [ADR-0012](0012-configuracao-em-camadas.md) e [ADR-0019](0019-trava-por-caixa-na-pasta-compartilhada.md)
  valem com as adaptações acima.
