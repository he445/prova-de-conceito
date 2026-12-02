# Tela de Diagnóstico

Para o suporte e a TI. Mostra os erros do motor e da interface, de todas as instâncias
quando há uma pasta compartilhada configurada (`diagnostics_dir`). Nenhum registro tem imagem nem texto
de documento, e caminhos absolutos aparecem como `<caminho>`.

## Ligar

Com a linha de comando do motor:

```text
qa admin token
```

O token aparece **uma única vez**; guarde-o num lugar seguro. Publique só o hash em
`QA_ADMIN_TOKEN_HASH` (no Google Cloud, no Secret Manager) ou grave-o no arquivo da
máquina com `qa admin token --config <arquivo>`. Reinicie o motor: o link
**Diagnóstico** aparece no topo.

## Usar

1. **Diagnóstico** → digite o token (fica só nesta aba; fechar a aba esquece).
2. Cartões: erros nas últimas 24 horas, em 7 dias, máquinas afetadas e erros abertos.
3. Gráfico de erros por dia, por gravidade.
4. Lista agrupada (erros iguais juntos), com quantas vezes, em quais máquinas e versões,
   primeira e última vez. Filtre por versão, máquina, gravidade e estado.
5. Clique num erro para ver a pilha de chamadas e a linha do tempo; **Marcar como
   resolvido** quando corrigir. Se ele voltar a acontecer, reabre sozinho.
6. **Exportar pacote** baixa um zip para anexar num chamado.

Cinco tokens errados seguidos bloqueiam a área por um minuto.
