# Catálogo de KPIs do MELLO BOT

Este catálogo é uma especificação de medição, não um dashboard já implementado.
As métricas do piloto estão em `value/metrics.json`; metas abaixo são propostas
para pactuação, e não resultados obtidos. Granularidade: rotina, execução e mês.

## Indicadores e definições

| KPI | Fórmula e população | Fonte disponível / coleta necessária | Responsável e cadência |
| --- | --- | --- | --- |
| 1. Sucesso técnico | Execuções terminais com status success / todas as execuções terminais | Histórico: status, project_id, execution_id. Normalizar status legados; excluir pending/running; reportar N | Operação; semanal |
| 2. Entrega completa e aceita | Execuções com todos os outputs previstos e aceite de negócio / execuções terminais | Histórico registra outputs encontrados; falta snapshot de outputs esperados e evento de aceite. Status success sozinho não comprova entrega completa | Dono da rotina; semanal |
| 3. Tempo de execução p50/p95 | Percentis das durações válidas, por rotina e faixa de volume; sucesso e falha separados | Histórico: duration_seconds. Registrar volume e runtime por execução; p95 só após amostra suficiente, inicialmente N ≥ 30 | Engenharia; semanal |
| 4. Esforço humano por execução | Minutos de preparação + operação + revisão + exceções + retrabalho | Coleta antes/depois pelo operador; o tempo de subprocesso não substitui esse dado | Operação; por execução |
| 5. Capacidade liberada mensal | Σ execuções × diferença de esforço humano antes/depois / 60 | KPI 4 e frequência real; comparar mesma rotina, escopo e complexidade | Gestão; mensal |
| 6. Cobertura de conciliação por fonte | NFs em comum / NFs válidas únicas de cada fonte; dois indicadores | Diagnóstico e perfil do piloto; para produção, guardar agregados por execução e contrato | Dono da conciliação; por execução |
| 7. Concordância monetária em comum | NFs comuns com diferença dentro da tolerância / total de NFs comuns | Diagnóstico V3; tolerância do contrato. Nunca dividir por notas exclusivas | Dono da conciliação; por execução |
| 8. Qualidade das chaves | Linhas com chave inválida / linhas de entrada; NFs repetidas reportadas separadamente | Perfil inicial disponível; persistir métricas de qualidade e política de duplicidade por execução | Qualidade de dados; semanal |
| 9. Backlog e tempo de resolução | Exceções abertas por faixa de prazo; mediana de fechamento − abertura | Criar ID estável da exceção, datas, responsável, motivo e estado de atendimento. A saída CSV atual é uma fotografia, não uma fila persistente | Dono da rotina; semanal |
| 10. Concentração para triagem | Soma dos N maiores valores absolutos / soma absoluta da população elegível | Saída do piloto; segmentar status, fonte e moeda. N=10 no relatório; valor não é perda comprovada | Dono da conciliação; por execução |
| 11. Tempo de integração de projeto | Data da primeira execução aceita − início do cadastro; também medir horas de trabalho | Registrar eventos de início, cadastro, execução e aceite. A inspeção estática não equivale a integração concluída | Engenharia e dono; por projeto |
| 12. Adoção de contratos reutilizáveis | Novas rotinas derivadas de modelo validado / novas rotinas elegíveis | Biblioteca existe; falta persistir modelo/versão de origem e classificar elegibilidade | Engenharia; mensal |
| 13. Uso operacional | Rotinas com ≥1 execução real aceita no mês / rotinas liberadas para operação | Histórico mais marcação de ambiente e liberação. Excluir testes, benchmarks e demonstrações | Gestão; mensal |
| 14. Equivalência de migração | Migrações aprovadas sem diferença injustificada / migrações avaliadas; mostrar N | Comparador do piloto e aceite por rotina; documentar diferenças autorizadas em nova referência | Engenharia e dono; por migração |

## Regras de cálculo

- Denominador zero produz **não aplicável**, nunca 0% ou 100% automático.
- Identificar execuções por `execution_id` e revisar colisões antes de consolidar.
  Novas execuções usam timestamp com UUID. Registros legados usam somente segundos
  e ainda precisam de revisão de possíveis colisões antes de consolidar o histórico.
- Comparar janelas fechadas e explicitar período, fuso e quantidade de observações.
- Separar execuções de produção, homologação, demonstração e teste. O histórico
  local deste workspace não foi usado para estimar indicadores de produção.
- Guardar versão/hash do contrato e inputs/outputs esperados da execução. Usar o
  manifesto atual para avaliar um histórico antigo pode mudar o denominador.
- Para cobertura, usar NFs válidas únicas após a política de agrupamento. Para
  qualidade da entrada, usar linhas brutas. Não misturar esses denominadores.
- Nulos em valores comparados seguem a regra do contrato; no V3 são divergência.
- Não somar moedas diferentes nem extrapolar um recorte de arquivos para a
  empresa inteira. Diferenciar valor sem correspondência de perda financeira.
- Reexecuções contam como tentativas técnicas; medir entrega por ciclo de negócio
  exige um `business_run_id` para não inflar sucesso, volume e produtividade.

## Metas propostas para um piloto operacional

| Objetivo | Critério proposto | Como validar |
| --- | --- | --- |
| Preservar regra de negócio | Toda rotina migrada tem referência, comparação e aceite do dono | Gate por rotina; divergência injustificada impede aceite |
| Entregar arquivos completos | 100% das execuções classificadas como entrega aceita têm todos os outputs previstos | Indicador 2, distinto de status técnico |
| Liberar capacidade | Reduzir ao menos 30% do esforço humano mediano em uma rotina elegível | Baseline comparável e coleta por pelo menos 4 semanas; meta a negociar |
| Padronizar entrada de projetos | Medir as primeiras 3 integrações reais e estabelecer meta depois | Indicador 11; não prometer prazo antes desse baseline |
| Priorizar exceções | Toda exceção relevante recebe responsável e motivo de triagem | Indicador 9 após implementar a fila persistente |
| Demonstrar capacidade | Cumprir o volume representativo e a janela definidos para cada rotina | Ensaios próprios incluindo leitura e exports reais; sem SLA universal |

## Análises recorrentes prontas para especificar no dashboard

| Visão | Cortes | Pergunta de gestão | Decisão apoiada |
| --- | --- | --- | --- |
| Operação semanal | Rotina, runtime, status, outputs completos | O que foi entregue e o que exige intervenção? | Tratar falhas e entregas incompletas |
| Desempenho | Faixa de linhas, leitura, etapas, exportação, p50/p95 | O gargalo é a fonte, a transformação ou a saída? | Direcionar otimização conforme a etapa medida |
| Conciliação | Fonte, presença, valor, status fiscal, período | A divergência é ausência, valor ou recorte diferente? | Confirmar escopo e encaminhar a investigação |
| Pareto de exceções | Motivo, responsável, idade e valor absoluto | Qual fila pequena concentra maior carga de análise? | Priorizar sem transformar valor em perda presumida |
| Produtividade | Minutos humanos antes/depois, frequência, retrabalho | Houve capacidade liberada em rotinas comparáveis? | Documentar o ganho operacional |
| Portfólio | Projetos prontos, V3, elegibilidade, origem do modelo | Onde o reaproveitamento está acontecendo? | Escolher a próxima rotina a integrar ou migrar |

As narrativas preenchidas com o piloto estão em `ANALISE_DE_VALOR.md`. As visões
recorrentes acima dependem da coleta indicada e não estão automaticamente
disponíveis na interface atual.
