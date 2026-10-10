# Biblioteca de contratos V3

Os seis YAMLs em `contracts/` são validados e aparecem na biblioteca do MELLO AI.
Abra um modelo, revise entradas, etapas e destinos, valide e aprove a criação.
Os testes `tests/test_v3_migration.py` executam as regras com dados sintéticos;
`tests/test_declarative_runtime.py` cobre saldo e conciliação monetária.

| Modelo | Parâmetros a revisar | Entrada de exemplo | Resultado esperado |
| --- | --- | --- | --- |
| saldo_clientes | nomes de colunas; tratamento de recebimento nulo; percentual | cliente A: aberto 100, recebido 40; A: aberto 50, recebido nulo | saldo total A = 110; percentual da primeira linha = 40%; divisão por zero produz nulo |
| conciliacao_notas | chaves SAP/Prefeitura; cardinalidade; tolerância; formatos e leitura | SAP NF 1 = 100; Prefeitura NF 1 = 100,005; Prefeitura NF 2 = 50 | NF 1 matched com tolerância 0,01; NF 2 right_only; NF repetida rejeitada por one_to_one |
| aging | vencimento/data_referencia; valor; faixas | referência 2026-10-10; vencimentos 2026-10-10, 2026-09-10, 2026-09-09 | nao_vencido, 1_30, 31_60; valor agrupado por faixa |
| consolidacao | sources; schema strict/union; cliente; soma | A: cliente a com valores 1 e 2; B: a=3 e b=4 | 4 linhas preservadas; resumo a=6, b=4 |
| validacao_cadastral | cliente_id; comprimento do CNPJ; presença de @; duplicidade | a único, CNPJ de 14 caracteres, email a@b; b repetido duas vezes | a apto; ambos os b pendentes; vazio e email ausente pendentes |
| sap_prefeitura_piloto | regra de presença por NF; soma de duplicidades; encoding e separadores | Prefeitura NF 1=10, NF 2 cancelada=20; SAP NF 1 em duas linhas 3+6, NF 4=7 | ausências NF 2 (+20) e NF 4 (-7); NF 1 só no diagnóstico monetário |

Entradas CSV dos exemplos usam `;` e ponto decimal, salvo o piloto, que declara
Latin-1, vírgula decimal e ponto de milhar. Datas do aging devem ser ISO
`AAAA-MM-DD`, com referência explícita por linha. Datas ausentes ou ilegíveis
impedem a execução. O cadastro verifica qualidade básica; não valida dígitos
verificadores do CNPJ, existência fiscal nem entregabilidade do email.

`consolidate` recebe a origem principal em `source` e as demais em
`parameters.sources`. `strict` exige as mesmas colunas e conserva as linhas,
incluindo duplicadas. `union` deve ser escolhido conscientemente quando há
schemas diferentes. `mark_duplicates` marca todas as ocorrências de uma chave
repetida. `select_columns` controla o schema final sem inferência pelo nome do arquivo.

O modelo genérico de conciliação monetária não incorpora automaticamente as
regras do piloto. Seu limite de um centavo é um exemplo e sua cardinalidade
exige notas únicas. O piloto agrupa duplicidades antes da conciliação e inclui
notas canceladas conforme a referência existente.

Para executar um contrato diretamente, use uma pasta de trabalho própria:

```powershell
python -m core.pipeline_engine --manifest C:/Users/felip/Mello_bot/examples/contracts/aging.yaml --titulos C:/dados/titulos.csv
```

Saídas vão para `data/output` da pasta atual. Pelo catálogo/API, o Executor usa a
pasta `project_path` e o contrato publicado em `manifests/`.
