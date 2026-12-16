"""Memória local de um aluno. As datas persistidas são UTC."""

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from fsrs import Card, Rating, Scheduler
from pydantic import Field

import pedagogia as ped
from curso import CENARIOS, DURACOES, METODOS, NIVEIS, indicador, roteiro

PASTA = Path(__file__).resolve().parent / "data"
NIVEL = Literal["Pré-A1", "A1", "A2", "B1", "B2", "C1", "C2"]
Texto = Annotated[str, Field(min_length=1, max_length=1200, pattern=r"\S")]
ESQUEMA = """
CREATE TABLE IF NOT EXISTS aulas (
    id INTEGER PRIMARY KEY, cenario TEXT NOT NULL, inicio TEXT NOT NULL,
    etapa INTEGER DEFAULT 1 CHECK(etapa BETWEEN 1 AND 7),
    ponto TEXT DEFAULT '', fim TEXT, resumo TEXT, plano TEXT, nivel TEXT,
    acertos INTEGER, perguntas INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS unica_aberta ON aulas((1)) WHERE fim IS NULL;
CREATE TABLE IF NOT EXISTS cartoes (
    id INTEGER PRIMARY KEY, chave TEXT UNIQUE, frances TEXT, portugues TEXT,
    estado TEXT, vencimento TEXT, criado_na INTEGER REFERENCES aulas,
    ultima_nota INTEGER
);
CREATE TABLE IF NOT EXISTS revisoes (
    id INTEGER PRIMARY KEY, cartao INTEGER REFERENCES cartoes,
    aula INTEGER REFERENCES aulas, nota INTEGER, instante TEXT, log TEXT
);
CREATE TABLE IF NOT EXISTS erros (
    id INTEGER PRIMARY KEY, aula INTEGER REFERENCES aulas, categoria TEXT,
    padrao TEXT, tentativa TEXT, correcao TEXT
);
CREATE TABLE IF NOT EXISTS sessoes (
    aula INTEGER PRIMARY KEY REFERENCES aulas, plano TEXT NOT NULL, estado TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS eventos (
    aula INTEGER REFERENCES aulas, tipo TEXT NOT NULL, chave TEXT NOT NULL,
    resposta TEXT NOT NULL, PRIMARY KEY(aula,tipo,chave)
);
CREATE TABLE IF NOT EXISTS desempenho (
    aula INTEGER REFERENCES aulas, habilidade TEXT NOT NULL, evento TEXT NOT NULL,
    acertos INTEGER NOT NULL, total INTEGER NOT NULL, evidencia TEXT NOT NULL, instante TEXT NOT NULL,
    detalhes TEXT, PRIMARY KEY (aula,habilidade,evento)
);
CREATE TABLE IF NOT EXISTS preferencias(chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS atividade(aula INTEGER REFERENCES aulas, evento TEXT, instante TEXT NOT NULL, segundos REAL NOT NULL, PRIMARY KEY(aula,evento));
CREATE TABLE IF NOT EXISTS relatorios(aula INTEGER PRIMARY KEY REFERENCES aulas, corpo TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS amostras (
    aula INTEGER REFERENCES aulas, captura TEXT PRIMARY KEY, referencia TEXT NOT NULL,
    metricas TEXT NOT NULL, instante TEXT NOT NULL
);
"""


def agora():
    return datetime.now(UTC)


def iso(data):
    return data.isoformat(timespec="microseconds")


