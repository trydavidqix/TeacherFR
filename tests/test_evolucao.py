"""Simulações determinísticas com aluno fictício e banco descartável."""

import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fsrs import Card

import curso
import dashboard
import memoria as m
import servidor
import voz


class Semanas(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(m, "PASTA", self.pasta))
        self.t = datetime(2026, 1, 1, 15, tzinfo=UTC)
        self.enterContext(patch.object(m, "agora", side_effect=lambda: self.t))

    def inicio(self, cenario=None, **opcoes):
        self.t += timedelta(days=3)
        plano = m.iniciar(cenario, **opcoes)
        self.aula = plano["aula"]
        return plano

    def fim(self):
        self.t += timedelta(seconds=30)
        return m.encerrar(self.aula, "Teste", "Retomar", "A1")["relatorio"]

    def avaliar(
        self, habilidade="gramática", nivel="A1", resultado="independente", **opcoes
    ):
        assistida = resultado in ("ajuda", "explicacao")
        dados = dict(
            aula=self.aula,
            habilidade=habilidade,
            nivel=nivel,
            evento="t1",
            resultado=resultado,
            acertos=int(resultado not in ("erro", "possivel_asr", "insuficiente")),
            total=2 if resultado == "parcial" else 1,
            tipo="relato" if self.aula % 2 else "simulação",
            contexto="guichê",
            evidencia="J’ai demandé un billet.",
            conteudo="passé composé",
            modalidade="oral",
            independente=not assistida,
            pistas=int(assistida),
            confianca=0.95,
            dificuldade=3,
        )
        dados.update(opcoes)
        return m.desempenho(**dados)

    def test_perfis_separados_varias_semanas(self):
        for i in range(6):
            self.inicio()
            for h, n, mod in [
                ("expressão oral", "B1", "oral"),
                ("gramática", "B2", "oral"),
                ("vocabulário", "C1", "oral"),
                ("escrita", "A1", "escrita"),
                ("leitura", "C2", "leitura"),
                ("compreensão oral", "Pré-A1", "escuta"),
            ]:
                self.avaliar(h, n, modalidade=mod, espontanea=True)
            self.avaliar("fluência", "C1", "ajuda")
            rel = self.fim()
            if i < 4:
                self.assertTrue(
                    all(x["nivel"] is None for x in rel["competencias"].values())
                )
        p = m.progresso()
        h = p["habilidades"]
        self.assertEqual(h["expressão oral"]["nivel"], "B1")
        self.assertEqual(h["leitura"]["nivel"], "C2")
        self.assertEqual(h["escrita"]["nivel"], "A1")
        self.assertEqual(h["gramática"]["nivel"], "B2")
        self.assertEqual(h["compreensão oral"]["nivel"], "Pré-A1")
        self.assertEqual(h["vocabulário"]["nivel"], "C1")
        self.assertEqual(h["vocabulário"]["conteudos"][0]["espontaneas"], 6)
        self.assertIsNone(h["pronúncia"]["pontos"])
        self.assertIsNone(h["fluência"]["nivel"])
        self.assertEqual(h["fluência"]["pontos"], 50)
        self.assertEqual(p["progressao"]["por_habilidade"]["gramática"], "C1")
        self.assertNotIn("leitura", p["progressao"]["por_habilidade"])
        self.assertEqual(m.relatorio(self.aula), json.loads(json.dumps(rel)))
        self.assertEqual(len(rel["planejamento"]["proximas"]), 3)
        self.assertEqual(len(rel["planejamento"]["mes"]), 4)
        self.assertEqual(rel["planejamento"]["evitar_repetir"], ["passé composé"])
        self.t += timedelta(weeks=8)
        aula = self.inicio()
        self.assertEqual(aula["solicitar_especialista"], "reavaliacao")
        self.assertIn("Retorno", aula["justificativa"])
        self.assertEqual(m.progresso()["habilidades"]["gramática"]["confianca"], 0)
        self.assertEqual(m.progresso()["habilidades"]["gramática"]["nivel"], "B2")

    def test_reincidencia_regressao_recuperacao(self):
        estados = []
        for i, r in enumerate(
            [
                "erro",
                "autocorrecao",
                "hesitacao",
                "independente",
                "independente",
                "independente",
            ]
        ):
            self.inicio()
            self.avaliar(nivel="B2", resultado=r)
            estados.append(
                m.progresso()["habilidades"]["gramática"]["conteudos"][0]["estado"]
            )
            self.fim()
        self.assertEqual(estados[:3], ["identificada", "em recuperação", "consolidada"])
        self.assertEqual(estados[-1], "dominada")
        self.inicio()
        self.avaliar(nivel="Pré-A1", resultado="erro", conteudo="saudação")
        self.assertEqual(self.fim()["competencias"]["gramática"]["nivel"], "B2")
        for i in range(3):
            self.inicio()
            alerta = self.avaliar(nivel="B2", resultado="erro", gravidade=3)
            if i:
                self.assertEqual(alerta["solicitar_especialista"], "dificuldade")
            rel = self.fim()
            self.assertEqual(rel["competencias"]["gramática"]["regressao"], i == 2)
        self.assertEqual(
            m.progresso()["habilidades"]["gramática"]["conteudos"][0]["estado"],
            "reincidente",
        )
        for _ in range(5):
            self.inicio()
            self.avaliar(nivel="B2")
            self.fim()
        perfil = m.progresso()["habilidades"]["gramática"]
        self.assertFalse(perfil["regressao"])
        self.assertEqual(len(perfil["historico"]), 3)
        item = next(x for x in perfil["conteudos"] if x["conteudo"] == "passé composé")
        self.assertEqual(item["retencao_dias"], 12)
        self.assertEqual(item["acertos_posteriores"], 5)

    def test_sem_transferencia_e_sem_prova(self):
        for _ in range(6):
            self.inicio("trem")
            self.avaliar(nivel="A2")
            self.avaliar("expressão oral", "C2", "possivel_asr")
            self.avaliar("vocabulário", "B2", "explicacao")
            self.avaliar("fluência", "A2", "insuficiente")
            with self.assertRaises(ValueError):
                self.avaliar("leitura")
            with self.assertRaises(ValueError):
                self.avaliar("pronúncia")
            self.fim()
        h = m.progresso()["habilidades"]
        self.assertTrue(all(x["nivel"] is None for x in h.values()))
        self.assertEqual(h["expressão oral"]["evidencias"], 0)
        self.assertIsNone(h["fluência"]["pontos"])

    def test_nivelamento_e_reserva(self):
        for minutos in curso.DURACOES:
            p = self.inicio(modo="nivelamento", minutos=minutos)
            self.assertEqual(p["proxima_pergunta"]["nivel_tarefa"], "Pré-A1")
            self.assertTrue(
                m.planejar(self.aula, p["solicitar_especialista"])["delegar"]
            )
            self.assertFalse(m.planejar(self.aula, "reavaliacao")["delegar"])
            prox = self.avaliar(nivel="Pré-A1")["proxima_pergunta"]
            self.assertEqual(prox["nivel_tarefa"], "A1")
            self.assertEqual(self.avaliar("expressão oral")["proxima_pergunta"], prox)
            self.assertEqual(
                self.avaliar(resultado="possivel_asr", evento="t2")["proxima_pergunta"],
                prox,
            )
            self.assertEqual(
                self.avaliar(resultado="ajuda", evento="t3")["proxima_pergunta"][
                    "nivel_tarefa"
                ],
                "Pré-A1",
            )
            self.assertEqual(m.iniciar()["proxima_pergunta"]["turno"], 3)
            self.fim()

    def test_fsrs_atomico_e_retencao(self):
        self.inicio()
        card = m.vocabulario(self.aula, "la voie", "via")["cartao"]
        self.assertRaises(ValueError, self.avaliar, cartao=card, nota_fsrs=1)
        self.assertTrue(self.avaliar(cartao=card, nota_fsrs=3)["registrado"])
        self.assertFalse(self.avaliar(cartao=card, nota_fsrs=3)["registrado"])
        self.assertEqual(
            m.progresso()["habilidades"]["gramática"]["conteudos"][0][
                "proxima_revisao"
            ],
            m.progresso()["vocabulario"]["primeira_revisao_utc"],
        )
        self.fim()
        self.t += timedelta(days=14)
        p = self.inicio()
        self.assertEqual(p["planejamento"]["semana"]["cartoes"][0]["id"], card)
        self.avaliar(cartao=card, nota_fsrs=1, resultado="ajuda")
        self.fim()
        d = dashboard.dados()["periodos"][30]
        self.assertEqual((d["revisoes"], d["lembradas"]), (1, 0))

    def test_fonetica_por_som_e_protocolo(self):
        self.inicio()
        for i, protocolo in enumerate(["v1", "v2", "v1"]):
            with patch.dict(
                voz.CAPTURAS,
                {
                    str(i): (
                        "tu",
                        dict(
                            duracao_s=1 + i,
                            protocolo=protocolo,
                            som="u/ou",
                            alinhamento=[1],
                        ),
                    )
                },
            ):
                r = servidor.guardar_analise(self.aula, str(i))
                self.assertEqual(r["amostras_compativeis"], 2 if i == 2 else 1)
            self.avaliar("pronúncia", resultado="erro", captura=str(i), evento=str(i))
        with self.assertRaises(ValueError):
            self.avaliar("pronúncia", captura="0", evento="reuso")
        self.assertEqual(r["diferenca"], {"duracao_s": 2})
        self.assertEqual(
            len(
                m.progresso()["habilidades"]["pronúncia"]["por_som"]["u/ou"][
                    "historico"
                ]
            ),
            3,
        )
        self.assertEqual(self.fim()["proxima"]["pronuncia"]["som"], "u/ou")

    def test_tempo_exclui_pausas_e_inatividade(self):
        m.preferencias("Équipe", 120, ["ia", "streaming"])
        p = self.inicio()
        self.assertEqual(p["cenario"], "ia")
        for i, (s, pausa) in enumerate(
            [(45, True), (900, False), (15, False), (400, False)]
        ):
            self.t += timedelta(seconds=s)
            m.marcar_etapa(self.aula, 1, "teste", turno=i + 1, pausada=pausa)
        rel = self.fim()
        self.assertEqual(rel["segundos_ativos"], 90)
        self.assertEqual(rel["proxima"]["cenario"], "streaming")
        self.assertEqual(rel["planejamento"]["semana"]["meta_minutos"], 120)

    def test_painel_loopback(self):
        self.assertIsNone(dashboard.dados()["nivel"])
        m.preferencias("</script>David")
        self.inicio()
        self.fim()
        with dashboard.servidor()[0] as srv_inicial:
            self.assertEqual(srv_inicial.server_address[0], "127.0.0.1")
        srv, url = dashboard.servidor()
        with srv:
            th = threading.Thread(target=srv.serve_forever)
            th.start()
            try:
                with urlopen(url, timeout=4) as resp:
                    self.assertEqual(resp.headers["Cache-Control"], "no-store")
                    self.assertIn(
                        "default-src 'none'", resp.headers["Content-Security-Policy"]
                    )
                    conteudo = resp.read()
                    self.assertNotIn(b"</script>David", conteudo)
                    self.assertIn(b"David", conteudo)
                for req in (url + "x", Request(url, headers={"Host": "externo.test"})):
                    with self.assertRaises(HTTPError) as erro:
                        urlopen(req, timeout=3)
                    self.assertEqual(erro.exception.code, 404)
            finally:
                srv.shutdown()
                th.join()

    def test_migracao_da_versao_110(self):
        arquivo = self.pasta / "romandie.sqlite3"
        banco_antigo = (
            Path(__file__).with_name("anterior.sql").read_text(encoding="utf-8")
        )
        with closing(sqlite3.connect(arquivo)) as db, db:
            db.executescript(banco_antigo)
            db.execute(
                "INSERT INTO aulas(id,cenario,inicio,etapa,ponto) VALUES(12,'aluguel','2025-11-08',3,'Aluguel')"
            )
            db.execute(
                "INSERT INTO sessoes VALUES(12,?,?)",
                (
                    json.dumps(curso.roteiro("aluguel", 3, 45)),
                    json.dumps({"turno": 4, "pergunta": "Quel loyer ?"}),
                ),
            )
            db.execute("INSERT INTO eventos VALUES(12,'planejar','abertura','{}')")
            db.execute(
                "INSERT INTO desempenho VALUES(12,'gramática','a',1,1,'artigo','2025-11-08')"
            )
            db.execute("INSERT INTO amostras VALUES(12,'c','tu','{}','2025-11-08')")
            db.execute("INSERT INTO erros VALUES(1,12,'léxico','artigo','la','le')")
            card = Card(card_id=5, due=self.t)
            db.execute(
                "INSERT INTO cartoes VALUES(5,'la gare','la gare','estação',?,?,12,3)",
                (card.to_json(), m.iso(self.t)),
            )
            db.execute("INSERT INTO revisoes VALUES(1,5,12,3,'2025-11-08','{}')")
            tabelas = [
                r[0]
                for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            ]

            def extrair(db):
                return {t: db.execute(f"SELECT * FROM {t}").fetchall() for t in tabelas}

            original = extrair(db)
        progresso = m.progresso()
        self.assertEqual(progresso["habilidades"]["gramática"]["evidencias"], 0)
        self.assertEqual(progresso["habilidades"]["gramática"]["acertos"], 1)
        with closing(sqlite3.connect(arquivo)) as db:
            novas = extrair(db)
            self.assertIsNone(novas["desempenho"][0][-1])
            novas["desempenho"] = [r[:-1] for r in novas["desempenho"]]
            self.assertEqual(original, novas)
        p = m.iniciar()
        self.assertEqual(
            (p["estado"]["pergunta"], p["duracao"], p["etapa_atual"]),
            ("Quel loyer ?", 45, 3),
        )
        self.assertEqual(p["planejamento"]["atual"]["minutos"], 45)
        copias = list((self.pasta / "backups").glob("*.sqlite3"))
        self.assertEqual(len(copias), 1)
        with closing(sqlite3.connect(copias[0])) as db:
            self.assertEqual(extrair(db), original)
        m.revisar(12, 5, 3)

    def test_sondagem_sem_audio_nao_trava_e_nao_promove(self):
        self.inicio(modo="nivelamento")
        prox = self.avaliar("pronúncia", resultado="insuficiente", confianca=0)[
            "proxima_pergunta"
        ]
        self.assertEqual(prox["turno"], 2)
        self.assertEqual(prox["nivel_tarefa"], "Pré-A1")
        rel = self.fim()
        self.assertEqual(rel["competencias"]["pronúncia"]["cor"], "cinza")
        self.assertEqual(rel["resultados"], {"insuficiente": 1})
