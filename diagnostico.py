"""Inspeção sem captura de áudio, alteração do histórico ou inicialização de aula."""

import argparse
import asyncio
import importlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
from contextlib import closing
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def garantir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def uv():
    local = RAIZ / ".bootstrap/tools/Scripts/uv.exe"
    return str(local) if local.is_file() else shutil.which("uv")


def executar(*args):
    r = subprocess.run(
        args, cwd=RAIZ, timeout=25, capture_output=True, text=True, errors="replace"
    )
    garantir(
        r.returncode == 0, (r.stderr or r.stdout or "Comando falhou").strip()[:250]
    )
    return r.stdout.strip()


def dependencias():
    for nome in (
        "fsrs",
        "mcp",
        "edge_tts",
        "faster_whisper",
        "numpy",
        "miniaudio",
        "filelock",
        "pydantic",
    ):
        importlib.import_module(nome)
    if uv():
        executar(uv(), "pip", "check", "--python", sys.executable)
    return "bibliotecas essenciais carregadas"


def integridade():
    import curso

    for arquivo in (
        "AGENTS.md",
        "fonetica.json",
        "pedagogia.py",
        "captura.py",
        "dashboard.py",
        "Dashboard.cmd",
        "painel.html",
        "teacher_fr.json",
        "Instalar.cmd",
        "Atualizar.cmd",
        "Praticar.cmd",
        "Diagnostico.cmd",
        "Testar-voz.cmd",
        "servidor.py",
        "aula.py",
        "pronuncia.py",
        "voz.py",
        "voz_local.py",
        "memoria.py",
        "preparar.py",
        "pyproject.toml",
        "uv.lock",
    ):
        garantir((RAIZ / arquivo).stat().st_size > 0, arquivo)
    for arquivo in RAIZ.glob("*.py"):
        compile(arquivo.read_bytes(), str(arquivo), "exec")
    for arquivo in ("pyproject.toml", "uv.lock"):
        tomllib.loads((RAIZ / arquivo).read_text(encoding="utf-8"))
    from faster_whisper.vad import get_vad_model

    import pronuncia

    garantir(len(pronuncia.REFERENCIAS) >= 100, "Biblioteca de IPA incompleta")
    get_vad_model()
    return f"{len(curso.perfil())} cenários, {len(pronuncia.REFERENCIAS)} referências, Silero VAD e arquivos essenciais"


def especialista():
    import json

    a = tomllib.loads(
        (RAIZ / ".codex/agents/teacher_fr.toml").read_text(encoding="utf-8")
    )
    perfil = json.loads((RAIZ / "teacher_fr.json").read_text(encoding="utf-8"))
    garantir(
        a["name"] == perfil["agent"] == "teacher_fr"
        and a["model"] == "gpt-6.3-astra"
        and a["model_reasoning_effort"] == "high"
        and perfil["memory"] == "romandie"
        and "teacher_fr.json" in a["developer_instructions"],
        "perfil divergente",
    )
    return "TOML e JSON coerentes. Disponibilidade do modelo depende da conta"


def config():
    return tomllib.loads((RAIZ / ".codex/config.toml").read_text(encoding="utf-8"))


def codex():
    garantir(
        config().get("agents", {}).get("enabled", True),
        "agentes desativados no projeto",
    )
    return "agentes habilitados no projeto"


def mcp():
    from servidor import mcp

    cfg = config()["mcp_servers"]["romandie"]
    garantir(
        cfg.get("enabled", True)
        and Path(cfg["command"]).absolute() == Path(sys.executable).absolute()
        and cfg["args"] == [str(RAIZ / "servidor.py")],
        "Execute Instalar.cmd nesta pasta",
    )
    nomes = {t.name for t in asyncio.run(mcp.list_tools())}
    garantir(
        {
            "ouvir",
            "falar",
            "turno",
            "exercicio",
            "preferencias",
            "relatorio",
            "planejar",
            "iniciar",
            "guardar_analise",
            "encerrar",
            "desempenho",
        }
        <= nomes,
        "ferramentas ausentes",
    )
    return f"configuração e {len(nomes)} ferramentas locais"


