import copy
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import curso
import memoria as m
import pronuncia
import servidor
import voz


class Perfil(unittest.TestCase):
    def setUp(self):
        self.perfil = json.loads(
            Path(curso.__file__)
            .with_name("teacher_fr.json")
            .read_text(encoding="utf-8")
        )

    def test_sincronia(self):
        cenas = curso.validar(self.perfil)
        self.assertEqual(len(cenas), 22)
        for id, cena in cenas.items():
            self.assertEqual(set(cena["levels"]), set(curso.NIVEIS))
            self.assertEqual(cena["vocabulary"], curso.CENARIOS[id][-1])
            for tarefa in cena["pronunciation"]:
                self.assertIn(
                    pronuncia.chave(tarefa["reference"]), pronuncia.REFERENCIAS
                )
            for item in cena["listening"]:
                self.assertTrue(
                    all(item[k].strip() for k in ("text", "question", "answer"))
                )
            self.assertNotEqual(
                curso.roteiro(id, 1)["ditado"], curso.roteiro(id, 1, rodada=1)["ditado"]
            )

    def test_indicadores_por_competencia(self):
        for h in curso.METODOS:
            self.assertEqual(len({curso.indicador(h, n) for n in curso.NIVEIS}), 7)
        incompleto = copy.deepcopy(self.perfil)
        del incompleto["indicadores"]["escrita"]["C2"]
        with self.assertRaises(ValueError):
            curso.validar(incompleto)

    def test_ids_rejeitados(self):
        for invalido in ("outro", "trem"):
            doc = copy.deepcopy(self.perfil)
            doc["scenarios"][-1]["id"] = invalido
            with self.assertRaises(ValueError):
                curso.validar(doc)
        self.perfil["scenarios"].pop()
        with self.assertRaises(ValueError):
            curso.validar(self.perfil)

    def test_tempos(self):
        for minutos in curso.DURACOES:
            segundos = curso.roteiro("trem", 1, minutos)["segundos_por_etapa"]
            self.assertEqual(sum(segundos), 60 * minutos)
            self.assertGreater(min(segundos), 0)
        self.assertEqual(curso.roteiro("trem", 1)["etapas"], curso.ETAPAS)


class Memoria(unittest.TestCase):
    def setUp(self):
        pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(m, "PASTA", pasta))

    def test_migracao_preexistente(self):
        with closing(sqlite3.connect(m.PASTA / "romandie.sqlite3")) as db, db:
            db.executescript(m.ESQUEMA.split("CREATE TABLE IF NOT EXISTS sessoes")[0])
            db.execute(
                "INSERT INTO aulas(id,cenario,inicio,etapa,ponto) VALUES(5,'vlog','2025-01-01',4,'Nova tomada')"
            )
            db.execute("INSERT INTO erros(aula,padrao) VALUES(5,'plural')")
        plano = m.iniciar()
        self.assertEqual(
            (plano["aula"], plano["ponto"], plano["etapa_atual"]), (5, "Nova tomada", 4)
        )
        self.assertEqual(m.progresso()["dificuldades"][0]["padrao"], "plural")
        copias = list((m.PASTA / "backups").glob("*.sqlite3"))
        self.assertEqual(len(copias), 1)
        with closing(sqlite3.connect(copias[0])) as db:
            self.assertEqual(db.execute("SELECT id FROM aulas").fetchone()[0], 5)
            self.assertFalse(
                db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='sessoes'"
                ).fetchone()
            )

    def test_reserva_e_retomada(self):
        original = m.iniciar("academia", 15)
        aula = original["aula"]
        self.assertTrue(m.planejar(aula)["delegar"])
        self.assertFalse(m.planejar(aula)["delegar"])
        self.assertTrue(m.planejar(aula, "dificuldade")["delegar"])
        m.marcar_etapa(
            aula,
            3,
            "treino",
            pergunta="À quelle heure ?",
            turno=4,
            placar="1/2",
            preferencias="fr",
            orientacao="praticar horários",
            pausada=True,
        )
        atual = m.iniciar()
        self.assertEqual(atual["estado"]["pergunta"], "À quelle heure ?")
        self.assertEqual(atual["estado"]["placar"], "1/2")
        self.assertEqual(atual["duracao"], 15)
        self.assertEqual(atual["dialogo"], original["dialogo"])
        with self.assertRaises(ValueError):
            m.marcar_etapa(aula, 1, "antigo", turno=2)

    def test_eventos_unicos(self):
        n = m.iniciar()["aula"]
        c = m.vocabulario(n, "le train", "trem")["cartao"]
        for _ in range(2):
            m.registrar_erro(
                n, "gramática", "artigo", "la train", "le train", evento="t1"
            )
            m.revisar(n, c, 3, evento="t1")
            m.desempenho(n, "gramática", "t1", 0, 1, "inverteu artigo")
        self.assertEqual(m.progresso()["dificuldades"][0]["ocorrencias"], 1)
        self.assertEqual(m.progresso()["habilidades"]["gramática"]["total"], 1)
        self.assertEqual(m.progresso()["semana"]["revisoes"][0]["quantidade"], 1)
        m.encerrar(n, "Artigo", "Rever", "A2")
        self.assertEqual(m.iniciar()["foco"], "gramática")

    def test_sem_evidencia(self):
        n = m.iniciar(modo="nivelamento")
        self.assertEqual(set(n["sondagem"]), set(curso.NIVEIS))
        self.assertEqual(len(m.progresso()["habilidades"]), 8)
        with self.assertRaises(ValueError):
            m.desempenho(n["aula"], "pronúncia", "e", 1, 1, "texto")
        with self.assertRaises(ValueError):
            servidor.guardar_analise(n["aula"], "falsa")
        m.encerrar(n["aula"], "Escuta", "Retestar", "A1", 1, 3)
        semanal = m.iniciar(modo="semanal")
        self.assertEqual(semanal["balanco"]["habilidades"][0]["acertos"], 1)
        self.assertEqual(semanal["foco"], "compreensão oral")

    def test_progressao_e_escuta_anterior(self):
        with m.banco() as db:
            db.execute(
                "INSERT INTO aulas(cenario,inicio,fim,nivel,acertos,perguntas) VALUES('trem','2025-01-01','2025-01-02','A1',2,2)"
            )
        antes = m.progresso()
        self.assertEqual(antes["habilidades"]["compreensão oral"]["acertos"], 2)
        self.assertIsNone(antes["progressao"]["sondar_nivel"])
        n = m.iniciar("academia")["aula"]
        m.encerrar(n, "Acertou o horário", "Confirmar", "A1", 1, 1)
        perfil = m.progresso()
        self.assertIsNone(perfil["progressao"]["sondar_nivel"])
        self.assertEqual(perfil["progressao"]["por_habilidade"], {})
        self.assertEqual(perfil["nivel"], "A1")
        self.assertEqual(perfil["habilidades"]["compreensão oral"]["total"], 3)

    def test_comparacao(self):
        n = m.iniciar()["aula"]
        with patch.dict(
            voz.CAPTURAS,
            {"abc": ("tu", {"duracao_s": 1.5}), "def": ("tu", {"duracao_s": 1.2})},
        ):
            for _ in range(2):
                servidor.guardar_analise(n, "abc")
            nova = servidor.guardar_analise(n, "def")
        self.assertEqual(nova["diferenca"], {"duracao_s": -0.3})
        self.assertEqual(len(m.progresso()["ultimas_analises"]), 2)
