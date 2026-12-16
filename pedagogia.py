"""Regras pedagógicas locais. Os descritores das tarefas e o índice numérico têm papéis distintos."""

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Literal

from curso import CENARIOS, METODOS, NIVEIS, indicador, perfil, roteiro

Resultado = Literal[
    "independente",
    "hesitacao",
    "autocorrecao",
    "ajuda",
    "explicacao",
    "parcial",
    "erro",
    "insuficiente",
    "possivel_asr",
]
Modalidade = Literal["oral", "escuta", "leitura", "escrita"]
VALIDAS = {
    "compreensão oral": {"escuta"},
    "expressão oral": {"oral"},
    "pronúncia": {"oral"},
    "fluência": {"oral"},
    "leitura": {"leitura"},
    "escrita": {"escrita"},
}
INCERTOS = {"insuficiente", "possivel_asr"}
ERROS = {"parcial", "erro"}
PESOS = {
    "independente": 1,
    "hesitacao": 0.85,
    "autocorrecao": 0.8,
    "ajuda": 0.5,
    "explicacao": 0.25,
    "parcial": 0.5,
    "erro": 0,
}


def tentativas(db, aula=None):
    sql = """SELECT d.*,a.cenario FROM desempenho d JOIN aulas a ON a.id=d.aula WHERE d.detalhes IS NOT NULL"""
    args = ()
    if aula is not None:
        sql += " AND d.aula=?"
        args = (aula,)
    for linha in db.execute(sql + " ORDER BY d.instante,d.rowid", args):
        r = dict(linha)
        r.update(json.loads(r.pop("detalhes")))
        yield r


def certa(r):
    return (
        r["independente"]
        and r["resultado"] in {"independente", "hesitacao", "autocorrecao"}
        and r["confianca"] >= 0.7
    )


def pontos(lista):
    if not lista:
        return None
    amostra = lista[-10:]
    return round(
        100
        * sum(r["acertos"] / r["total"] * PESOS[r["resultado"]] for r in amostra)
        / len(amostra),
        1,
    )


def proximo(n):
    if n == NIVEIS[-1]:
        return None
    return NIVEIS[NIVEIS.index(n) + 1] if n else NIVEIS[0]


def consistentes(janela):
    inicio = datetime.fromisoformat(janela[-1]["instante"]) - timedelta(days=42)
    ok = [
        r
        for r in janela[-8:]
        if certa(r) and datetime.fromisoformat(r["instante"]) >= inicio
    ]
    return (
        len(ok) >= 5
        and len({r["aula"] for r in ok}) >= 3
        and len({r["cenario"] for r in ok}) >= 2
        and len({r["instante"][:10] for r in ok}) >= 2
        and len({r["tipo"] for r in ok}) >= 2
        and all(certa(r) for r in janela[-2:])
    )


def classificar(lista, agora):
    # Reconstituição cronológica por habilidade e por nível, sem juntar acertos de escalas distintas.
    niveis = defaultdict(list)
    historico = []
    nivel = None
    alerta = False
    for r in lista:
        n = r["nivel"]
        if r["confianca"] < 0.7:
            continue
        provas = niveis[n]
        provas.append(r)
        if consistentes(provas):
            if nivel is None or NIVEIS.index(n) >= NIVEIS.index(nivel):
                if n != nivel or alerta:
                    historico.append(
                        {
                            "instante": r["instante"],
                            "nivel": n,
                            "motivo": "transferência independente",
                        }
                    )
                nivel = n
                alerta = False
        if n != nivel:
            continue
        ultimas = provas[-3:]
        if (
            len({x["aula"] for x in ultimas}) == 3
            and all(x["resultado"] in ERROS and x["independente"] for x in ultimas)
            and datetime.fromisoformat(r["instante"])
            - datetime.fromisoformat(ultimas[0]["instante"])
            <= timedelta(days=21)
        ):
            if not alerta:
                historico.append(
                    {
                        "instante": r["instante"],
                        "nivel": nivel,
                        "motivo": "reavaliar após três falhas independentes",
                    }
                )
            alerta = True
            # Reavaliar, sem inferir capacidade num nível inferior nunca testado.
    relevantes = niveis[nivel] if nivel else lista
    recentes = [
        r
        for r in relevantes
        if agora - datetime.fromisoformat(r["instante"]) <= timedelta(days=42)
    ]
    confianca = (
        min(1, len(recentes) / 8)
        * min(1, len({r["aula"] for r in recentes}) / 3)
        * min(1, len({r["cenario"] for r in recentes}) / 2)
    )
    if recentes:
        confianca *= sum(x["confianca"] for x in recentes) / len(recentes)
    return dict(
        nivel=nivel,
        subdivisao="reavaliar"
        if alerta
        else ("estável" if nivel and confianca >= 0.55 else "em observação"),
        pontos=pontos(relevantes),
        confianca=round(confianca, 2),
        evidencias=len(lista),
        historico=historico,
        regressao=alerta,
        ultima_avaliacao=lista[-1]["instante"] if lista else None,
        proximo_nivel=(lista[-1]["nivel"] if lista else "Pré-A1")
        if not nivel
        else (nivel if alerta or confianca < 0.5 else proximo(nivel)),
    )


