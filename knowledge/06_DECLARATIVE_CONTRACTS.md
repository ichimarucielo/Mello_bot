# Motor declarativo e contratos V3

O contrato V3 executa operações compartilhadas do runtime, sem copiar lógica de
transformação para cada projeto. A ativação é explícita:

```yaml
contract_version: 3
runtime: declarative
pipeline:
  operations:
    - operation: calculate
      source: billing
      target: saldos
      parameters:
        column: saldo
        formula: valor_aberto - coalesce(valor_recebido, 0)
```

Manifestos existentes continuam com `runtime: external` por padrão. Eles mantêm
seus scripts próprios. Padrões gerados antigos passam pelo adaptador
`core/pattern_runtime.py`, que compila operações V3; os nove templates foram
retirados após regressões de equivalência. V3 usa somente `pipeline.operations`; não duplica
o pipeline em `steps`. Versão do contrato identifica o formato, não o número de
revisões de um projeto.

## Base para novos contratos

Copie um dos exemplos em `examples/contracts/` e ajuste ids, nomes de colunas,
tipos e regras usando arquivos reais. Os exemplos não são publicados automaticamente
no catálogo de produção. `saldo_clientes.yaml` combina fórmulas, agrupamento e
duas saídas. `conciliacao_notas.yaml` demonstra SAP x Prefeitura com comparação
de presença e valor. A regra de um centavo e a cardinalidade única são exemplos,
não pressupostos universais sobre esses relatórios.

Cada entrada declara `id`, formatos, colunas obrigatórias e, opcionalmente,
`dtypes` (`string`, `Int64`, `Float64`, `boolean`). Leia identificadores como
texto para preservar zeros à esquerda. A configuração explícita de CSV usa
`read_options.sep`, `encoding`, `decimal` e `thousands`; o padrão é `;`, UTF-8 com BOM opcional
e ponto decimal. Excel aceita `sheet_name` (uma aba; padrão: primeira), `decimal` e `thousands`.

Cada transformação identifica `source` e um `target` novo. Junções também
identificam `parameters.right`. As referências apontam para entradas ou resultados
de etapas anteriores. Isso permite ramificar análises sem alterar a base original.
O motor libera referências a intermediários após seu último consumidor; ainda
processa dados em memória com Pandas e mantém os resultados a exportar em memória.

Cada saída declarada em `outputs` precisa de exatamente uma etapa `export` com
`source` e `parameters.file`. CSV usa `;` e UTF-8 com BOM. Excel tem uma aba por padrão;
`parameters.sheets: {Detalhe: dataset_detalhe, Resumo: dataset_resumo}` exporta várias
abas explicitamente. Os nomes das saídas não escolhem regras de negócio.
`output_folder` é relativo ao projeto.

## Operações executáveis

| Operação | Parâmetros obrigatórios | Opcionais |
| --- | --- | --- |
| calculate | column, formula | — |
| filter | condition | — |
| aggregate | group_by, aggregations | — |
| join | right, left_on, right_on | how, cardinality, suffixes |
| reconcile | right, left_on, right_on | cardinality, compare, tolerance |
| normalize | — | columns, strip, case |
| normalize_key | columns | key_type |
| rename_columns | mapping | — |
| drop_columns | columns | — |
| drop_nulls | — | columns |
| fill_nulls | values | — |
| deduplicate | columns | keep |
| sort | columns | ascending |
| validate | condition | — |
| select_columns | columns | — |
| mark_duplicates | columns, column | — |
| consolidate | sources | schema |
| export | file | sheets |

`aggregations` é um mapa de nome da saída para `{column, function}`. As funções
são `sum`, `mean`, `min`, `max`, `count`, `nunique`, `first`, `last`. Soma de um grupo inteiramente
nulo continua nula. `normalize` trata conteúdo textual, preservando os nomes
de colunas. `normalize_key` preserva nulos e permite `key_type: cnpj` ou `cpf`.

Junção rejeita chaves nulas e valida cardinalidade; o padrão é `one_to_one`.
Outras cardinalidades devem ser explícitas: `one_to_many`, `many_to_one`,
`many_to_many`. Conciliação usa junção externa e retorna `reconciliation_status`:
`matched`, `left_only`, `right_only`, `different_values`. `compare` é uma lista
de pares `{left, right}` de colunas numéricas. Valores ausentes nos pares
comparados são divergências. Sem `compare`, a conciliação verifica presença.
`_merge` e `reconciliation_status` são nomes reservados nas operações relevantes.

