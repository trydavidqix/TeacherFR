"""Configure somente este projeto. Não altere a configuração global do Codex."""

import argparse
import json
import sys
import tomllib
from pathlib import Path

import voz

RAIZ = Path(__file__).resolve().parent
MARCA = "# Romandie MCP"
FIM = "# Fim Romandie MCP"


def configurar(raiz, python):
    config = raiz / ".codex" / "config.toml"
    config.parent.mkdir(exist_ok=True)
    anterior = config.read_text(encoding="utf-8") if config.exists() else ""
    secao = f"""{MARCA}
[mcp_servers.romandie]
command = {json.dumps(str(python), ensure_ascii=False)}
args = [{json.dumps(str(raiz / "servidor.py"), ensure_ascii=False)}]
startup_timeout_sec = 45
tool_timeout_sec = 150
{FIM}
"""
    if MARCA in anterior and FIM in anterior:
        inicio, resto = anterior.split(MARCA, 1)
        novo = inicio + secao.rstrip() + resto.split(FIM, 1)[1]
    elif "romandie" in tomllib.loads(anterior).get("mcp_servers", {}):
        raise ValueError(f"Já existe uma configuração manual de romandie em {config}.")
    else:
        novo = anterior + ("\n" if anterior else "") + secao
    tabela = tomllib.loads(novo)
    if "agents" not in tabela:
        novo += "\n[agents]\nenabled = true\n"
    tomllib.loads(novo)
    if novo != anterior:
        config.write_text(novo, encoding="utf-8")
    return config


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sem-modelo", action="store_true", help="Pular o download do Whisper"
    )
    parser.add_argument(
        "--acustica",
        action="store_true",
        help="Instalar modelo fonético francês opcional",
    )
    parser.add_argument(
        "--voz-local", action="store_true", help="Preparar as vozes locais do Piper"
    )
    args = parser.parse_args()
    print("MCP configurado em", configurar(RAIZ, sys.executable))
    if not args.sem_modelo:
        print(
            "Preparando Whisper base multilíngue. O primeiro download tem cerca de 145 MB."
        )
        try:
            voz.preparar_modelo()
            print("Whisper pronto. Use Testar-voz.cmd para conferir o áudio.")
        except Exception as erro:
            print("Aviso: o ditado está pendente.", erro)
            print("Execute novamente o instalador com acesso ao Hugging Face.")
    if args.voz_local and not args.sem_modelo:
        import voz_local

        for idioma in voz_local.VOZES:
            try:
                voz_local.arquivos(idioma, True)
                voz_local.modelo(idioma)
                print("Piper pronto para", idioma)
            except Exception as erro:
                print("AVISO — Piper pendente", idioma, erro)
    if args.acustica and not args.sem_modelo:
        import pronuncia

        print(
            "Preparando modelo Cnam-LMSSC em francês, uso não comercial (CC BY-NC 4.0)."
        )
        try:
            pronuncia.pasta_modelo(baixar=True)
            pronuncia.modelo()
            print("Modelo acústico pronto.")
        except Exception as erro:
            print("AVISO — modelo opcional pendente.", erro)
    print(
        "Para estudar por texto, abra ou reabra esta pasta no Codex local e digite 'Começar aula'."
    )