def conteudo(registros, vencimentos):
    estado = "identificada"
    positivos = []
    erros = 0
    reincidencias = 0
    espontaneas = 0
    for r in registros:
        if r["resultado"] in ERROS:
            if estado in {"consolidada", "dominada", "reincidente"}:
                estado = "reincidente"
                reincidencias += 1
            else:
                estado = "identificada" if erros == 0 else "em aprendizagem"
            erros += 1
            positivos = []
        elif certa(r):
            positivos.append(r)
            espontaneas += int(r["espontanea"])
            if consistentes(positivos):
                estado = "dominada"
            elif len({p["aula"] for p in positivos}) >= 2:
                estado = "consolidada"
            else:
                estado = "em recuperação" if erros else "em aprendizagem"
        else:
            positivos = []
            estado = "em aprendizagem"
    ultimo = registros[-1]
    cartao = next((r["cartao"] for r in reversed(registros) if r["cartao"]), None)
    retencao = (
        (
            datetime.fromisoformat(positivos[-1]["instante"])
            - datetime.fromisoformat(positivos[0]["instante"])
        ).days
        if len(positivos) > 1
        else None
    )
    return dict(
        conteudo=ultimo["conteudo"],
        estado=estado,
        frequencia=len(registros),
        erros=erros,
        reincidencias=reincidencias,
        espontaneas=espontaneas,
        gravidade=max(
            (r["gravidade"] for r in registros if r["resultado"] in ERROS), default=0
        ),
        acertos_posteriores=len(positivos),
        retencao_dias=retencao,
        cartao=cartao,
        proxima_revisao=vencimentos.get(cartao),
        ultima=ultimo["instante"],
        cor="verde"
        if estado == "dominada"
        else "vermelho"
        if estado in {"identificada", "reincidente"} or (erros >= 2 and not positivos)
        else "amarelo",
    )


def avaliar(db, agora):
    agrupado = defaultdict(list)
    vencimentos = dict(db.execute("SELECT id,vencimento FROM cartoes"))
    for r in tentativas(db):
        if r["resultado"] not in INCERTOS and r["confianca"] >= 0.5:
            agrupado[r["habilidade"]].append(r)
    perfis = {}
    for h in METODOS:
        lista = agrupado[h]
        medidas = classificar(lista, agora)
        grupos = defaultdict(list)
        for r in lista:
            grupos[r["conteudo"]].append(r)
        temas = [conteudo(itens, vencimentos) for itens in grupos.values()]
        temas.sort(
            key=lambda t: (
                t["estado"] == "reincidente",
                t["gravidade"],
                t["erros"],
                t["ultima"],
            ),
            reverse=True,
        )
        if h == "pronúncia":
            sons = defaultdict(list)
            for r in lista:
                if r.get("som"):
                    sons[r["som"]].append(r)
            medidas["por_som"] = {
                som: {
                    **conteudo(amostras, vencimentos),
                    "historico": [
                        {
                            "instante": x["instante"],
                            "resultado": x["resultado"],
                            "captura": x["captura"],
                        }
                        for x in amostras
                    ],
                }
                for som, amostras in sons.items()
            }
        dominados = [x["conteudo"] for x in temas if x["cor"] == "verde"]
        prioridades = [x["conteudo"] for x in temas if x["cor"] == "vermelho"]
        estudo = [x["conteudo"] for x in temas if x["cor"] == "amarelo"]
        alvo = (
            prioridades
            or estudo
            or ["transferência em outro contexto" if lista else "sondagem inicial"]
        )[0]
        perfis[h] = {
            **medidas,
            "conteudos": temas,
            "nivel_praticado": lista[-1]["nivel"] if lista else None,
            "dominados": dominados,
            "dificuldades": prioridades,
            "aprendizagem": estudo,
            "fortes": [
                x["conteudo"]
                for x in temas
                if x["estado"] in {"consolidada", "dominada"}
            ],
            "objetivo": f"{METODOS[h]} — {alvo}",
            "cor": "cinza"
            if not lista
            else "vermelho"
            if prioridades or medidas["regressao"]
            else "verde"
            if medidas["nivel"] and dominados and not estudo
            else "amarelo",
        }
    return perfis


