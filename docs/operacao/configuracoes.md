# Tela de Configurações

No modo server, **Configurações** (no topo, à direita) tem duas abas. Cada valor
mostra de onde veio, e um valor inválido é recusado antes de salvar, com o motivo ao
lado do campo.

## Quem pode mudar o quê

| Configuração | Quem muda |
| --- | --- |
| Ajustes das digitalizadoras, limites de orientação, riscado, confiança e regiões de numeração, perfis e estações | Só com o token de administrador (o mesmo do Diagnóstico) |
| Pastas, estação padrão do servidor, recursos e nível de log | A TI, na implantação (variáveis `QA_*` e arquivo `QA_CONFIG_FILE`); a tela só mostra |

Sem o token, os campos da aba **Digitalizadoras** ficam bloqueados: digite o token e
clique em **Destravar** (ele fica só nesta janela). Se o token ainda não foi configurado
no servidor, a tela avisa; a TI gera com `qa admin token` e publica o hash em
`QA_ADMIN_TOKEN_HASH`.

## Digitalizadoras

Ajustes das regras por perfil e por estação ([como os valores se combinam](../guias/configurar-estacao.md)).

1. Escolha o perfil e, em **Ajustar para**, o perfil inteiro ou uma estação.
2. Cada regra mostra se está ligada e cada parâmetro mostra o valor, a origem
   (padrão da regra, perfil ou estação) e o padrão da regra.
3. Mude os valores e clique em **Salvar mudanças**. Fora da faixa permitida, o campo
   fica marcado e o botão não salva.
4. **Voltar ao herdado** tira o ajuste daquele nível: o valor volta a vir do perfil ou do
   padrão da regra.

A mudança grava no perfil. Lotes já analisados continuam explicados pelo perfil com que
foram analisados.

## Histórico de configuração

No fim da tela, toda mudança de configuração (das duas abas) aparece com quem mudou,
quando, o valor anterior e o novo. O histórico recente também vai no resumo de
configuração de cada lote (`configuracao.json`, na pasta de trabalho do lote e no lote
corrigido).

## Servidor

Pastas, estação padrão, recursos e log ([referência](../referencia/configuracao.md)),
só para leitura, cada um com a origem (padrão, arquivo `QA_CONFIG_FILE` ou variável
`QA_*`). A configuração do servidor muda na implantação; no Google Cloud, numa nova
revisão do Cloud Run ([configurar o servidor](../guias/configurar-servidor.md)).
