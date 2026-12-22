# Homologação técnica · rc.1

## Escopo local

Windows e Python 3.12.14. As bases foram dc1698e do Mello e 9735ab8 do Quarteto. O motor compatível é 649a175. Cada projeto usa o seu ambiente. Os testes usaram dados sintéticos.

| Ensaio | Resultado observado |
|---|---|
| Mello original | 284 passaram e SharePoint ignorado |
| Mello com piloto | 288 passaram e SharePoint ignorado |
| Quarteto | 54 de 77 passaram no recorte sintético, incluindo 3 novos |
| Entradas | Ausência, formato inválido, cabeçalho incorreto e data insuficiente bloqueados |
| Exatidão e publicação | Paridade de valores em todas as células dos três livros gerados diretamente e via portal |
| Valores fictícios | Prefeitura 100, ZSD008 110, FS10N RV 95. Diferenças -10 e +5, uma NF em alerta |
| Concorrência | Cinco identidades simuladas em paralelo e processamento serial. Reenvios e confirmações repetidas não duplicaram o trabalho |
| Falha e acesso | Entrada alterada, resultado adulterado, acesso por outro dono, origem inválida e reinício exercitados |
| HTTP | Teste local em loopback com senha temporária, reinício do serviço e quatro downloads verificados |
| Comparação antiga | Em 50 abas da amostra contra 9735ab8 mudaram só nove campos de diretório |
| Não validado | Caddy corporativo, outro dispositivo, dados de referência reais, carga mensal e aceite contábil |

O recorte excluiu as suítes test_pipeline, test_september e test_model_export, que recuperam dados históricos, e dois casos que exigem template ou conta operacional. Não há inferência de equivalência sobre esses extratos. Há avisos de depreciação de bibliotecas nos dois ambientes.

## Reproduzir o recorte no pacote limpo

Após Install, execute em Mello_bot. No checkout completo do Mello, instale também requirements-dev.txt e execute a suíte sem limitar os arquivos. Nunca rode a recuperação de extratos históricos sem autorização.

```powershell
$env:QUARTETO_HOME = (Resolve-Path ..\ia_quarteto-).Path
$env:QUARTETO_PYTHON = "$env:QUARTETO_HOME\.venv\Scripts\python.exe"
.\.venv\Scripts\python.exe -m pip install pytest==9.1.1 httpx==0.28.1
.\.venv\Scripts\python.exe -m pytest tests/test_pilot.py tests/test_pilot_team.py -q
$sample = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
.\.venv\Scripts\python.exe -m scripts.pilot_sample $sample
$env:QUARTETO_MAPPING = "$sample\mapping.csv"
Push-Location $env:QUARTETO_HOME
New-Item -ItemType Directory -Force tmp
& $env:QUARTETO_PYTHON -m pip install pytest==9.1.1
& $env:QUARTETO_PYTHON -m pytest -q --ignore=tests/test_pipeline.py --ignore=tests/test_september.py --ignore=tests/test_model_export.py -k "not split_variants and not export_has_dashboard"
Pop-Location
Remove-Item Env:QUARTETO_MAPPING
```

## Critério remoto ainda aberto

Em outro computador gerenciado, com VPN e certificado confiável, um operador sem ferramentas de desenvolvimento deve abrir a URL HTTPS, entrar, submeter a amostra, validar junho de 2026 por competência, confirmar, consultar o histórico e baixar os três livros. Verificar hashes contra o manifesto com Get-FileHash e comparar os indicadores com a tabela. Outra conta deve receber 404 para o ID alheio e um acesso sem login deve ser negado. Anexar ID, versão, horário UTC, resultado, evidências sanitizadas e aceite do operador em sistema interno. Repetir com massa autorizada e obter revisão de negócio separada.