# Perguntas originais, do reconhecimento apoiado à reformulação e à mediação.
PROVAS = [
    (
        "apresentação",
        "Bonjour ! Comment vous appelez-vous ?",
        "Nome ou identificação simples.",
    ),
    (
        "perguntas",
        "Vous habitez où en ce moment ?",
        "Compreender a pergunta e indicar um local.",
    ),
    (
        "vocabulário passivo",
        "À la gare, une voie, c’est pour un train ou pour un avion ?",
        "Entender a alternativa.",
    ),
    (
        "vocabulário ativo",
        "Qu’est-ce qu’il vous faut pour prendre le train ?",
        "Recuperar uma palavra sem opções.",
    ),
    (
        "gramática",
        "Qu’avez-vous fait hier après le travail ?",
        "Situar uma ação no passado.",
    ),
    (
        "conversa espontânea",
        "Qu’est-ce qui vous plaît dans votre métier ?",
        "Desenvolver a resposta e interagir.",
    ),
    (
        "pronúncia",
        "Dites au guichet « un train ».",
        "Inteligibilidade com amostra acústica, sem nota de sotaque.",
    ),
    (
        "entonação",
        "Pouvez-vous dire « ça joue » comme une question ?",
        "Comparar contornos com áudio.",
    ),
    (
        "fluência",
        "Racontez votre trajet habituel, à votre rythme.",
        "Manter a sequência de ideias.",
    ),
    (
        "escuta",
        "Le train de Lausanne est annoncé voie huit, avec dix minutes de retard.",
        "Tocar sem legenda. Depois perguntar « De quelle voie part-il ? »",
    ),
    (
        "improvisação",
        "Le dernier train vient de partir. Que proposez-vous ?",
        "Negociar uma alternativa.",
    ),
    (
        "argumentação",
        "Faut-il privilégier le télétravail en Suisse romande ?",
        "Defender uma opinião e antecipar objeção.",
    ),
    (
        "reformulação",
        "Comment expliqueriez-vous ce problème à un collègue débutant ?",
        "Reformular sem perder a nuance.",
    ),
    (
        "autonomia",
        "La régie refuse votre dossier. Comment allez-vous poursuivre la discussion ?",
        "Obter informações e propor uma solução.",
    ),
]


