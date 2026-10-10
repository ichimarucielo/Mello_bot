# Migração V3 — evidências e limites

## Piloto com arquivos reais

Contrato: `examples/contracts/sap_prefeitura_piloto.yaml`, publicado também em
`manifests/piloto_sap_prefeitura_v3.yaml`. Projeto criado em
`projects/piloto_sap_prefeitura_v3`, com launcher, manifesto e README.

Foram usados os três arquivos fornecidos no IA Quarteto. Os hashes coincidem
com o baseline existente (`tests/fixtures/baseline.json`, commit efce495), e as
12 abas da referência reproduzida coincidem com seus fingerprints. Isso valida
a referência técnica existente; não representa um novo aceite contábil humano.
O FS10N participa dessa verificação, mas sua lógica financeira não foi migrada.

A Prefeitura tem 2.230 linhas e 2.230 NFs únicas. O ZSD008 tem 885 linhas,
627 NFs únicas e 163 grupos de NF repetida. A regra revisada no código da
referência agrupa por NF, soma os valores e compara presença. Notas canceladas
continuam incluídas. Diferenças monetárias não mudam uma correspondência em
ausência; o piloto as exporta separadamente, com tolerância declarada de 0,01.

O motor V3 produziu as mesmas 1.611 exceções. A comparação confere todos os 11
campos, ordenados por tipo e NF, normaliza apenas representação textual de NF
e usa tolerância absoluta de 1e-8 nos três campos numéricos. Nenhuma linha foi
excluída da comparação. O relatório guarda hashes das entradas, contrato,
baseline e saída, além das métricas de cada etapa.

- `pilot/input_profile.json`: perfis, hashes e checks das 12 abas.
- `pilot/comparison.json`: comparação das exceções e métricas do piloto.
- `../projects/piloto_sap_prefeitura_v3/data/output/nao_conciliadas.csv`: exceções.
- `../projects/piloto_sap_prefeitura_v3/data/output/diagnostico_valores.csv`: presença e diferenças monetárias.

Os CSVs reais ficam ignorados pelo Git. Os arquivos originais e o projeto IA
Quarteto foram somente lidos. O piloto não substitui os workbooks originais nem
as demais rotinas do IA Quarteto. Seu formato de saída é CSV, explicitado no contrato.

Reprodução, a partir da raiz do MELLO BOT com suas dependências instaladas:

```powershell
python scripts/profile_pilot_inputs.py --reference-root C:/Users/felip/ia_quarteto- --output reports/pilot/input_profile.json
python scripts/validate_real_pilot.py --reference-root C:/Users/felip/ia_quarteto-
```

O comparador interrompe a migração se os hashes das entradas ou o fingerprint
da referência mudarem. Alterações de regra precisam de uma referência revisada.

## Interface e manutenção

A página MELLO AI tem biblioteca, importação de YAML e formulário V3 próprio.
Entradas preservam tipos e opções de leitura; etapas preservam fontes, destinos,
fórmulas, parâmetros aninhados, descrição e confiança. O mesmo formulário valida
e publica somente contratos aprovados. A API de análise aceita o runtime V3;
rascunhos de linguagem natural deixam suas regras pendentes de revisão, incluindo
o dataset destinado a cada aba. A API mantém o padrão legado para consumidores antigos.

O piloto executa o motor compartilhado, sem transformações copiadas para seu
launcher. As cópias de normalização e conciliação do template legado foram
substituídas por `core.utils`, preservando sua compatibilidade. Outros templates
ainda precisam migrar por rotina e referência; não foram eliminados antecipadamente.

## Capacidade medida

Python 3.12.14, Pandas 3.0.6, Windows 11, 16 CPUs lógicas. Cada medição usa um
processo novo, duas repetições e saída validada contra um controle independente.
Tempo inclui leitura CSV, transformações e exportação; exclui geração sintética
e imports. Pico de memória inclui imports, geração e validação do processo.

| Saldo + agrupamento em 10 mil clientes + exportação | Antes (mediana s) | Depois (mediana s) | Pico depois (MiB) |
| --- | ---: | ---: | ---: |
| 10 mil linhas | 0,461 | 0,048 | 92,48 |
| 100 mil linhas | 0,613 | 0,208 | 103,12 |
| 300 mil linhas | 0,978 | 0,634 | 117,97 |

A agregação deixou de chamar uma função Python para cada grupo e usa reduções
vetorizadas do Pandas. Cálculos adicionam colunas com cópia rasa, preservando
as ramificações. Referências de intermediários são liberadas após o último uso.
No caso de 300 mil linhas, o tempo mediano caiu aproximadamente 35%.

| Conciliação externa, 75% das NFs em comum, comparação de valores e exportação | Mediana s | Pico (MiB) |
| --- | ---: | ---: |
| Duas entradas de 100 mil linhas cada | 0,846 | 152,51 |
| Duas entradas de 300 mil linhas cada | 3,259 | 227,34 |

Duas execuções de saldo de 100 mil linhas em projetos separados concluíram em
3,02 s de parede, incluindo inicialização dos processos. Duas conciliações de
100 mil linhas por entrada concluíram em 3,39 s. A soma dos picos individuais
dessas conciliações foi 303,04 MiB; é um limite superior, não uma amostra da
memória simultânea. A trava por projeto rejeita publicação concorrente no mesmo
destino e se libera em caso de encerramento do processo.

Dados completos e método: `benchmarks/before.json`, `after.json`, `reconcile.json`.

```powershell
python scripts/benchmark_pipeline.py --output reports/benchmarks/after.json
python scripts/benchmark_reconciliation.py
```

Essas medições comprovam os volumes e schemas testados neste computador.
Não definem um teto seguro universal: planilhas largas, exports XLSX grandes,
junções muitos-para-muitos, mais de dois workers e milhões de linhas ainda
precisam de ensaios próprios. O motor continua em memória com Pandas, e os
resultados aguardando exportação também permanecem em memória. Publicação de
vários arquivos não é uma transação única.

## Validação

A suíte completa passou com 193 testes e um teste de SharePoint ignorado por
ser uma integração opcional. Inclui regressões dos templates legados, revisão
da interface V3, parâmetros aninhados, regras dos modelos, abas, trava e
cenários sintéticos do piloto. O comparador real também passou.
