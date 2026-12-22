param(
    [ValidateSet('Install','Demo','Serve')][string]$Action = 'Demo',
    [string]$Python = '',
    [string]$Engine = '',
    [string]$DemoRoot = "$env:LOCALAPPDATA\ValidaAI\demo"
)
$ErrorActionPreference = 'Stop'
$bot = Split-Path $PSScriptRoot -Parent
if (!$Engine) { $Engine = Join-Path (Split-Path $bot -Parent) 'ia_quarteto-' }
$Engine = (Resolve-Path -LiteralPath $Engine).Path
function Invoke-PilotCommand([string]$Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falha na etapa $Action ($LASTEXITCODE)" }
}
Push-Location $bot
try {
    if ($Action -eq 'Install') {
        foreach ($dir in @($bot, $Engine)) {
            $venv = Join-Path $dir '.venv'
            if ($Python) { Invoke-PilotCommand $Python @('-m','venv',$venv) }
            else { Invoke-PilotCommand 'py' @('-3.12','-m','venv',$venv) }
            $req = if ($dir -eq $bot) { 'requirements-pilot.txt' } else { 'requirements.txt' }
            Invoke-PilotCommand "$venv\Scripts\python.exe" @('-m','pip','install','-r',"$dir\$req")
        }
    } elseif ($Action -eq 'Demo') {
        Invoke-PilotCommand "$bot\.venv\Scripts\python.exe" @('-m','scripts.pilot_demo',$DemoRoot,$Engine)
    } else {
        if ($env:MELLO_ORIGIN -notmatch '^https://' -or !$env:MELLO_STATE -or !$env:QUARTETO_MAPPING -or !$env:MELLO_PROXY_KEY) {
            throw 'Defina a origem HTTPS, o armazenamento, o mapeamento e a chave do proxy.'
        }
        $env:QUARTETO_HOME = $Engine
        Invoke-PilotCommand "$bot\.venv\Scripts\python.exe" @('-m','uvicorn','api.pilot:factory','--factory','--host','127.0.0.1','--port','8765','--workers','1','--no-access-log','--no-proxy-headers')
    }
} finally { Pop-Location }