def sondar(db, aula, minutos):
    nivel = 0
    vistos = set()
    indice = 0
    for r in tentativas(db, aula):
        if (
            r["modalidade"] not in ("oral", "escuta")
            or r["evento"] in vistos
            or r["resultado"] == "possivel_asr"
        ):
            continue
        vistos.add(r["evento"])
        if r["resultado"] == "insuficiente" or r["confianca"] < 0.7:
            # Avance sem penalizar se a tarefa foi proposta e faltou evidência.
            indice += 1
            continue
        if certa(r) and r["resultado"] == "independente":
            nivel = min(nivel + 1, NIVEIS.index(r["nivel"]) + 1, len(NIVEIS) - 1)
        elif not certa(r):
            nivel = max(0, nivel - 1)
        indice += 1
    # Nas sessões curtas priorize tarefas de comunicação e marque o resto como pendente.
    ordem = {5: [0, 1, 3, 9, 10], 15: [0, 1, 2, 3, 5, 6, 9, 10, 11, 12]}.get(
        minutos, list(range(len(PROVAS)))
    )
    if minutos >= 45:
        ordem.extend([10, 11, 12, 13])
    if minutos == 60:
        ordem.extend([8, 9, 10, 11, 12, 13])
    if indice >= len(ordem):
        return {
            "concluida": True,
            "turnos": indice,
            "instrucao": "Resumir evidências e lacunas. Sem classificação definitiva.",
        }
    tipo, fala, criterio = PROVAS[ordem[indice]]
    if indice >= len(PROVAS):
        cena = roteiro(
            "reuniao" if indice < 18 else "negociacao",
            1,
            minutos,
            indice,
            NIVEIS[nivel],
        )
        fala = cena["ditado"] if tipo == "escuta" else cena["abertura"]
        criterio = (
            cena["escuta"]["question"]
            if tipo == "escuta"
            else criterio + " " + cena["desafio"]
        )
    habilidade = {
        "perguntas": "compreensão oral",
        "escuta": "compreensão oral",
        "vocabulário ativo": "vocabulário",
        "vocabulário passivo": "vocabulário",
        "gramática": "gramática",
        "fluência": "fluência",
        "pronúncia": "pronúncia",
        "entonação": "pronúncia",
    }.get(tipo, "expressão oral")
    return {
        "concluida": False,
        "habilidade": habilidade,
        "indicador": indicador(habilidade, NIVEIS[nivel]),
        "turno": indice + 1,
        "tipo": tipo,
        "fala_base": fala,
        "criterio": criterio,
        "nivel_tarefa": NIVEIS[nivel],
        "adaptacao": [
            "Use gestos ou escolha entre duas opções.",
            "Uma frase curta de cada vez.",
            "Peça um detalhe concreto.",
            "Introduza um imprevisto.",
            "Peça justificativa e contraponto.",
            "Mude o registro e peça precisão.",
            "Explore implícitos e reformulação sutil.",
        ][nivel],
        "instrucao": "Adapte a fala ao nível e conecte-a à resposta anterior. No ditado esconda o texto. Registre o nível efetivamente solicitado.",
    }


def preferencias(db):
    retorno = {
        "objetivos": "Trabalhar e morar na Suíça romanda. Tecnologia, entrevistas, IA e criação de conteúdo.",
        "meta_minutos": 90,
        "cenarios": [],
    }
    retorno.update(
        {
            k: json.loads(v)
            for k, v in db.execute("SELECT chave,valor FROM preferencias")
        }
    )
    return retorno


