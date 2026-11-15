# Integração operacional do IA Quarteto

Atualizada em 15/11/2026 para a revisão externa
`7c0fd64263db71d847b8e8787b3091a811af381c`, sincronizada com `origin/main`.

O catálogo usa explicitamente `--layout dados`. A entrega contém Check, Report e
Painel Geral, todos com `Insights` na primeira aba e dados operacionais completos.
O modo padrão não usa os antigos modelos visuais; `referencia` permanece uma
opção do projeto externo. As evidências de 12/11 descrevem a versão anterior.

Os saldos e alertas principais usam somente NFs ativas da Prefeitura, com
correspondência exata na FS10N e ZSD008. Canceladas e documentos SAP sem Prefeitura
ficam em abas separadas. Não se assume que uma NF ausente na Prefeitura esteja
ativa. Os extratos completos continuam disponíveis e os registros não são
deduplicados automaticamente.

O contrato ZSD008 usa `Fatura SAP` e declara `Fatura Billing` como alias legado.
O Mello aplica aliases por definição de entrada na identificação, validação e
mapeamento de uploads. Os arquivos recebidos não são renomeados nem regravados;
a normalização de dados continua no IA Quarteto.

## Validação real

Execução pelo mesmo CLI usado no Desktop, com os três anexos de outubro:
`20261115_000702_f9995e56e16b40049fbd767061cdc6e4`.

- Três arquivos publicados com sucesso e hashes conferidos no manifesto.
- Check com 21 abas, Report com 19 e Painel Geral com 12.
- Report: 2.222 NFs ativas na Prefeitura, 2.221 correspondentes no SAP,
  uma ausência e nenhuma divergência de valor nas NFs comuns.
- Prefeitura ativa: R$ 28.079.249,86; SAP correspondente: R$ 28.058.862,78;
  diferença: R$ 20.387,08. Check e Report usam o mesmo escopo ativo.
- Não equivale a aceite fiscal nem validação de competência.

O comando do Power Automate Desktop e o protocolo `python_return_paths_v1`
continuam os mesmos. A máquina executora precisa dos dois checkouts atualizados.

Evidência: [pilot/ia_quarteto_7c0fd64.json](pilot/ia_quarteto_7c0fd64.json).
