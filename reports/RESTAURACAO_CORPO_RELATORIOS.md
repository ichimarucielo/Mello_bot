# Restauração do corpo financeiro de Check e Report

Concluída em 12/11/2026, usando exclusivamente Prefeitura, FS10N e ZSD008,
conforme instrução do usuário. Referências visuais: os dois arquivos de
`ia_quarteto-/data/resultado_esperado`, recebidos em `f470412`.

## Resultado

O IA Quarteto usa `--layout modelo` por padrão. O catálogo do Mello também
declara esse argumento explicitamente. A exportação técnica anterior permanece
disponível em `--layout tabular`; o cálculo de conciliação foi preservado.

- Check: 18 abas, incluindo todas as 12 seções do modelo esperado e os
  diagnósticos de conciliação. Abre em SAP x Prefeitura, com as seções financeiras
  visíveis. A aba auxiliar Sheet1 mantém seu papel técnico.
- Report: 16 abas, incluindo Análise por conta/plataforma, subtotais, SAP x
  Prefeitura, notas emitidas, setup, contratos e os blocos de histórico.
- Painel Geral: terceiro Excel com oito abas, KPIs, gráfico de diagnósticos,
  ranking de NFs para revisão, conciliação única por NF e movimento por conta.
  Reutiliza os diagnósticos canônicos do Check e Report. Ausências permanecem
  nulas; referências compostas não são associadas automaticamente a NFs.
  Na amostra, são 256 NFs únicas com alerta, sem somar categorias sobrepostas.
- Cores, bordas, mesclagens, imagens e organização financeira dos modelos
  foram preservadas. As fontes atuais substituem as linhas antigas.
- O subtotal de cada bloco respeita os agrupamentos mesclados. O campo F28 do
  modelo é E28, não o total de E28:E31; o teste final respeita essa diferença.
- Foram removidos os links externos e milhares de nomes obsoletos herdados dos
  modelos, que impediam a abertura normal no Excel depois da exportação.
- Fórmulas internas têm caches calculados a partir das fontes atuais e recálculo
  automático habilitado. Abertura e recálculo nativos foram verificados no Excel.
- O manifesto preserva hashes das fontes e do código e acrescenta o hash de cada
  modelo usado, a lista de pendências e a convenção de contagem das linhas de cada aba.

## Sem dados antigos apresentados como atuais

Somente os três arquivos autorizados alimentam o fechamento. Comparativo do mês
anterior, histórico de receita, reclassificações aprovadas e tributos sem regra
confirmada ficam pendentes ou `n.a.`. A aba BALANCETE mostra movimento FS10N por
conta, identificado como tal; não é um balancete de saldos inicial/final.

Produtos não previstos no mapeamento conta/plataforma do modelo são expostos na
aba Produtos_sem_mapeamento. A Análise separa faturamento classificado, Billing
recebido e valor sem mapeamento, sem apagar a diferença. Candidatos a cancelamento
não são tratados como confirmação fiscal automática.

Não há filtro de mês por nome de arquivo. Na amostra atual há múltiplos períodos;
as abas operacionais usam “Atual” e o recorte permanece não validado. A validação
estrita continua dependendo dos parâmetros de competência e critério de data.

## Verificação final

- 57 testes do IA Quarteto aprovados, incluindo as regras e referências congeladas.
- 32 testes de integração do Mello aprovados.
- Execução real pelo comando `core.run_automation`, com nomes de anexos arbitrários.
- Preservadas 113 exceções do Check e 254 ausências do Report na amostra de setembro.
- Excel nativo: abertura normal, nenhum erro de fórmula e valores recalculados
  compatíveis com os caches nas células conferidas.
- Prévia visual revisada para Check, as duas partes da Análise do Report e o Painel Geral.

Evidência agregada: [pilot/ia_quarteto_model_restored.json](pilot/ia_quarteto_model_restored.json).
Os arquivos de entrega são cópias dos artefatos publicados, com os mesmos hashes.
Os modelos de referência e os arquivos de entrada originais não foram sobrescritos.

Esta restauração não representa aceite fiscal ou aprovação de negócio.
Código do IA Quarteto publicado em `78970e51c29154642f6c94bf4212dffc6a306e34`
na branch `main`. O catálogo do Mello aponta para essa revisão e declara as três
saídas. A integração e as evidências são publicadas em `feature/upload-inteligente`.
