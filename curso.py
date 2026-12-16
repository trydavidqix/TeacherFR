"""Planos de aula. Os dados nos diálogos são fictícios."""

import json
from functools import lru_cache
from pathlib import Path

ETAPAS = [
    ("Conversa livre", 3),
    ("Recuperação de erros e cartões", 5),
    ("Vocabulário em contexto", 5),
    ("Simulação", 7),
    ("Escuta e pronúncia", 5),
    ("Teste sem pistas", 3),
    ("Balanço e próximo passo", 2),
]

IDS = (
    "trem",
    "aluguel",
    "entrevista",
    "software",
    "mercado",
    "restaurante",
    "academia",
    "vlog",
    "amigos",
    "trabalho",
    "reuniao",
    "atendimento",
    "networking",
    "negociacao",
    "patrocinio",
    "ia",
    "aplicativo",
    "conteudo",
    "streaming",
    "gaming",
    "commune",
    "rotina",
)
# O JSON é a fonte única dos roteiros. Preservamos a interface de tuplas original.
_DADOS = json.loads(
    Path(__file__).with_name("teacher_fr.json").read_text(encoding="utf-8")
)
CENARIOS = {c["id"]: (*c["core"], c["vocabulary"]) for c in _DADOS["scenarios"]}

DURACOES = (5, 15, 30, 45, 60)
NIVEIS = ("Pré-A1", "A1", "A2", "B1", "B2", "C1", "C2")
METODOS = {
    "compreensão oral": "Ditado sem legenda e confirmação de um detalhe",
    "expressão oral": "Roleplay com imprevisto e reformulação",
    "pronúncia": "Pares mínimos e shadowing com uma segunda tentativa",
    "gramática": "Recuperação ativa de uma estrutura em duas frases novas",
    "vocabulário": "Active recall de cartões FSRS vencidos em contexto",
    "fluência": "Conversa livre com reconto sem roteiro",
    "leitura": "Localizar uma condição num aviso ou contrato",
    "escrita": "Redigir e revisar uma mensagem para o interlocutor",
}


def validar(perfil):
    if set(perfil["indicadores"]) != set(METODOS) or any(
        set(itens) != set(NIVEIS) or not all(itens.values())
        for itens in perfil["indicadores"].values()
    ):
        raise ValueError("Indicadores de competência incompletos.")
    cenas = perfil["scenarios"]
    ids = [c["id"] for c in cenas]
    if len(set(ids)) != len(ids) or set(ids) != set(IDS):
        raise ValueError("IDs inválidos, ausentes ou duplicados em teacher_fr.json")
    for cena in cenas:
        if (
            set(cena["levels"]) != set(NIVEIS)
            or cena["vocabulary"] != CENARIOS[cena["id"]][4]
        ):
            raise ValueError(f"Níveis ou vocabulário incoerentes em {cena['id']}")
        for chave in (
            "name",
            "description",
            "goal",
            "swiss",
            "criteria",
            "opening",
            "twist",
        ):
            if not cena[chave]:
                raise ValueError(chave)
        for chave in ("questions", "dialogues", "twists", "listening", "pronunciation"):
            if len(cena[chave]) < 2:
                raise ValueError(chave)
    return {c["id"]: c for c in cenas}


@lru_cache
def perfil():
    return validar(_DADOS)


def roteiro(cenario, etapa, minutos=30, rodada=0, nivel="A1"):
    if minutos not in DURACOES:
        raise ValueError("Duração inválida.")
    meta, _, _, _, termos = CENARIOS[cenario]
    cena = perfil()[cenario]

    def variante(chave):
        itens = cena[chave]
        return itens[rodada % len(itens)]

    # Escalar em segundos mantém as sete etapas mesmo numa aula de cinco minutos.
    segundos = [m * minutos * 2 for _, m in ETAPAS]
    return {
        "cenario": cenario,
        "objetivo": meta,
        "abertura": variante("questions"),
        "imprevisto": variante("twists"),
        "ditado": variante("listening")["text"],
        "termos": termos,
        "etapas": [(nome, s / 60) for (nome, _), s in zip(ETAPAS, segundos)],
        "etapa_atual": etapa,
        "minutos_previstos": sum(segundos[:etapa]) / 60,
        "duracao": minutos,
        "segundos_por_etapa": segundos,
        "variacao": rodada + 1,
        "dialogo": variante("dialogues"),
        "escuta": variante("listening"),
        "pronuncia": variante("pronunciation"),
        "regional": cena["swiss"],
        "nivel": nivel,
        "desafio": cena["levels"][nivel],
        "criterios": cena["criteria"],
    }


def indicador(habilidade, nivel):
    """Tarefas indicativas locais inspiradas no CEFR, sem pretensão de certificação."""
    return _DADOS["indicadores"][habilidade][nivel]
