# Cadastro de automações existentes

A arquitetura tem dois caminhos: contratos V3 executam o motor compartilhado;
projetos já implementados usam `runtime: external` e executam seu próprio
script. O cadastro não passa pelo scaffolder e não copia nem altera o projeto.

## Fluxo no MVP

Em **Administração → Cadastrar automação existente**, informe:

1. ID, nome, descrição e pasta do projeto disponível no computador do MELLO.
2. Script Python relativo à pasta, por exemplo `src/main.py`.
3. Argumentos fixos, entradas e respectivos argumentos CLI.
4. Saídas esperadas, pasta relativa de saída e timeout.
5. Opcionalmente, caminho absoluto do Python de um ambiente já preparado.

Também é possível importar um YAML. O exemplo `examples/external_project.yaml`
mostra todos esses campos. Inspecione o contrato, confira o YAML exibido e
aprove o cadastro. Depois abra **Projetos → Executar**. O catálogo, histórico,
uploads, diagnóstico e downloads usam os mesmos fluxos da plataforma.

A inspeção verifica existência da pasta/script, sintaxe Python e contrato de
entradas/saídas. Mostra arquivos de dependências encontrados e o hash do
entrypoint na resposta da API. Não importa nem executa o script, não instala
dependências e não comprova que a CLI funciona. A primeira execução com entradas
representativas confirma essa compatibilidade.

O cadastro publica somente `manifests/<id>.yaml`, com `project_origin: existing`.
Um ID já cadastrado é rejeitado. Remover esse cadastro preserva a pasta original,
seus scripts, dependências e resultados. Projetos criados pela plataforma mantêm
`project_origin: managed` e seu fluxo de exclusão existente.

## Contrato de execução

O comando é construído como uma lista de argumentos, sem shell:

```text
<python_executable ou Python do MELLO> <entrypoint.script> <entrypoint.arguments>
    <argumento da entrada> <caminho absoluto do arquivo enviado> ...
```

O diretório de trabalho é `project_path`. O script precisa aceitar os argumentos
declarados, retornar código zero no sucesso e criar os arquivos de `outputs`
dentro de `output_folder`. Não precisa conhecer o motor V3 nem devolver JSON.
Os arquivos de entrada suportados no MVP são CSV e XLSX. Um projeto sem uploads
declara `required_files: []`.

Os uploads de projetos cadastrados são associados somente às entradas desse
projeto, por extensão e colunas. Se houver schemas iguais, use o ID da entrada
como nome do arquivo, por exemplo `billing.xlsx`; ambiguidades são rejeitadas.
Arquivos ausentes ou duplicados são rejeitados antes da execução. A execução
usa a extensão efetivamente enviada, inclusive quando o contrato aceita CSV e XLSX.

Dependências devem estar preparadas no Python selecionado. Se a automação usa
uma CLI incompatível, um pequeno adapter dentro do próprio projeto pode receber
os argumentos da plataforma e chamar suas funções existentes. O MVP não gera
esse adapter automaticamente nem importa pacotes ZIP, containers, executáveis
genéricos ou fluxos Power Automate.

## API

- `POST /projects/external/inspect`: recebe `{"manifest_data": {...}}` e retorna
  contrato normalizado, caminhos, hash, checks e limitações.
- `POST /projects/external`: recebe o mesmo contrato e `"approved": true`.
  Retorna 201 no cadastro, 409 para aprovação ausente/ID existente e 422 para
  contrato ou caminhos inválidos.

O caminho informado deve existir no host da API, não apenas no computador do
navegador. Depois do cadastro, os endpoints de execução existentes continuam
sendo usados. A aprovação do formulário representa revisão do contrato;
autenticação e homologação corporativa continuam pertencendo à implantação.

Os testes em `tests/test_external_projects.py` cobrem inspeção sem execução,
preservação dos arquivos originais, cadastro, conflitos, execução com Python e
argumentos próprios, uploads, API, interface e remoção somente do catálogo.