def banco():
    import memoria

    db = memoria.PASTA / "romandie.sqlite3"
    if db.exists():
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
            garantir(
                con.execute("PRAGMA quick_check").fetchone()[0] == "ok",
                "falha de integridade",
            )
            tabelas = {
                x[0]
                for x in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            garantir(
                {"aulas", "cartoes", "erros", "revisoes"} <= tabelas,
                "esquema incompleto",
            )
            garantir(
                not con.execute("PRAGMA foreign_key_check").fetchone(),
                "referências inválidas",
            )
        return "histórico íntegro, consulta somente leitura"
    with closing(sqlite3.connect(":memory:")) as con:
        con.executescript(memoria.ESQUEMA)
    return "esquema temporário válido. Ainda sem histórico local"


def escrita():
    for pasta in [RAIZ, RAIZ / "data", RAIZ / "data/backups"]:
        if pasta.exists():
            with tempfile.TemporaryFile(dir=pasta):
                pass
    db = RAIZ / "data/romandie.sqlite3"
    garantir(
        not db.exists() or os.access(db, os.W_OK), "banco sem permissão de escrita"
    )
    return "diretórios locais graváveis"


def revisao():
    from fsrs import Card, Rating, Scheduler

    c, _ = Scheduler().review_card(Card(), Rating.Good)
    garantir(c.due > c.last_review, "revisão inválida")
    return "reagendamento temporário"


def dispositivo(tipo):
    import sounddevice as sd

    d = sd.query_devices(kind=tipo)
    garantir(d["max_" + tipo + "_channels"] > 0, "nenhum canal")
    return str(d["name"]) + " (enumerado, sem gravar ou reproduzir)"


def permissao():
    if os.name != "nt":
        return "acesse o microfone somente no Nitro"
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged",
    ) as chave:
        valor = winreg.QueryValueEx(chave, "Value")[0]
    garantir(valor == "Allow", f"privacidade do Windows = {valor}")
    return "política local permite aplicativos de desktop. Confirme com Testar-voz.cmd"


def vozes_locais():
    if os.name != "nt":
        raise RuntimeError("SAPI disponível no Windows")
    saida = executar(
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | Where-Object Enabled | ForEach-Object {$_.VoiceInfo.Culture.Name}",
    )
    garantir(
        "fr-" in saida and "pt-" in saida, "idiomas SAPI encontrados: " + repr(saida)
    )
    return ", ".join(saida.splitlines())


def piper():
    import voz_local

    for idioma in voz_local.VOZES:
        voz_local.modelo(idioma)
    return "fr-FR e pt-BR carregados localmente"


def catalogo():
    import voz

    edge_tts = voz.motor_edge()

    async def listar():
        return await asyncio.wait_for(edge_tts.list_voices(), 12)

    faltam = set(voz.VOZES.values()) - {x["ShortName"] for x in asyncio.run(listar())}
    garantir(not faltam, ", ".join(faltam) + " ausente")
    return "Ariane, Fabrice e Francisca listadas. Reprodução não testada"


def whisper():
    import voz

    garantir(voz.modelo().model.is_multilingual, "modelo sem suporte multilíngue")
    return "base multilíngue carregado localmente"


def acustica():
    import pronuncia

    importlib.import_module("parselmouth")
    pronuncia.modelo()
    return pronuncia.MODELO


def principal(online=False):
    erros = 0

    def verificar(nome, teste, opcional=False):
        nonlocal erros
        try:
            detalhe = teste()
            print(f"OK — {nome} · {detalhe or 'funcionando'}")
        except Exception as erro:
            if not opcional:
                erros += 1
            print(
                f"{'AVISO' if opcional else 'ERRO'} — {nome} · {type(erro).__name__} {str(erro).splitlines()[0][:175] if str(erro) else ''}"
            )

    verificar(
        "Python",
        lambda: (
            garantir(sys.version_info[:2] == (3, 12), "use Python 3.12")
            or sys.version.split()[0]
        ),
    )
    verificar(
        "Ambiente virtual",
        lambda: garantir(
            Path(sys.prefix).resolve() == (RAIZ / ".venv").resolve(),
            "use Diagnostico.cmd",
        ),
    )
    verificar("uv", lambda: executar(uv() or "uv", "--version"), True)
    verificar("Dependências", dependencias)
    verificar("Arquivos", integridade)
    verificar("teacher_fr", especialista)
    verificar("Codex", codex, True)
    verificar(
        "Codex CLI",
        lambda: (
            shutil.which("codex")
            or garantir(False, "CLI ausente. O aplicativo também pode abrir o projeto")
        ),
        True,
    )
    verificar("MCP", mcp)
    verificar("Escrita", escrita)
    verificar("SQLite", banco)
    verificar("FSRS", revisao)
    verificar("Whisper", whisper, True)
    verificar("Acústica opcional", acustica, True)
    if os.name == "nt":
        verificar("Permissão do microfone", permissao, True)
    verificar("Entrada", lambda: dispositivo("input"), True)
    verificar("Saída", lambda: dispositivo("output"), True)
    verificar("Vozes locais", vozes_locais, True)
    verificar("Piper opcional", piper, True)
    if online:
        verificar("Catálogo Edge", catalogo, True)
    else:
        print("AVISO — Catálogo Edge não consultado. Use Diagnostico.cmd --online")
    return int(erros > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true")
    sys.exit(principal(parser.parse_args().online))
