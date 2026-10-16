# Análise da consolidação do MELLO BOT

Consolidação concluída em 10/10/2026, na ordem solicitada. Referência anterior:
commit `63782fc`. As alterações permanecem no workspace para revisão.

## Resultado

O projeto ficou menor e passou a ter um caminho comum de execução para a
interface e a API. Regras de transformação deixaram os templates e passaram
para operações do motor V3. A compatibilidade com pedidos e projetos antigos
ficou concentrada em adaptadores explícitos.

| Medida estrutural | Antes | Depois | Significado |
| --- | --- | --- | --- |
| Código de produção em core, frontend, api, templates e projects | 10.822 linhas | 9.674 linhas | 1.148 linhas a menos, aproximadamente 10,6% |
| Arquivo principal da interface | 1.852 linhas | 106 linhas | Navegação separada das telas |
| Renderizador de projetos | 266 linhas | 83 linhas | Geração de launchers e documentação, sem regras embutidas |
| Templates com lógica própria | 9 | 0 | Operações e exports passam pelo runtime compartilhado |
| Extração explícita de chaves | Duas implementações | Uma implementação | Resolver e interpretador usam o mesmo parser |
| README | 856 linhas | 172 linhas | Documentação operacional e referências para o detalhe |
| Entradas no requirements principal | 76 pacotes explícitos | Inclusão de perfil com 10 dependências diretas | Transitivas continuam sendo resolvidas pelos pacotes principais |

As contagens incluem comentários e linhas vazias. Dividir telas apenas move
código; a redução líquida acima considera os novos módulos e adaptadores.
Fonte: `cleanup/structure.json`. Quantidade de linhas não mede qualidade isoladamente.

## 1. Resíduos e código abandonado

- Banco SQLite, resultado operacional XLSX, saída de testes e arquivo `python`
  contendo um erro foram retirados do índice Git, preservando os arquivos locais.
- O `.gitignore` passou a cobrir bancos, outputs de projetos e temporários.
- Foi removida a função solta `generate_project_script`, que chamava um método
  inexistente do renderizador. O método de scaffold sem uso também foi retirado.
- O `main.py` agora recebe o arquivo por argumento, sem caminho pessoal fixo.
- Foi removida uma impressão de debug no carregamento de solicitações.

A limpeza altera o estado atual do versionamento; não reescreve commits antigos.

## 2. Dependências

Os perfis agora distinguem motor, API, interface, desenvolvimento, relatórios e
teste opcional de SharePoint. O perfil padrão deixou de instalar explicitamente
SDK de IA, drivers PostgreSQL, Jinja2 e pacotes transitivos sem import no código
principal. O freeze anterior permanece como evidência histórica.

O Dockerfile inclui o arquivo de dependências do motor, contratos e projetos
gerados. Inputs e logs são criados na imagem, dispensando pastas ignoradas que
não existem em um checkout novo. A imagem não foi construída nesta rodada.

Os testes utilizaram o ambiente disponível; não foi feita uma reinstalação limpa
dos perfis nem uma nova resolução completa das dependências transitivas.

## 3. Interface e execução

Foram separados módulos de visão geral, designer, histórico, solicitações,
projetos, outputs, administração, diagnóstico e execução. Tema e componentes
comuns também ficam separados. O arquivo de navegação conserva as páginas e
o estado de sessão, incluindo a revisão V3 já existente.

`ExecutionService` recebe execuções da interface, uploads HTTP, inputs armazenados
e processamento em background. Todos convergem para o mesmo caminho de execução,
verificação de outputs e histórico no Orchestrator. Uploads de contratos V3
passam a ser resolvidos dentro do projeto escolhido, usando os caminhos e
extensões efetivamente enviados.

Saídas obrigatórias ausentes produzem status failed, registrado no histórico.
Os IDs novos combinam timestamp e UUID para evitar sobrescrita entre execuções
criadas no mesmo segundo. A rota assíncrona de upload delega a execução ao pool
de threads em vez de bloquear diretamente o event loop.

## 4. Interpretação dos pedidos

A identificação de uma cláusula explícita de chaves, sua separação, preservação
de nomes conhecidos e interrupção antes de outra operação foi unificada em
`core/request_parser.py`. Os dois consumidores agora aplicam a mesma regra.

O serviço utilizado pelo MVP se chama `RuleBasedAIService`; `MockAIService`
permanece como alias para compatibilidade. Não foi acrescentada uma LLM.
Os testes existentes preservam pedidos genéricos, múltiplas chaves, perfis,
agrupamentos opcionais e perguntas quando faltam decisões.

