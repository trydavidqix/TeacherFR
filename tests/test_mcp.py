import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import preparar


class Integracao(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.raiz = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "Aula de francês"
        )
        self.raiz.mkdir()
        for arquivo in (
            "curso.py",
            "memoria.py",
            "servidor.py",
            "voz.py",
            "voz_local.py",
            "teacher_fr.json",
            "pronuncia.py",
            "captura.py",
            "fonetica.json",
            "pedagogia.py",
        ):
            shutil.copy(preparar.RAIZ / arquivo, self.raiz)

    def test_configuracao_repetida(self):
        cfg = self.raiz / ".codex" / "config.toml"
        cfg.parent.mkdir()
        cfg.write_text('[mcp_servers.outro]\ncommand = "teste"\n', encoding="utf-8")
        for _ in range(2):
            preparar.configurar(self.raiz, sys.executable)
        servidores = tomllib.loads(cfg.read_text(encoding="utf-8"))["mcp_servers"]
        self.assertEqual(servidores["outro"]["command"], "teste")
        self.assertEqual(
            servidores["romandie"]["args"], [str(self.raiz / "servidor.py")]
        )

    async def test_cliente_real(self):
        cfg = preparar.configurar(self.raiz, sys.executable)
        conf = tomllib.loads(cfg.read_text(encoding="utf-8"))["mcp_servers"]["romandie"]
        params = StdioServerParameters(command=conf["command"], args=conf["args"])
        async with stdio_client(params) as canais, ClientSession(*canais) as cliente:
            await cliente.initialize()
            self.assertEqual(len((await cliente.list_tools()).tools), 18)

            async def chamar(nome, **args):
                resultado = await cliente.call_tool(nome, args)
                self.assertFalse(resultado.isError, resultado.content)
                return resultado.structuredContent

            self.assertIsNone((await chamar("progresso"))["aula_atual"])
            aula = (await chamar("iniciar", cenario="software"))["aula"]
            self.assertTrue((await chamar("planejar", aula=aula))["delegar"])
            self.assertFalse((await chamar("planejar", aula=aula))["delegar"])
            await chamar(
                "marcar_etapa",
                aula=aula,
                etapa=2,
                ponto="Reunião",
                pergunta="Pourquoi ?",
                turno=1,
            )
            self.assertEqual(
                (await chamar("iniciar"))["estado"]["pergunta"], "Pourquoi ?"
            )
            await chamar(
                "desempenho",
                aula=aula,
                habilidade="escrita",
                evento="e1",
                acertos=1,
                total=2,
                evidencia="Tempo verbal",
            )
            await chamar(
                "desempenho",
                aula=aula,
                evento="t1",
                habilidade="gramática",
                acertos=1,
                total=1,
                evidencia="Je suis arrivé",
                nivel="A2",
                modalidade="oral",
                resultado="independente",
                tipo="relato",
                contexto="reunião",
                conteudo="passé composé",
                independente=True,
                pistas=0,
                dificuldade=2,
                confianca=0.9,
            )
            self.assertTrue((await cliente.call_tool("ouvir", {})).isError)
            self.assertTrue(
                (
                    await cliente.call_tool("turno", {"texto": "salut", "evento": "a"})
                ).isError
            )
            c = await chamar(
                "vocabulario", aula=aula, frances="déployer", portugues="implantar"
            )
            await chamar("revisar", aula=aula, cartao=c["cartao"], nota=3)
            await chamar(
                "encerrar",
                aula=aula,
                resumo="Muito bem",
                plano="Entrevista",
                nivel="A2",
            )
            rel = await chamar("relatorio", aula=aula)
            self.assertEqual(rel["resultados"], {"independente": 1})
            self.assertEqual((await chamar("progresso"))["nivel"], "A2")
            self.assertTrue(
                (await cliente.call_tool("ouvir", {"segundos": 80})).isError
            )