def sequencia(db, agora, habilidades, foco, minutos, cenario_atual=None):
    pref = preferencias(db)
    ultimas = list(
        db.execute(
            "SELECT cenario,fim,plano,nivel FROM aulas WHERE fim IS NOT NULL ORDER BY id DESC LIMIT 10"
        )
    )
    ultima = ultimas[0] if ultimas else None
    ids = list(CENARIOS)
    anterior = cenario_atual or (ultima["cenario"] if ultima else None)
    if anterior in ids:
        pos = ids.index(anterior) + 1
        ids = ids[pos:] + ids[:pos]
    # Preferências explícitas ganham prioridade. Rode os temas para testar transferência.
    ordem = list(
        dict.fromkeys([s for s in pref["cenarios"] if s != anterior and s in ids] + ids)
    )
    if pref["cenarios"]:
        ordem.sort(
            key=lambda c: (
                c not in pref["cenarios"],
                sum(x["cenario"] == c for x in ultimas),
            )
        )
    vencidos = [
        dict(x)
        for x in db.execute(
            "SELECT id,frances FROM cartoes WHERE vencimento<=? ORDER BY vencimento LIMIT 8",
            (agora.isoformat(timespec="microseconds"),),
        )
    ]
    recorrentes = [
        r[0]
        for r in db.execute(
            "SELECT padrao FROM erros GROUP BY padrao HAVING count(*)>=2 ORDER BY count(*) DESC LIMIT 5"
        )
    ]
    ativos = set(habilidades["vocabulário"]["dominados"])
    resolvidos = {x for h in habilidades.values() for x in h["dominados"]}
    recorrentes = [x for x in recorrentes if x not in resolvidos]
    sons = habilidades["pronúncia"]["por_som"]
    sons_ativos = [s for s in sons if sons[s]["cor"] != "verde"]
    sons_ativos.sort(
        key=lambda s: (
            sons[s]["cor"] == "vermelho",
            sons[s]["gravidade"],
            sons[s]["ultima"],
        ),
        reverse=True,
    )
    prioridades = [foco] + [
        k for k, v in habilidades.items() if v["cor"] == "vermelho" and k != foco
    ]
    if vencidos and "vocabulário" not in prioridades:
        prioridades.append("vocabulário")
    for cor in ("amarelo", "cinza"):
        candidatas = sorted(
            (
                k
                for k, h in habilidades.items()
                if h["cor"] == cor and k not in prioridades
            ),
            key=lambda k: (k in {"leitura", "escrita"}, habilidades[k]["confianca"]),
        )
        prioridades.extend(candidatas[: max(0, 3 - len(prioridades))])
    pausa = (
        (agora.date() - datetime.fromisoformat(ultima["fim"]).date()).days
        if ultima
        else None
    )

    def construir(cenario, i):
        h = prioridades[i % len(prioridades)]
        alvo = habilidades[h]
        # A anotação do professor na aula anterior é só uma referência de trabalho.
        # Nunca projetar o nível de outra competência sobre uma habilidade não avaliada.
        n = alvo["nivel"] or alvo["nivel_praticado"] or "A1"
        sondagem = bool(
            alvo["nivel"]
            and alvo["cor"] == "verde"
            and alvo["confianca"] >= 0.55
            and alvo["proximo_nivel"]
            and (pausa or 0) < 14
        )
        if sondagem:
            n = alvo["proximo_nivel"]
        rodada = db.execute(
            "SELECT count(*) FROM aulas WHERE cenario=?", (cenario,)
        ).fetchone()[0]
        if cenario_atual == cenario:
            rodada = max(0, rodada - 1)
        base = roteiro(cenario, 1, minutos, rodada, n)
        treino = base["pronuncia"]
        if sons_ativos:
            from pronuncia import exercicio

            som = sons_ativos[i % len(sons_ativos)]
            treino = exercicio(som, sons[som]["frequencia"] + i)
            treino["task"] = "Compare o contraste e faça shadowing. Repita sem modelo."
        motivos = []
        if sondagem:
            motivos.append(
                "Sondar o próximo nível em uma tarefa nova, sem alterar a estimativa atual."
            )
        if pausa is not None and pausa >= 14:
            motivos.append(
                f"Retorno após {pausa} dias. Verificar retenção sem rebaixar o nível."
            )
        if alvo["regressao"]:
            motivos.append("Reavaliar falhas repetidas no nível já demonstrado.")
        if alvo["dificuldades"]:
            motivos.append(
                "Prioridade observada — " + ", ".join(alvo["dificuldades"][:3])
            )
        if vencidos:
            motivos.append("Há cartões FSRS vencidos para recuperação ativa.")
        if not motivos:
            motivos.append(
                "Verificar transferência num contexto novo."
                if alvo["evidencias"]
                else "Coletar evidências sobre " + h + "."
            )
        if recorrentes:
            motivos.append("Rever padrões ainda ativos — " + ", ".join(recorrentes))
        return {
            "cenario": cenario,
            "titulo": perfil()[cenario]["name"],
            "minutos": minutos,
            "foco": h,
            "nivel_tarefa": n,
            "indicador": indicador(h, n),
            "objetivo": base["objetivo"],
            "justificativa": " ".join(motivos),
            "metodo": alvo["objetivo"],
            "abertura": base["abertura"],
            "desafio": base["desafio"],
            "imprevisto": base["imprevisto"],
            "criterios": base["criterios"],
            "etapas": base["etapas"],
            "pronuncia": treino,
            "escuta": base["escuta"],
            "dialogo": base["dialogo"],
            "acertos_recentes": [
                r["evidencia"] for r in alvo["recentes"] if r["acertos"] == r["total"]
            ],
            "palavras_novas": [t for t in base["termos"] if t.casefold() not in ativos],
            "transferir_sem_modelo": [
                t for t in base["termos"] if t.casefold() in ativos
            ],
            "verificar": alvo["objetivo"],
            "contexto_pessoal": pref["objetivos"],
        }

    proximas = [construir(c, i) for i, c in enumerate(ordem[:3])]
    metas = {
        k: {
            "nivel": v["proximo_nivel"],
            "objetivo": v["objetivo"],
            "indicador": indicador(k, v["proximo_nivel"] or "C2"),
            "tarefa": perfil()[proximas[0]["cenario"]]["levels"][
                v["proximo_nivel"] or "C2"
            ],
        }
        for k, v in habilidades.items()
    }
    return {
        "atual": construir(cenario_atual, 0) if cenario_atual else None,
        "proximas": proximas,
        "semana": {
            "meta_minutos": pref["meta_minutos"],
            "objetivos": [a["titulo"] + " — " + a["verificar"] for a in proximas],
            "cartoes": vencidos,
        },
        "mes": [
            "Sondar " + foco + " em " + proximas[0]["titulo"],
            "Praticar " + habilidades[foco]["objetivo"],
            "Transferir para " + proximas[1]["titulo"],
            "Reavaliar de forma independente em " + proximas[2]["titulo"],
        ],
        "metas_cefr": metas,
        "ultima_orientacao": ultima["plano"] if ultima else None,
        "evitar_repetir": sorted(ativos),
        "dias_sem_aula": pausa,
    }


