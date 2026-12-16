@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "UV_PROJECT_ENVIRONMENT=.venv"
set "UV_PYTHON_INSTALL_DIR=%CD%\.bootstrap\python"
set "UV=.bootstrap\uv-0.13.9.data\scripts\uv.exe"
if not exist ".bootstrap" mkdir ".bootstrap"
echo [1/3] Preparando o uv para Windows x64...
if not exist ".bootstrap\uv.zip" (
    curl.exe --fail --location --retry 2 -o .bootstrap\uv.download https://files.pythonhosted.org/packages/dd/ef/ceeabf3631117f7354787d9fb1ffe943899e59ed4b887a696ed547e47e76/uv-0.13.9-py3-none-win_amd64.whl || goto falha
    move /y .bootstrap\uv.download .bootstrap\uv.zip >nul || goto falha
)
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-FileHash .bootstrap\uv.zip -Algorithm SHA256).Hash -ne '6a44b2ed8111d2f60d2b92627c5dccda3f7ed7570b18ce115e569cd68c28246b') { throw 'Hash incorreto. Remova .bootstrap\uv.zip e tente de novo.' }; Expand-Archive -LiteralPath .bootstrap\uv.zip -DestinationPath .bootstrap -Force" || goto falha
echo [2/3] Instalando Python 3.12 e dependencias locais...
"%UV%" sync --locked --python 3.12 || goto falha
echo [3/3] Configurando Romandie...
.venv\Scripts\python.exe preparar.py %* || goto falha
popd
if not defined CI pause
exit /b 0
:falha
echo Falha na instalacao. Confira o erro acima e consulte README.md.
popd
if not defined CI pause
exit /b 1
