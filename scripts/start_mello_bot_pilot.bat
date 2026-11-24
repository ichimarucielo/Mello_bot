@echo off
setlocal
cd /d "%~dp0.."

set "CADDY=%LOCALAPPDATA%\Microsoft\WinGet\Packages\CaddyServer.Caddy_Microsoft.Winget.Source_8wekyb3d8bbwe\caddy.exe"
set "CONFIG=%LOCALAPPDATA%\MelloBot\security\Caddyfile"

if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado.
    echo Execute primeiro: scripts\setup_windows.bat
    exit /b 1
)

if not exist "%CADDY%" (
    echo Caddy nao encontrado: "%CADDY%"
    exit /b 1
)

if not exist "%CONFIG%" (
    echo Configuracao do piloto nao encontrada: "%CONFIG%"
    exit /b 1
)

netstat -ano -p tcp | findstr /R /C:":8000 .*LISTENING" >nul
if errorlevel 1 (
    start "Mello Bot API" /min cmd.exe /c call "%~dp0start_mello_bot_api.bat"
) else (
    echo A porta 8000 ja esta ocupada; mantendo a API existente.
)

netstat -ano -p tcp | findstr /R /C:":8502 .*LISTENING" >nul
if errorlevel 1 (
    start "Mello Bot Streamlit" /min cmd.exe /c call "%~dp0start_mello_bot.bat"
) else (
    echo A porta 8502 ja esta ocupada; mantendo o Streamlit existente.
)

netstat -ano -p tcp | findstr /R /C:":8443 .*LISTENING" >nul
if errorlevel 1 (
    start "Mello Bot HTTPS" /min "%CADDY%" run --config "%CONFIG%" --adapter caddyfile
) else (
    echo A porta 8443 ja esta ocupada; mantendo o proxy existente.
)

echo Servicos do piloto iniciados ou ja ativos.
echo Consulte a configuracao Caddy para o IP VPN atual e acesse na porta 8443.