def relatorio(db, aula, perfis, agenda):
    linha = db.execute("SELECT * FROM aulas WHERE id=?", (aula,)).fetchone()
    itens = list(tentativas(db, aula))
    contagem = Counter(
        r["resultado"] if r["confianca"] >= 0.5 else "insuficiente" for r in itens
    )
    itens = [
        x for x in itens if x["confianca"] >= 0.5 and x["resultado"] not in INCERTOS
    ]
    anterior = db.execute(
        "SELECT corpo FROM relatorios ORDER BY aula DESC LIMIT 1"
    ).fetchone()
    antes = json.loads(anterior[0])["competencias"] if anterior else {}
    competencias = {
        k: {
            chave: v[chave]
            for chave in (
                "nivel",
                "pontos",
                "confianca",
                "cor",
                "evidencias",
                "regressao",
            )
        }
        for k, v in perfis.items()
    }
    mudancas = {
        k: {"antes": antes[k], "depois": v}
        for k, v in competencias.items()
        if k in antes and v["evidencias"] > antes[k]["evidencias"]
    }
    return {
        "aula": aula,
        "tema": linha["cenario"],
        "nivel_de_trabalho": linha["nivel"],
        "fim": linha["fim"],
        "resumo": linha["resumo"],
        "segundos_ativos": db.execute(
            "SELECT sum(segundos) FROM atividade WHERE aula=?", (aula,)
        ).fetchone()[0],
        "competencias": competencias,
        "resultados": dict(contagem),
        "evolucao": mudancas,
        "objetivos_alcancados": [r["evidencia"] for r in itens if certa(r)],
        "erros": [r["evidencia"] for r in itens if r["resultado"] in ERROS]
        + [x[0] for x in db.execute("SELECT padrao FROM erros WHERE aula=?", (aula,))],
        "vocabulario_introduzido": [
            x[0]
            for x in db.execute(
                "SELECT frances FROM cartoes WHERE criado_na=?", (aula,)
            )
        ],
        "vocabulario_recuperado": [
            x[0]
            for x in db.execute(
                "SELECT DISTINCT c.frances FROM cartoes c JOIN revisoes r ON c.id=r.cartao WHERE r.aula=? AND nota>=3",
                (aula,),
            )
        ],
        "dificuldades_foneticas": perfis["pronúncia"]["dificuldades"],
        "sons_a_praticar": [
            s for s, x in perfis["pronúncia"]["por_som"].items() if x["cor"] != "verde"
        ],
        "vocabulario_dominado": [
            r["conteudo"]
            for r in itens
            if r["habilidade"] == "vocabulário"
            and r["conteudo"] in perfis["vocabulário"]["dominados"]
        ],
        "pontos_fortes": {k: v["fortes"] for k, v in perfis.items() if v["fortes"]},
        "prioridades": [
            v["objetivo"] for v in perfis.values() if v["cor"] == "vermelho"
        ],
        "proxima": agenda["proximas"][0],
        "planejamento": agenda,
    }
