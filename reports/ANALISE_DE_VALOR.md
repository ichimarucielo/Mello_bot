# MELLO BOT — análise de valor do MVP

Análise preparada em 10/10/2026. Resultados do piloto e de ensaios locais;
indicadores de produção e benefícios econômicos ainda precisam de coleta.

## Proposta de valor

O MELLO BOT transforma automações isoladas em um catálogo operável por contrato:
entradas conhecidas, execução padronizada, resultados conferíveis e histórico.
Contratos V3 combinam operações do motor compartilhado. Projetos Python prontos
entram por cadastro, preservando seu código. A criação assistida usa biblioteca
e regras locais; uma LLM não é requisito para a entrega desse MVP.

| Problema operacional | Entrega atual | Valor a acompanhar |
| --- | --- | --- |
| Cada script exige execução e conferência próprias | Interface, contrato de entradas/saídas e histórico comuns | Esforço humano por execução |
| Regras são repetidas entre projetos | Operações compartilhadas e seis contratos reutilizáveis | Tempo de criação e manutenção de rotinas |
| Automação pronta é difícil de disponibilizar para outros operadores | Cadastro por pasta/manifesto, com CLI e Python próprios | Tempo até a primeira execução aceita |
| Divergências exigem comparação manual | Conciliação por NF com diagnóstico de presença e valor | Tempo de triagem e fechamento das exceções |
| Mudanças no motor podem alterar resultados | Referência congelada, comparação e testes | Equivalência e defeitos detectados antes da entrega |

O histórico oferece rastreabilidade técnica. A identidade corporativa, as
permissões e a aprovação com evidência persistente ainda precisam de evolução;
esta análise não caracteriza o MVP como homologado para produção na Cielo.

## KPIs já medidos

Fontes: [métricas agregadas](value/metrics.json), [comparação real](pilot/comparison.json),
[perfil das entradas](pilot/input_profile.json) e [medições de capacidade](MIGRACAO_V3.md).
As análises abaixo usam apenas agregados; não reproduzem nomes ou identificadores de clientes.

| Indicador | Resultado | Como interpretar |
| --- | ---: | --- |
| Equivalência das exceções com a referência | 1.611 linhas, 11 campos; comparação passou | A migração preservou a regra de presença da referência técnica |
| Notas em comum | 623 NFs | Interseção após normalização e agrupamento |
| Cobertura da Prefeitura pelo SAP | 27,94% | 623 / 2.230 NFs únicas da Prefeitura |
| Cobertura do SAP pela Prefeitura | 99,36% | 623 / 627 NFs únicas do SAP |
| Concordância monetária nas notas em comum | 100% dentro de R$ 0,01 | 623 / 623; não considera notas ausentes |
| Notas só na Prefeitura | 1.607 | Inclui 1.588 com status Sim e 19 Cancelada |
| Notas só no SAP | 4 | Ausência na amostra da Prefeitura |
| Grupos de NF repetida no SAP | 163 | Repetições foram agrupadas e somadas antes do cruzamento |
| Redução de linhas após agrupamento do SAP | 29,15% | 885 → 627; 258 linhas a menos, preservando os valores somados |
| Concentração monetária das exceções ativas da Prefeitura | 87,98% em 10 NFs | Soma dos 10 maiores valores absolutos / soma absoluta das 1.588 exceções com status Sim |
| Tempo do piloto no motor | 0,366 s | Leitura, transformações e exportação; uma execução local |
| Redução de tempo no ensaio de saldo com 300 mil linhas | 35,16% | Mediana de 0,978 s → 0,634 s; duas repetições antes/depois |

As somas nominais das notas sem correspondência são **R$ 30.131.644,83 na
Prefeitura** e **R$ 101.848,76 no SAP**. No subconjunto com status Sim da
Prefeitura, a soma é R$ 30.011.905,90. São valores presentes nos arquivos,
não perdas comprovadas, valores recuperados, saldo contábil ou economia gerada.
Cancelamentos, período, filtros e abrangência das exportações afetam a leitura.

## Análises prontas para apresentação

### 1. Confiabilidade da migração

**Mensagem:** “O piloto migrou a conciliação de presença para um motor
compartilhado e reproduziu as 1.611 exceções da referência em todos os 11 campos.”

**Evidência:** hashes das entradas coincidem com o baseline, as 12 abas da
referência foram reproduzidas e as exceções V3 passaram na comparação. A
comparação usa ordenação canônica por tipo e NF e tolerância absoluta de 1e-8
nos campos numéricos. As 12 abas validam a referência; não foram todas migradas.

**Decisão apoiada:** continuar a migração de rotinas com um contrato e uma
referência por rotina. O resultado não substitui o aceite de negócio do responsável.

### 2. Cobertura assimétrica das fontes

**Mensagem:** “Quase todas as NFs do SAP aparecem na Prefeitura, mas pouco mais
de um quarto das NFs da Prefeitura aparece no SAP da amostra.”

**Leitura:** as coberturas de 99,36% e 27,94% respondem a perguntas diferentes.
Um indicador único de ‘taxa de conciliação’ esconderia essa assimetria. As 623
notas em comum não apresentam divergência acima de um centavo.

**Próxima análise de negócio:** conferir janela de emissão/lançamento, empresa,
tipo de documento, status e filtros de exportação das duas fontes. A assimetria
pode indicar diferença de recorte; a amostra não permite determinar sua causa.

### 3. Priorização da triagem por concentração de valor

**Mensagem:** “Nas exceções da Prefeitura com status Sim, apenas 10 NFs
concentram 87,98% do valor absoluto.”

