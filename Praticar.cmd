@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Execute Instalar.cmd primeiro.
    popd
    exit /b 1
)
where codex >nul 2>nul || (
    echo Abra esta pasta no Codex e escreva "Continuar ou iniciar aula por texto".
    popd
    exit /b 1
)
call codex "Continuar ou iniciar aula de frances da Suica por texto, seguindo AGENTS.md. Aguarde meu pedido antes de usar a voz."
popd
