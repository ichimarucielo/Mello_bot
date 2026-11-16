# SAP × Prefeitura: agrupamento de estornos e substituições

Atualização de 16/11/2026. Revisão IA Quarteto:
`9735ab8aa1e07c32cddf8c6aec1c8e9afcde6771`.

## Entrega

- `estorno`: consolida as antigas FS10N Canceladas e FS10N Sem Prefeitura,
  incluindo os RV sem referência. Check e Painel usam o mesmo recorte documental.
- `substituição`: recebe as referências FS10N compostas somente por zeros ou
  `Diversos 0` e os registros ZSD008 sem Prefeitura, conforme as fontes da planilha.
- As abas redundantes FS10N Canceladas, RV sem referência e
  RV_Sem_Prefeitura_Ativa deixam a apresentação operacional. As bases técnicas
  continuam disponíveis no pipeline e os extratos completos são preservados.
- Linhas sem identificação documental permanecem em revisão e não são somadas
  como lançamentos de estorno. No Painel antigo havia uma linha desse tipo no
  grupo FS10N Sem Prefeitura.

O agrupamento atende à classificação solicitada pelo responsável. As quatro NFs
sem contrapartida identificada também entram em estorno; o processamento mantém
as datas recebidas e não infere a data ou a confirmação de sua compensação.

## Comparação com outubro

| Arquivo | estorno | substituição |
| --- | ---: | ---: |
| Check | 90 linhas FS10N | 22 linhas FS10N |
| Report | não se aplica | 18 linhas ZSD008 |
| Painel Geral | 90 linhas FS10N | 40 linhas das duas fontes |

O comparativo verificou igualdade de todas as demais abas e dos saldos da
conciliação. As três saídas foram exportadas e reabertas para conferir os nomes
e as quantidades. Lançamentos repetidos de origem são preservados.

Os 74 testes do IA Quarteto passaram, incluindo regras históricas, classificação
dos zeros, preservação de duplicidades e separação de linhas sem identificação.
Os 34 testes de integração do Mello passaram, cobrindo cadastro externo,
publicação auditável, entrada por pasta e serviço de execução.

## Atualização da máquina executora

Atualize `main` do IA Quarteto e `feature/upload-inteligente` do Mello. O manifesto
registra a revisão externa, mas não atualiza automaticamente seu checkout.
Confira `project_path` e a existência do `main.py` na máquina do serviço.
Os novos nomes aparecem em uma nova execução, sem regravar saídas históricas.