@contextmanager
def banco():
    PASTA.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(PASTA / "romandie.sqlite3", timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        tabelas = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        alterar = "desempenho" in tabelas and "detalhes" not in {
            r[1] for r in db.execute("PRAGMA table_info(desempenho)")
        }
        if "aulas" in tabelas and (alterar or "relatorios" not in tabelas):
            backup()
        with db:
            db.executescript("BEGIN IMMEDIATE;\n" + ESQUEMA)
            if alterar and "detalhes" not in {
                r[1] for r in db.execute("PRAGMA table_info(desempenho)")
            }:
                db.execute("ALTER TABLE desempenho ADD COLUMN detalhes TEXT")
            yield db


def aberta(db, aula):
    linha = db.execute(
        "SELECT * FROM aulas WHERE fim IS NULL AND id=?", (aula,)
    ).fetchone()
    if not linha:
        raise ValueError("Aula inexistente ou encerrada. Consulte o progresso.")
    return linha


def linhas(db, sql, *params):
    return [dict(row) for row in db.execute(sql, params)]


def _anterior(db, aula, tipo, chave):
    linha = db.execute(
        "SELECT resposta FROM eventos WHERE aula=? AND tipo=? AND chave=?",
        (aula, tipo, chave),
    ).fetchone()
    return json.loads(linha[0]) if linha else None


def _salvar(db, aula, tipo, chave, resultado):
    if chave:
        db.execute(
            "INSERT INTO eventos VALUES(?,?,?,?)",
            (aula, tipo, chave, json.dumps(resultado)),
        )
    return resultado


def desempenho(
    aula: int,
    habilidade: Literal[
        "compreensão oral",
        "expressão oral",
        "pronúncia",
        "gramática",
        "vocabulário",
        "fluência",
        "leitura",
        "escrita",
    ],
    evento: Texto,
    acertos: int,
    total: int,
    evidencia: Texto,
    captura: str | None = None,
    nivel: NIVEL | None = None,
    modalidade: ped.Modalidade | None = None,
    resultado: ped.Resultado | None = None,
    tipo: Texto | None = None,
    contexto: Texto | None = None,
    conteudo: Texto | None = None,
    independente: bool | None = None,
    pistas: Annotated[int, Field(ge=0)] | None = None,
    dificuldade: Annotated[int, Field(ge=1, le=5)] | None = None,
    confianca: Annotated[float, Field(ge=0, le=1)] | None = None,
    gravidade: Annotated[int, Field(ge=0, le=3)] = 0,
    espontanea: bool = False,
    cartao: int | None = None,
    nota_fsrs: Literal[1, 2, 3, 4] | None = None,
) -> dict[str, Any]:
    """Uma tarefa observada por habilidade e evento. Sem metadados completos, só histórico. Escala de dificuldade 1–5, confiança 0–1, gravidade 0–3."""
    if habilidade not in METODOS or total <= 0 or not 0 <= acertos <= total:
        raise ValueError("Contagem inválida.")
    with banco() as db:
        sessao = aberta(db, aula)
        if db.execute(
            "SELECT 1 FROM desempenho WHERE aula=? AND habilidade=? AND evento=?",
            (aula, habilidade, evento),
        ).fetchone():
            return {"registrado": False, "evento": evento}
        dados = None
        campos = (
            nivel,
            modalidade,
            resultado,
            tipo,
            contexto,
            conteudo,
            independente,
            pistas,
            dificuldade,
            confianca,
        )
        if any(x is not None for x in campos):
            if None in campos or not all(
                v.strip() for v in (tipo, contexto, conteudo, evidencia, evento)
            ):
                raise ValueError("Preencha todos os metadados da tentativa.")
            if (
                nivel not in NIVEIS
                or not 0 <= confianca <= 1
                or not 1 <= dificuldade <= 5
                or pistas < 0
                or not 0 <= gravidade <= 3
            ):
                raise ValueError("Metadados inválidos.")
            if modalidade not in ped.VALIDAS.get(
                habilidade, {"oral", "escuta", "leitura", "escrita"}
            ):
                raise ValueError("Modalidade incompatível com a habilidade.")
            if resultado not in ped.INCERTOS:
                if (
                    resultado not in ped.PESOS
                    or (resultado in ped.ERROS) != (acertos < total)
                    or (resultado == "erro" and acertos)
                    or (resultado == "parcial" and not acertos)
                ):
                    raise ValueError("Resultado não corresponde aos acertos.")
                if (
                    (espontanea and not independente)
                    or (independente and pistas)
                    or (resultado in {"ajuda", "explicacao"} and independente)
                    or (
                        resultado in {"independente", "hesitacao", "autocorrecao"}
                        and not independente
                    )
                ):
                    raise ValueError("Autonomia, ajuda e pistas incompatíveis.")
            if (
                cartao is not None
                and not db.execute(
                    "SELECT 1 FROM cartoes WHERE id=?", (cartao,)
                ).fetchone()
            ):
                raise ValueError("Cartão desconhecido.")
            dados = dict(
                nivel=nivel,
                indicador=indicador(habilidade, nivel),
                modalidade=modalidade,
                resultado=resultado,
                tipo=tipo.strip().casefold(),
                contexto=contexto,
                conteudo=conteudo.strip().casefold(),
                independente=independente,
                pistas=pistas,
                dificuldade=dificuldade,
                confianca=confianca,
                gravidade=gravidade,
                espontanea=espontanea,
                captura=captura,
                cartao=cartao,
            )
        if habilidade == "pronúncia" and resultado not in ped.INCERTOS:
            dado = db.execute(
                "SELECT metricas FROM amostras WHERE aula=? AND captura=?",
                (aula, captura),
            ).fetchone()
            if not dado or not json.loads(dado[0]).get("alinhamento"):
                raise ValueError("Sem alinhamento acústico utilizável.")
            if db.execute(
                """SELECT 1 FROM desempenho WHERE habilidade='pronúncia'
                 AND json_extract(detalhes,'$.captura')=? AND json_extract(detalhes,'$.resultado') NOT IN ('insuficiente','possivel_asr')""",
                (captura,),
            ).fetchone():
                raise ValueError("Amostra já avaliada.")
            if dados:
                dados["som"] = json.loads(dado[0]).get("som")
        db.execute(
            """INSERT INTO desempenho(aula,habilidade,evento,acertos,total,evidencia,instante,detalhes)
              VALUES(?,?,?,?,?,?,?,?)""",
            (
                aula,
                habilidade,
                evento,
                acertos,
                total,
                evidencia,
                iso(agora()),
                json.dumps(dados) if dados else None,
            ),
        )
        info = {"registrado": True, "evento": evento, "cenario": sessao["cenario"]}
        if nota_fsrs is not None:
            if not cartao or not dados or resultado in ped.INCERTOS or confianca < 0.5:
                raise ValueError("Revisão sem evidência suficiente.")
            if (resultado in {"ajuda", "explicacao", "parcial", "erro"}) != (
                nota_fsrs == 1
            ):
                raise ValueError("Nota incoerente com a tentativa.")
            info["fsrs"] = _revisar(db, aula, cartao, nota_fsrs, evento)
        plano = db.execute("SELECT plano FROM sessoes WHERE aula=?", (aula,)).fetchone()
        if plano and json.loads(plano[0]).get("modo") == "nivelamento":
            info["proxima_pergunta"] = ped.sondar(
                db, aula, json.loads(plano[0])["duracao"]
            )
        if dados and resultado in ped.ERROS and confianca >= 0.7:
            ultimas = [
                r
                for r in ped.tentativas(db)
                if r["habilidade"] == habilidade
                and r["conteudo"] == dados["conteudo"]
                and r["confianca"] >= 0.7
            ][-2:]
            if len(ultimas) == 2 and all(r["resultado"] in ped.ERROS for r in ultimas):
                info["solicitar_especialista"] = "dificuldade"
        return info


# Incorpora escuta de versões antigas sem copiar nem alterar os registros originais.
MEDIDAS = """
WITH medidas AS (
 SELECT aula, habilidade, acertos, total, evidencia, instante FROM desempenho WHERE detalhes IS NULL OR (json_extract(detalhes,'$.resultado') NOT IN ('insuficiente','possivel_asr') AND json_extract(detalhes,'$.confianca')>=0.5)
 UNION ALL
 SELECT id, 'compreensão oral', acertos, perguntas, 'Escuta no resumo anterior', fim
 FROM aulas WHERE fim IS NOT NULL AND perguntas>0 AND acertos BETWEEN 0 AND perguntas
 AND NOT EXISTS (SELECT 1 FROM desempenho d WHERE d.aula=aulas.id AND d.habilidade='compreensão oral')
)
"""


def _progressao(db, nivel, perfis=None):
    perfis = perfis or _habilidades(db)
    aptas = {
        k: ped.proximo(v["nivel"])
        for k, v in perfis.items()
        if v["nivel"]
        and not v["regressao"]
        and v["confianca"] >= 0.5
        and ped.proximo(v["nivel"])
    }
    return {
        "nivel_de_trabalho": nivel,
        "por_habilidade": aptas,
        "sondar_nivel": None,
        "reavaliar": [
            k
            for k, v in perfis.items()
            if v["regressao"] or (v["nivel"] and v["confianca"] < 0.5)
        ],
        "criterio": "Sondagens individuais, sem promoção global.",
    }


def _habilidades(db):
    dados = ped.avaliar(db, agora())
    for habilidade in METODOS:
        recentes = linhas(
            db,
            MEDIDAS
            + """SELECT aula,acertos,total,evidencia FROM medidas
            WHERE habilidade=? ORDER BY instante DESC LIMIT 10""",
            habilidade,
        )
        dados[habilidade] = {
            **dados[habilidade],
            "acertos": sum(r["acertos"] for r in recentes),
            "total": sum(r["total"] for r in recentes),
            "recentes": recentes[:3],
        }
    return dados


def _semana(db):
    limite = iso(agora() - timedelta(days=7))
    return {
        "desde_utc": limite,
        "aulas": linhas(
            db,
            "SELECT cenario,nivel,plano FROM aulas WHERE fim>=? ORDER BY fim DESC",
            limite,
        ),
        "habilidades": linhas(
            db,
            MEDIDAS
            + "SELECT habilidade,sum(acertos) AS acertos,sum(total) AS total FROM medidas WHERE instante>=? GROUP BY habilidade",
            limite,
        ),
        "revisoes": linhas(
            db,
            "SELECT nota,count(*) AS quantidade FROM revisoes WHERE instante>=? GROUP BY nota",
            limite,
        ),
        "padroes": linhas(
            db,
            "SELECT padrao,count(*) AS vezes FROM erros JOIN aulas ON aulas.id=erros.aula WHERE fim>=? GROUP BY padrao ORDER BY vezes DESC LIMIT 5",
            limite,
        ),
    }


def _estrategia(db, habilidades=None):
    habilidades = habilidades or _habilidades(db)
    taxas = {
        k: v["acertos"] / v["total"]
        for k, v in habilidades.items()
        if v["total"] and v["acertos"] < v["total"] and v["cor"] != "verde"
    }
    criticas = [
        h for h, r in habilidades.items() if r["regressao"] or r["dificuldades"]
    ]
    if criticas:
        foco = max(
            criticas,
            key=lambda h: (
                habilidades[h]["regressao"],
                len(habilidades[h]["dificuldades"]),
            ),
        )
    elif taxas:
        foco = min(taxas, key=taxas.get)
    elif db.execute(
        "SELECT 1 FROM cartoes WHERE vencimento<=?", (iso(agora()),)
    ).fetchone():
        foco = "vocabulário"
    else:
        erro = db.execute(
            "SELECT categoria FROM erros GROUP BY categoria ORDER BY count(*) DESC,max(id) DESC LIMIT 1"
        ).fetchone()
        foco = {
            "gramática": "gramática",
            "léxico": "vocabulário",
            "escuta": "compreensão oral",
        }.get(erro[0] if erro else None, "expressão oral")
    if habilidades[foco]["cor"] == "verde" and not (
        foco == "vocabulário"
        and db.execute(
            "SELECT 1 FROM cartoes WHERE vencimento<=?", (iso(agora()),)
        ).fetchone()
    ):
        foco = min(
            habilidades,
            key=lambda h: (
                habilidades[h]["cor"] == "verde",
                habilidades[h]["confianca"],
            ),
        )
    return {
        "foco": foco,
        "metodo": METODOS[foco],
        "evidencias": habilidades[foco]["recentes"],
    }


def progresso() -> dict[str, Any]:
    """Consulte nível, plano, aula aberta, evolução oral, erros e cartões para revisão."""
    with banco() as db:
        atual = db.execute("SELECT * FROM aulas WHERE fim IS NULL").fetchone()
        historico = linhas(
            db,
            """SELECT id, cenario, fim, nivel, resumo, plano, acertos, perguntas
            FROM aulas WHERE fim IS NOT NULL ORDER BY id DESC LIMIT 10""",
        )
        hoje = iso(agora())
        perfis = _habilidades(db)
        rel = db.execute(
            "SELECT corpo FROM relatorios ORDER BY aula DESC LIMIT 1"
        ).fetchone()
        ultimo = json.loads(rel[0]) if rel else None
        return {
            "nivel": historico[0]["nivel"] if historico else "A1 provisório",
            "cenarios": list(CENARIOS),
            "habilidades": perfis,
            "preferencias": ped.preferencias(db),
            "ultimo_relatorio": ultimo,
            "semana": _semana(db),
            "sugestao": _estrategia(db, perfis),
            "progressao": _progressao(
                db, historico[0]["nivel"] if historico else "A1", perfis
            ),
            "ultimas_analises": linhas(
                db,
                "SELECT referencia,captura,instante FROM amostras ORDER BY instante DESC LIMIT 5",
            ),
            "aula_atual": dict(atual) if atual else None,
            "ultimas_aulas": historico,
            "dificuldades": linhas(
                db,
                """SELECT categoria, padrao, count(*) AS ocorrencias,
                max(id) AS mais_recente FROM erros GROUP BY categoria, padrao
                ORDER BY ocorrencias DESC, mais_recente DESC LIMIT 10""",
            ),
            "exemplos_recentes": linhas(
                db, "SELECT * FROM erros ORDER BY id DESC LIMIT 5"
            ),
            "vocabulario": dict(
                db.execute(
                    """SELECT count(*) AS total,
                count(CASE WHEN ultima_nota>=3 THEN 1 END) AS acertados_na_ultima,
                count(CASE WHEN ultima_nota=1 THEN 1 END) AS esquecidos,
                count(CASE WHEN vencimento<=? THEN 1 END) AS pendentes,
                min(vencimento) AS primeira_revisao_utc FROM cartoes""",
                    (hoje,),
                ).fetchone()
            ),
            "esquecidos": linhas(
                db,
                """SELECT id, frances, portugues, vencimento FROM cartoes
                WHERE ultima_nota=1 ORDER BY vencimento LIMIT 10""",
            ),
            "fila": linhas(
                db,
                """SELECT id, frances, portugues, vencimento, ultima_nota
                FROM cartoes WHERE vencimento<=? ORDER BY vencimento, id LIMIT 15""",
                hoje,
            ),
        }


def iniciar(
    cenario: str | None = None,
    minutos: Literal[5, 15, 30, 45, 60] = 30,
    modo: Literal["aula", "nivelamento", "semanal", "livre"] = "aula",
) -> dict[str, Any]:
    """Abra ou retome a única aula ativa. Sem cenário, alterne a partir de trem."""
    with banco() as db:
        atual = db.execute("SELECT * FROM aulas WHERE fim IS NULL").fetchone()
        if atual and cenario and cenario != atual["cenario"]:
            raise ValueError(
                "Há uma aula em andamento. Retome ou encerre antes de trocar."
            )
        if minutos not in DURACOES:
            raise ValueError("Duração inválida.")
        if not atual:
            if cenario is None:
                proposto = db.execute(
                    "SELECT corpo FROM relatorios ORDER BY aula DESC LIMIT 1"
                ).fetchone()
                preferidos = ped.preferencias(db)["cenarios"]
                if preferidos:
                    recentes = [
                        r[0]
                        for r in db.execute(
                            "SELECT cenario FROM aulas ORDER BY id DESC LIMIT 10"
                        )
                    ]
                    cenario = min(
                        preferidos, key=lambda c: (c in recentes[:1], recentes.count(c))
                    )
                elif proposto:
                    cenario = json.loads(proposto[0])["proxima"]["cenario"]
            if cenario is None:
                ultima = db.execute(
                    "SELECT cenario FROM aulas ORDER BY id DESC LIMIT 1"
                ).fetchone()
                pos = list(CENARIOS).index(ultima[0]) + 1 if ultima else 0
                cenario = list(CENARIOS)[pos % len(CENARIOS)]
            if cenario not in CENARIOS:
                raise ValueError(f"Escolha entre {', '.join(CENARIOS)}.")
            aula = db.execute(
                "INSERT INTO aulas(cenario,inicio) VALUES(?,?)", (cenario, iso(agora()))
            ).lastrowid
            atual = aberta(db, aula)
        aula = atual["id"]
        sessao = db.execute(
            "SELECT plano,estado FROM sessoes WHERE aula=?", (aula,)
        ).fetchone()
        if not sessao:
            anterior = db.execute(
                "SELECT nivel FROM aulas WHERE fim IS NOT NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            rodada = db.execute(
                "SELECT count(*) FROM aulas WHERE cenario=? AND fim IS NOT NULL",
                (atual["cenario"],),
            ).fetchone()[0]
            plano = roteiro(
                atual["cenario"], 1, minutos, rodada, anterior[0] if anterior else "A1"
            )
            perfis = _habilidades(db)
            plano.update(_estrategia(db, perfis), modo=modo)
            agenda = ped.sequencia(
                db, agora(), perfis, plano["foco"], minutos, atual["cenario"]
            )
            plano.update(
                planejamento=agenda,
                justificativa=agenda["atual"]["justificativa"],
                desafio=agenda["atual"]["desafio"],
                nivel=agenda["atual"]["nivel_tarefa"],
                pronuncia=agenda["atual"]["pronuncia"],
            )
            plano["solicitar_especialista"] = (
                "reavaliacao"
                if modo == "nivelamento"
                or _progressao(db, plano["nivel"], perfis)["reavaliar"]
                else "abertura"
            )
            if modo == "semanal":
                plano.update(
                    balanco=_semana(db),
                    metodo="Recuperar erros e vocabulário da semana em outro contexto",
                )
            if modo == "nivelamento":
                plano.update(
                    metodo="Sondagem progressiva sem pistas",
                    sondagem={
                        nivel: roteiro(atual["cenario"], 1, nivel=nivel)["desafio"]
                        for nivel in NIVEIS
                    },
                )
            if modo == "livre":
                plano["metodo"] = "Conversação livre com reformulação ao final"
            db.execute(
                "INSERT INTO sessoes(aula,plano) VALUES(?,?)", (aula, json.dumps(plano))
            )
            estado = {"marca_utc": iso(agora())}
            db.execute(
                "UPDATE sessoes SET estado=? WHERE aula=?", (json.dumps(estado), aula)
            )
        else:
            plano, estado = map(json.loads, sessao)
            if "planejamento" not in plano:
                perfis = _habilidades(db)
                foco = _estrategia(db, perfis)["foco"]
                agenda = ped.sequencia(
                    db, agora(), perfis, foco, plano["duracao"], atual["cenario"]
                )
                plano.update(
                    planejamento=agenda,
                    justificativa=agenda["atual"]["justificativa"],
                    solicitar_especialista="abertura",
                )
                db.execute(
                    "UPDATE sessoes SET plano=? WHERE aula=?", (json.dumps(plano), aula)
                )
        plano.update(
            aula=aula,
            inicio=atual["inicio"],
            etapa_atual=atual["etapa"],
            ponto=atual["ponto"],
            estado=estado,
        )
        plano["minutos_previstos"] = (
            sum(plano["segundos_por_etapa"][: atual["etapa"]]) / 60
        )
        if plano.get("modo") == "nivelamento":
            plano["proxima_pergunta"] = ped.sondar(db, aula, plano["duracao"])
        return plano


def _tempo(db, aula, estado):
    agora_utc = agora()
    marca = estado.get("marca_utc")
    if marca and not estado.get("pausada"):
        segundos = (agora_utc - datetime.fromisoformat(marca)).total_seconds()
        if 1 <= segundos <= 180:
            db.execute(
                "INSERT OR IGNORE INTO atividade VALUES(?,?,?,?)",
                (aula, marca, iso(agora_utc), round(segundos, 2)),
            )
    estado["marca_utc"] = iso(agora_utc)


def marcar_etapa(
    aula: int,
    etapa: Annotated[int, Field(ge=1, le=7)],
    ponto: Texto,
    pergunta: Texto | None = None,
    turno: int | None = None,
    placar: str | None = None,
    preferencias: str | None = None,
    orientacao: Texto | None = None,
    pausada: bool | None = None,
) -> dict[str, Any]:
    """Salve a etapa que começa e uma nota curta para retomar depois."""
    with banco() as db:
        aberta(db, aula)
        row = db.execute("SELECT estado FROM sessoes WHERE aula=?", (aula,)).fetchone()
        if row:
            estado = json.loads(row[0])
            if turno is not None and turno < estado.get("turno", 0):
                raise ValueError("Turno antigo.")
            if (
                turno is not None
                and turno > estado.get("turno", -1)
                or pausada is not None
            ):
                _tempo(db, aula, estado)
            campos = dict(
                pergunta=pergunta,
                turno=turno,
                placar=placar,
                preferencias=preferencias,
                orientacao=orientacao,
                pausada=pausada,
            )
            estado.update({k: v for k, v in campos.items() if v is not None})
            db.execute(
                "UPDATE sessoes SET estado=? WHERE aula=?", (json.dumps(estado), aula)
            )
        db.execute(
            "UPDATE aulas SET etapa=?, ponto=? WHERE id=?", (etapa, ponto.strip(), aula)
        )
        return {"etapa": etapa, "agora_utc": iso(agora())}


def vocabulario(aula: int, frances: Texto, portugues: Texto) -> dict[str, Any]:
    """Inclua uma expressão já ensinada. Repetir a expressão preserva o agendamento FSRS."""
    chave = " ".join(frances.casefold().replace("’", "'").split())
    with banco() as db:
        aberta(db, aula)
        anterior = db.execute(
            "SELECT id, portugues FROM cartoes WHERE chave=?", (chave,)
        ).fetchone()
        if anterior:
            return {
                "cartao": anterior["id"],
                "novo": False,
                "portugues": anterior["portugues"],
            }
        agora_utc = agora()
        numero = db.execute(
            """INSERT INTO cartoes(chave, frances, portugues, criado_na)
            VALUES(?,?,?,?)""",
            (chave, frances.strip(), portugues.strip(), aula),
        ).lastrowid
        card = Card(card_id=numero, due=agora_utc)
        db.execute(
            "UPDATE cartoes SET estado=?, vencimento=? WHERE id=?",
            (card.to_json(), iso(card.due), numero),
        )
        return {"cartao": numero, "novo": True, "portugues": portugues}


def revisar(
    aula: int, cartao: int, nota: Literal[1, 2, 3, 4], evento: Texto | None = None
) -> dict[str, Any]:
    """Registre uma tentativa vencida. 1 esqueceu, 2 difícil, 3 bom, 4 fácil."""
    with banco() as db:
        return _revisar(db, aula, cartao, nota, evento)


def _revisar(db, aula, cartao, nota, evento):
    if registrado := _anterior(db, aula, "revisar", evento):
        return registrado
    aberta(db, aula)
    linha = db.execute("SELECT estado FROM cartoes WHERE id=?", (cartao,)).fetchone()
    if not linha:
        raise ValueError("Cartão desconhecido.")
    card = Card.from_json(linha[0])
    instante = agora()
    if card.due > instante:
        raise ValueError(f"Já agendado para {iso(card.due)}.")
    atualizado, log = Scheduler().review_card(card, Rating(nota), instante)
    db.execute(
        """UPDATE cartoes SET estado=?, vencimento=?, ultima_nota=? WHERE id=?""",
        (atualizado.to_json(), iso(atualizado.due), nota, cartao),
    )
    db.execute(
        "INSERT INTO revisoes(cartao,aula,nota,instante,log) VALUES(?,?,?,?,?)",
        (cartao, aula, nota, iso(instante), log.to_json()),
    )
    return _salvar(
        db,
        aula,
        "revisar",
        evento,
        {"cartao": cartao, "proxima_utc": iso(atualizado.due)},
    )


def registrar_erro(
    aula: int,
    categoria: Literal["gramática", "léxico", "escuta", "registro"],
    padrao: Texto,
    tentativa: Texto,
    correcao: Texto,
    evento: Texto | None = None,
) -> dict[str, Any]:
    """Guarde um erro confirmado, com rótulo estável para contar reincidências."""
    with banco() as db:
        if registrado := _anterior(db, aula, "registrar_erro", evento):
            return registrado
        aberta(db, aula)
        erro = db.execute(
            """INSERT INTO erros(aula,categoria,padrao,tentativa,correcao)
            VALUES(?,?,?,?,?)""",
            (aula, categoria, padrao.strip().casefold(), tentativa, correcao),
        )
        return _salvar(db, aula, "registrar_erro", evento, {"erro": erro.lastrowid})


def backup() -> dict[str, Any]:
    """Faça uma cópia consistente do SQLite na pasta privada de backups."""
    destino = PASTA / "backups" / agora().strftime("%Y%m%dT%H%M%S%fZ.sqlite3")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with (
        closing(sqlite3.connect(PASTA / "romandie.sqlite3")) as origem,
        closing(sqlite3.connect(destino)) as copia,
    ):
        origem.backup(copia)
    return {"arquivo": str(destino)}


def encerrar(
    aula: int,
    resumo: Texto,
    plano: Texto,
    nivel: NIVEL,
    acertos: int | None = None,
    perguntas: int | None = None,
) -> dict[str, Any]:
    """Feche com nível de trabalho, resumo e plano. Só conte perguntas de áudio ouvido."""
    if (acertos, perguntas) != (None, None) and (
        acertos is None
        or perguntas is None
        or not 0 <= acertos <= perguntas
        or perguntas < 1
    ):
        raise ValueError("Informe o par acertos e perguntas válido ou omita ambos.")
    with banco() as db:
        aberta(db, aula)
        if (
            perguntas is not None
            and not db.execute(
                "SELECT 1 FROM desempenho WHERE aula=? AND habilidade='compreensão oral'",
                (aula,),
            ).fetchone()
        ):
            db.execute(
                "INSERT INTO desempenho(aula,habilidade,evento,acertos,total,evidencia,instante) VALUES(?,?,?,?,?,?,?)",
                (
                    aula,
                    "compreensão oral",
                    "balanço",
                    acertos,
                    perguntas,
                    "Perguntas de áudio na aula",
                    iso(agora()),
                ),
            )
        db.execute(
            """UPDATE aulas SET fim=?, resumo=?, plano=?, nivel=?, acertos=?, perguntas=?
            WHERE id=?""",
            (iso(agora()), resumo, plano, nivel, acertos, perguntas, aula),
        )
        registro = db.execute(
            "SELECT plano,estado FROM sessoes WHERE aula=?", (aula,)
        ).fetchone()
        minutos = 30
        if registro:
            minutos = json.loads(registro[0]).get("duracao", 30)
            _tempo(db, aula, json.loads(registro[1]))
        perfis = _habilidades(db)
        foco = _estrategia(db, perfis)["foco"]
        agenda = ped.sequencia(db, agora(), perfis, foco, minutos)
        corpo = ped.relatorio(db, aula, perfis, agenda)
        db.execute("INSERT INTO relatorios VALUES(?,?)", (aula, json.dumps(corpo)))
    resultado = {"aula": aula, "encerrada": True, "nivel": nivel, "relatorio": corpo}
    try:
        resultado.update(backup())
    except (OSError, sqlite3.Error) as exc:
        resultado["aviso"] = f"Aula salva. Repita o backup. {exc}"
    return resultado


def planejar(
    aula: int, motivo: Literal["abertura", "dificuldade", "reavaliacao"] = "abertura"
) -> dict[str, Any]:
    """Reserve uma única delegação ao teacher_fr por motivo. A conversa principal faz a chamada nativa."""
    with banco() as db:
        aberta(db, aula)
        if _anterior(db, aula, "planejar", motivo):
            return {"delegar": False, "motivo": "Reserva já usada nesta aula."}
        return _salvar(
            db,
            aula,
            "planejar",
            motivo,
            {"delegar": True, "agente": "teacher_fr", "motivo": motivo},
        )


def preferencias(
    objetivos: Texto | None = None,
    meta_minutos: Annotated[int, Field(ge=5, le=10080)] | None = None,
    cenarios: list[str] | None = None,
) -> dict[str, Any]:
    """Consulte ou atualize objetivos pessoais, meta semanal e ordem de temas preferidos."""
    if cenarios and not set(cenarios) <= set(CENARIOS):
        raise ValueError("Cenário inválido")
    with banco() as db:
        for chave, valor in dict(
            objetivos=objetivos, meta_minutos=meta_minutos, cenarios=cenarios
        ).items():
            if valor is not None:
                db.execute(
                    "INSERT INTO preferencias VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
                    (chave, json.dumps(valor)),
                )
        return ped.preferencias(db)


def relatorio(aula: int) -> dict[str, Any]:
    """Consulte o relatório salvo de uma aula concluída."""
    with banco() as db:
        row = db.execute(
            "SELECT corpo FROM relatorios WHERE aula=?", (aula,)
        ).fetchone()
        if not row:
            raise ValueError(
                "Aula aberta ou sem relatório estruturado anterior à migração."
            )
        return json.loads(row[0])
