# Integração do IA Quarteto atualizado

Estado atual (15/11/2026): [integração operacional 7c0fd64](ATUALIZACAO_IA_QUARTETO_7c0fd64.md).
As seções abaixo são evidência histórica da integração de 12/11/2026.

A restauração posterior do esqueleto financeiro está documentada em
[RESTAURACAO_CORPO_RELATORIOS.md](RESTAURACAO_CORPO_RELATORIOS.md). As contagens
de abas abaixo registram a integração tabular anterior; o layout financeiro
restaurado entrega 18 abas no Check, 16 no Report e oito no novo Painel Geral.

Validação em 12/11/2026. Código externo: repositório `ia_quarteto-`,
commit `40fa0fe`, já sincronizado com `origin/main`. O checkout do Mello foi
atualizado por fast-forward até `5cb0277`, preservando as mudanças ValidaAI,
os logs de retorno ao Power Apps e as telas de qualidade recebidas do GitHub.
Arquivos não versionados existentes no IA Quarteto não foram alterados.

## Mudança de contrato

O novo IA Quarteto retorna caminhos de relatórios em uma publicação exclusiva,
acompanhada de `manifest.json`. A integração anterior conferia apenas a presença
dos Excel em `data/output`, onde permanecem arquivos históricos. Isso deixou de
ser evidência da execução atual.

O protocolo opt-in `python_return_paths_v1` chama `main(argv)` no subprocesso do
projeto externo. Exige os outputs declarados em uma única subpasta da raiz de
saídas e verifica `status`, `run_id` e os hashes dos Excel no manifesto. Não
seleciona a pasta mais recente no disco nem reutiliza os Excel da raiz.

A pasta efetivamente retornada e o manifesto são persistidos no histórico e
devolvidos no `execution_result.json`. Interface, API de outputs por execução,
CLI e diagnóstico respeitam a pasta publicada. Downloads históricos têm rota
própria: `/executions/{execution_id}/outputs/{file_name}`.

## Entradas

O manifesto do catálogo acompanha os campos mínimos atuais: Prefeitura com NF,
tomador, valor e situação; FS10N com referência, tipo e montante; Billing com as
16 colunas do Report. A busca de cabeçalho da FS10N cobre as primeiras 20 linhas,
tanto na identificação da solicitação quanto na validação de upload. Nomes
arbitrários e prefixos de solicitação não são usados como identidade das fontes.

Foi corrigida também a reexecução da pasta de solicitação: o resultado
`execution_result.json`, escrito pelo próprio CLI, não é tratado como novo input.

## Validação

- Suíte completa: 259 testes aprovados e uma integração opcional ignorada.
- Oito testes novos exercitam publicação externa no subprocesso, rejeição de
  outputs antigos em falhas, divergência de hash, recuperação de publicação
  histórica pela API, cabeçalho deslocado e revalidação da mesma solicitação.
- Execução real pelo CLI do Mello com cópias dos três extratos de setembro,
  renomeadas para `12-anexo-A.csv`, `12-anexo-B.xlsx` e `12-anexo-C.xlsx`.
- Check: 10 abas, 113 linhas em `Excecoes`.
- Report: 9 abas, 254 linhas em `Nao_Conciliadas`.
- Manifesto da publicação conferido; hashes dos dois Excel verificados.
- Pasta persistida no histórico, listagem e download por execução conferidos.

As contagens também correspondem aos controles de setembro documentados no
projeto externo. Esta rodada não substitui uma revisão independente de cada
valor ou o aceite fiscal do fechamento. A evidência agregada está em
[pilot/ia_quarteto_updated.json](pilot/ia_quarteto_updated.json).

## Operação

O comando do Desktop continua:

```text
-m core.run_automation --project ia_quarteto --input-dir "C:\dev\mello_execucao_%ExecucaoID%"
```

A pasta de trabalho é a raiz do Mello/ValidaAI. Atualize os dois repositórios;
o caminho padrão do externo é `../ia_quarteto-`. Se o checkout na máquina
corporativa tiver outro nome, ajuste `project_path` no manifesto do catálogo.
O externo usa o mesmo interpretador do executor, salvo configuração explícita
de `python_executable`. Suas dependências continuam no requirements do próprio
projeto; não foi executada uma instalação limpa nesta rodada.

Sem parâmetros explícitos de competência e critério de data, o período não é
validado. O manifesto do externo informa `generated` e aceite de negócio
`pending`. Publicação técnica não representa fechamento aprovado. O envio das
saídas ao OneDrive e as atualizações de status do fluxo corporativo continuam
dependendo das ações configuradas no Power Automate; não foram operados daqui.