## Fórmulas

O motor interpreta uma árvore sintática restrita, sem `eval`, imports, atributos,
indexação, código Python ou chamadas arbitrárias. Usa operações vetorizadas.

| Necessidade | Expressão |
| --- | --- |
| Saldo | `valor_aberto - coalesce(valor_recebido, 0)` |
| Percentual | `round(safe_divide(recebido, aberto) * 100, 2)` |
| Valor absoluto | `abs(diferenca)` |
| Condição | `where(saldo > 0, "aberto", "quitado")` |
| Coluna com espaços | `col("Valor Bruto") - col("Valor Serviço")` |
| Dias entre datas | `days_between(data_atual, vencimento)` |
| Nulos | `is_null(valor)` |
| Comprimento | `length(coalesce(cnpj, "")) == 14` |
| Busca literal | `contains(email, "@")` |
| Filtro composto | `valor > 0 and status == "ativo"` |

Divisão por zero ou denominador ausente produz nulo; `coalesce` permite definir
o tratamento desejado. Valores monetários usam os tipos numéricos do Pandas,
não um motor de precisão decimal. Arredondamento e tolerância devem ser
declarados e validados conforme a regra financeira de cada processo.

## Execução e integração

A API e o Automation Designer aceitam um `manifest_data` V3 revisado pelo mesmo
fluxo de criação de projeto. `/ai/analyze` aceita `runtime: declarative` para gerar
um rascunho V3 com origens, destinos e parâmetros. Inferências ficam pendentes de
confirmação; exportações com abas preservam seus nomes, mas seus datasets precisam
ser revisados. O padrão da API continua `external` para compatibilidade.
Na página MELLO AI, o V3 é o padrão das novas análises. A biblioteca e a importação
de YAML abrem um formulário próprio para entradas, tipos, leitura, fórmulas,
etapas e arquivos de saída. Validação e aprovação precedem a criação do projeto.
O launcher gerado importa o runtime local e lê `manifest.yaml` a cada execução.
Mover o launcher para outra instalação requer regenerá-lo ou instalar o runtime
no caminho correspondente. Alterar o YAML não exige regenerar a transformação.

O `Executor` lê o manifesto publicado em `manifests/` e chama diretamente o
motor em subprocesso, preservando timeout. O launcher local lê a cópia no
projeto; mantenha as duas cópias sincronizadas ao editar contratos manualmente.

Para testar um exemplo sem publicá-lo, a partir da raiz do MELLO BOT:

```powershell
python -m core.pipeline_engine --manifest examples/contracts/saldo_clientes.yaml --billing caminho/entrada.csv
```

Na CLI direta, a pasta atual é a pasta de trabalho do projeto e recebe
`data/output`. No Executor, ela é `project_path`.

O motor valida o contrato antes da leitura, registra contagem de linhas e duração
por etapa e identifica a etapa que falhou. Todas as transformações e gravações
temporárias precisam terminar antes da publicação das saídas. Uma falha nessas
fases preserva os outputs anteriores. Cada arquivo é substituído atomicamente;
a publicação do conjunto não é uma transação e pode ser parcial se uma troca
falhar (por exemplo, um Excel aberto bloqueando uma das saídas no Windows).
Uma trava do sistema operacional rejeita execuções simultâneas no mesmo projeto;
projetos diferentes podem executar em paralelo. A trava é liberada ao encerrar o
processo, inclusive após falhas.

## Evolução sem repetir templates

Implemente a operação uma vez em `core/pipeline_operations.py`, registre seus
parâmetros e valide os casos de negócio com testes. Novos contratos podem então
combiná-la com as demais operações. O catálogo de interpretação de prompts
permanece separado: reconhecer uma intenção não implica que ela já seja
executável. Contratos V3 consultam o registro de operações implementadas.

A normalização e a conciliação do template legado também usam `core.utils`,
eliminando as cópias dessas funções. O piloto V3 contém somente um launcher e um
contrato; suas transformações usam o motor compartilhado.

Consulte `examples/README.md` para regras e resultados dos modelos e
`reports/MIGRACAO_V3.md` para a comparação real e as medições de capacidade.

Projetos prontos também podem entrar no catálogo com `runtime: external`, sem
migrar suas regras para V3. Consulte `07_EXISTING_PROJECTS.md` para o fluxo de
cadastro por pasta/manifesto e o contrato de execução.