## 5. Migração e retirada dos templates

Os padrões genérico, consolidação, Power BI e conciliação passam por um adaptador
que compila sua configuração para V3. Regras de antifraude e relatórios de
validação foram preservadas como operações compartilhadas; ambos exigem regras
explícitas. Os antigos CLIs desses dois templates tinham recursão incorreta no
parser, portanto a referência utilizada foi a função de negócio existente.

Os templates avulsos de join, filtro e agregação foram retirados; esses usos
passam a ser expressos por operações explícitas. A comparação verifica cenários
definidos, sem presumir equivalência de todas as combinações de parâmetros.
Agregação V3 conserva grupos nulos e valores totalmente ausentes conforme seu
contrato; isso difere de alguns defaults antigos e requer revisão ao converter
uma rotina específica com esses casos.

Os dois projetos gerados implementados no checkout foram migrados para V3:

- `antifraude`: a implementação real era uma comparação FBL5N por todas as
  colunas comuns. O manifesto publicado divergente foi sincronizado com essa
  implementação. O ID histórico permanece; não se trata de classificação de fraude.
- `comparacao_zsd008_periodos`: preservada a comparação por todas as colunas
  comuns, com saídas de conciliados e divergências e leitura CSV Latin-1.

Esses projetos preservam a regra anterior, inclusive suas limitações. A migração
não implementa todos os objetivos presentes em suas descrições e não muda
automaticamente sua chave para NF. O piloto SAP × Prefeitura continua sendo a
rotina específica de presença por NF, com sua política de agrupamento.

Sete manifestos que apontavam para projetos não implementados foram movidos para
`examples/legacy_drafts/`. Projetos Python externos com lógica própria continuam
no runtime externo, como previsto pela arquitetura de integração; não foram
reescritos nem substituídos por inferência.

## Evidências de verificação

| Verificação | Resultado |
| --- | --- |
| Suíte completa após a migração e centralização | 220 testes aprovados; 1 integração opcional ignorada |
| Geração de projetos e READMEs após a simplificação final | 23 testes aprovados |
| Comparação com padrões e projetos do commit anterior | 22 casos aprovados |
| Piloto com os arquivos reais fornecidos | 1.611 exceções equivalentes em todos os 11 campos |
| Integridade das entradas reais | Hashes conferidos pela validação do piloto |
| Métricas agregadas de valor | Recalculadas; equivalência e coerência das fontes conferidas |

A comparação dos padrões cobre células, quantidade de linhas, nomes de colunas,
abas, duplicidades, chaves nulas, regras de classificação e relatórios. O script
recupera a referência imutável pelo Git; não mantém cópias de código legado no
runtime. Fontes: `cleanup/pattern_equivalence.json` e `pilot/comparison.json`.

## Avaliação do valor e limites

O ganho comprovado nesta rodada é de manutenção: menos código repetido, menos
caminhos de execução e um catálogo que diferencia projetos de rascunhos. A
redução de linhas e os testes sustentam esse resultado estrutural. Não foi
medida economia monetária nem ganho de produtividade humana.

Ainda há complexidade relevante no interpretador de pedidos (1.256 linhas) e na
tela de revisão do designer. Agora estão isolados, mas reduzir suas regras exige
casos de negócio representativos. O adaptador de padrões antigos também permanece
necessário para compatibilidade; novas rotinas devem preferir contratos V3 explícitos.

Pandas continua em memória, o background não possui fila persistente e a
publicação de vários arquivos não é transacional. A verificação de outputs
confere arquivos presentes; não comprova aceite de negócio nem, para um projeto
externo arbitrário, a origem de cada arquivo em uma execução nova. Autenticação,
retenção, contexto por execução e homologação corporativa continuam pendentes.

Não há evidência de melhora de throughput ou memória causada por esta limpeza.
Os benchmarks anteriores permanecem válidos apenas para seus cenários medidos.

## Reproduzir

```powershell
python -m pytest -q
python scripts/verify_pattern_migration.py
python scripts/validate_real_pilot.py --reference-root C:/caminho/ia_quarteto-
python scripts/analyze_value.py
```

Instale `requirements-dev.txt` para a suíte. A validação real requer o projeto e
os arquivos de referência no computador autorizado. Nenhum dado bruto foi
adicionado ao versionamento nesta consolidação.
