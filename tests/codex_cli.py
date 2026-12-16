"""Verifica a descoberta pelo cliente real sem login, inferência nem instrução enviada ao modelo."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def validar():
    with tempfile.TemporaryDirectory() as pasta:
        cfg = Path(pasta) / "config.toml"
        raiz = json.dumps(str(Path.cwd()))
        cfg.write_text(f'[projects.{raiz}]\ntrust_level="trusted"\n', encoding="utf-8")

        def executar(*args):
            result = subprocess.run(
                [shutil.which("codex"), *args],
                capture_output=True,
                timeout=60,
                env=dict(os.environ, CODEX_HOME=pasta),
                check=True,
            )
            return result.stdout.decode("utf-8")

        servidores = json.loads(executar("mcp", "list", "--json"))
        if not any(x["name"] == "romandie" and x["enabled"] for x in servidores):
            raise RuntimeError("Servidor local ausente no Codex")
        prompt = executar("debug", "prompt-input", "Teste local")
        if not all(
            token in prompt
            for token in (
                "teacher_fr",
                "Planejador pedagógico",
                "solicitar_especialista",
            )
        ):
            raise RuntimeError("Cliente sem instruções da aula ou sem especialista")
        print("Codex leu o agente, as instruções do professor e o registro MCP.")


if __name__ == "__main__":
    validar()
