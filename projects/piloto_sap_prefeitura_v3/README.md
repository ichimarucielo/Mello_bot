# Piloto SAP × Prefeitura

Regra da referência IA Quarteto: ausência por NF; somar duplicidades; incluir canceladas; excluir NF vazia/nan/none/0. Diferenças monetárias ficam em diagnóstico separado. FS10N não participa desta conciliação de presença.

## Entradas

- `prefeitura`: prefeitura (csv)
- `sap`: sap (xlsx)

## Saídas

- `nao_conciliadas.csv`
- `diagnostico_valores.csv`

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