**Leitura:** 10 / 1.588 = aproximadamente 0,63% das notas desse subconjunto.
Isso permite começar a investigação por uma lista curta, considerando também
prazo e criticidade. O ranking não identifica automaticamente irregularidade.

**Plano de ação:** revisar as 10 maiores exceções ativas, tratar as 19 notas
canceladas em uma fila própria e classificar motivos das demais. O relatório
agregado não expõe os clientes; os detalhes permanecem nos arquivos de saída
do piloto e devem ser acessados pelo responsável autorizado.

### 4. Tratamento correto de duplicidades

**Mensagem:** “O SAP tinha 885 linhas para 627 NFs únicas. A conciliação soma
essas linhas por nota, evitando comparar uma nota com múltiplas linhas isoladas.”

**Leitura:** há 163 grupos repetidos e 258 linhas adicionais em relação às NFs
únicas. Isso não demonstra duplicidade de cobrança: uma nota pode estar aberta
em itens diferentes. Eliminar linhas por `drop_duplicates` poderia remover valor.

**Decisão apoiada:** manter o agrupamento com soma para esse contrato e exigir
uma política explícita de duplicidade em cada nova rotina.

### 5. Desempenho e capacidade

**Mensagem:** “A otimização de agrupamento reduziu o tempo no ensaio de saldo
em 35,16% com 300 mil linhas. A conciliação de duas entradas de 300 mil linhas
foi executada em mediana de 3,259 segundos.”

**Evidência:** os picos do processo foram 117,97 MiB no saldo e 227,34 MiB na
conciliação. Duas conciliações concorrentes de 100 mil linhas por entrada em
projetos distintos concluíram em 3,39 s, incluindo inicialização. Cada caso teve
duas repetições e controle de resultado independente.

**Limite:** tempo de benchmark não é SLA nem redução de esforço humano. Os
schemas sintéticos são estreitos; grandes exports XLSX, mais workers, bases
mais largas e milhões de linhas ainda precisam de medição.

### 6. Reaproveitamento e entrada de projetos existentes

**Mensagem:** “O MVP oferece seis contratos reutilizáveis e permite cadastrar
automações Python prontas, mantendo seus scripts e ambientes.”

**Evidência:** os contratos incluem saldo, conciliação monetária, aging,
consolidação, qualidade cadastral e o piloto de presença. O cadastro externo
foi testado com inspeção sem execução, uploads, execução, interface, API e
remoção sem apagar a pasta original.

**Próxima medição:** registrar quanto tempo leva para integrar a primeira
automação real de outra equipe. O teste técnico não mede adoção nem economia
de manutenção; esses ganhos ainda precisam de observação operacional.

## KPIs para operação e gestão

O [catálogo de KPIs](CATALOGO_KPIS.md) define fórmulas, fontes, responsáveis,
cadência e metas propostas. A seleção inicial recomendada é:

1. Entregas completas e aceitas, separadas do sucesso técnico do subprocesso.
2. Tempo humano total por execução, incluindo triagem e retrabalho.
3. Cobertura por fonte e concordância monetária das notas em comum.
4. Backlog de exceções por prazo, motivo e concentração de valor.
5. Tempo de integração até a primeira execução aceita de um projeto pronto.

As metas do catálogo são hipóteses para um piloto operacional e precisam ser
acordadas com a equipe. Não representam desempenho já obtido em produção.

## Como demonstrar ganho de produtividade

Meça rotinas comparáveis antes e depois, com volume, escopo e complexidade
semelhantes. Para cada execução, registre minutos de preparação, operação,
revisão e tratamento de exceções. Separe tempo da máquina do tempo de trabalho.

```text
Horas liberadas/mês = Σ [execuções da rotina ×
    (minutos humanos antes − minutos humanos depois)] / 60

Capacidade equivalente = horas liberadas / horas produtivas mensais acordadas
```

Horas liberadas representam capacidade potencial. Conversão em benefício
monetário depende do custo-hora validado e de como essa capacidade será usada.
Não some como benefícios separados as mesmas horas de operação e de retrabalho.
Custos de desenvolvimento, suporte, infraestrutura, revisão e manutenção devem
ser registrados separadamente. Nenhum valor de economia foi estimado nesta análise.

## Roteiro de demonstração do MVP

1. Mostrar um contrato da biblioteca e revisar entradas, fórmula e destinos.
2. Executar o piloto e mostrar equivalência, cobertura por fonte e saídas.
3. Explicar a fila de exceções ativas, canceladas e exclusivas do SAP.
4. Mostrar o cadastro de uma automação Python pronta em ambiente de teste.
5. Mostrar histórico e evidências técnicas, distinguindo-os de aceite de negócio.
6. Fechar com os indicadores que serão coletados no piloto operacional.

**Texto executivo para reutilizar:**

> O MELLO BOT entrega uma base comum para operar automações novas e existentes.
> O piloto SAP × Prefeitura preservou os resultados de referência e tornou
> explícitas as regras de presença, valor e duplicidades. A aplicação já oferece
> contratos reutilizáveis, execução padronizada e histórico técnico, sem depender
> de uma LLM. O próximo ciclo deve medir ganho de produtividade, resolução de
> exceções e tempo de integração, enquanto os controles corporativos são preparados.

## Atualização das evidências

```powershell
python scripts/analyze_value.py
```

O comando atualiza `reports/value/metrics.json` a partir do piloto e dos
benchmarks existentes. Confere hashes da saída de exceções e do contrato,
unicidade das NFs, contagens por fonte e classificação monetária. Os textos
deste relatório devem ser revisados quando a amostra ou as medições mudarem.
Ele não lê o histórico local como produção nem calcula economia sem baseline.
