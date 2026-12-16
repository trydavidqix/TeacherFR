@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "UV_PROJECT_ENVIRONMENT=.venv"
set "UV_PYTHON_INSTALL_DIR=%CD%\.bootstrap\python"
echo [1/4] Verificando o uv...
set "UV=uv.exe"
where uv.exe >nul 2>nul && goto sincronizar
set "UV=.bootstrap\tools\Scripts\uv.exe"
if exist "%UV%" goto sincronizar
where py.exe >nul 2>nul && goto launcher
where python.exe >nul 2>nul || goto requisito
python.exe -m venv .bootstrap\tools || goto requisito
goto instalar_uv

:launcher
py.exe -3 -m venv .bootstrap\tools || goto requisito

:instalar_uv
.bootstrap\tools\Scripts\python.exe -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes -r bootstrap-windows.txt || goto falha

:sincronizar
echo [2/4] Sincronizando Python 3.12 e dependencias de uv.lock...
"%UV%" sync --locked --python 3.12 || goto falha
echo [3/4] Testando memoria e servidor MCP com dados temporarios...
.venv\Scripts\python.exe -m unittest discover -s tests -q || goto falha
echo [4/4] Configurando Romandie...
.venv\Scripts\python.exe preparar.py %* || goto falha
popd
exit /b 0

:requisito
echo Instale o uv com o comando abaixo, reabra o terminal e repita Instalar.cmd
echo winget install --id astral-sh.uv --exact
:falha
echo Falha na instalacao. Confira o erro acima e consulte README.md.
popd
exit /b 1
