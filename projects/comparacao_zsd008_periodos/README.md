# Comparacao ZSD008 entre Periodos

Recebo diariamente dois documentos:
zsd008 SAP faturamento da stelo xslx
prefeitura csv
Preciso que todas as nfs estejam presentes na prefeitura, as que não tiverem tem que ser dadas como divergencia em um nova pagina.
Ou seja, 2 paginas:
1 - Divergentes, não conciliadas
2 - Conciliadas, geral
a referencia é a prefeitura.
Migração técnica: preserva o cruzamento por todas as colunas comuns do script anterior; não implementa os demais objetivos descritos.

## Entradas

- `zsd008`: ZSD008 (xlsx)
- `prefeitura_nfse`: Prefeitura NFS-e (csv)

## Saídas

- `conciliacao.xlsx`
- `divergencias.xlsx`

## Execução

Execute a partir desta pasta com o runtime MELLO BOT instalado:

```bash
python src/main.py --help
```

O contrato V3 em `manifest.yaml` declara as transformações. O entrypoint é um
launcher do motor compartilhado; não implemente regras nele. A execução pela
plataforma usa o manifesto publicado em `manifests/`. Mantenha as duas cópias
sincronizadas ao editar manualmente.

Valide colunas, tipos, cardinalidade, fórmulas e resultados com arquivos reais
antes de produção. Cada saída requer um export explícito. O histórico registra
contagens e duração das etapas quando a execução ocorre pela plataforma.
