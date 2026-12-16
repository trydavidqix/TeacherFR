@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "data\romandie.sqlite3" if exist ".venv\Scripts\python.exe" (
    .venv\Scripts\python.exe aula.py backup || goto falha
)
git pull --ff-only || goto falha
call Instalar.cmd %* || goto falha
popd
exit /b 0
:falha
echo Nao foi possivel concluir a atualizacao. Confira a mensagem acima.
popd
exit /b 1
