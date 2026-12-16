@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Execute Instalar.cmd antes de abrir o painel.
    popd
    exit /b 1
)
.venv\Scripts\python.exe dashboard.py
set "RESULTADO=%errorlevel%"
popd
exit /b %RESULTADO%
