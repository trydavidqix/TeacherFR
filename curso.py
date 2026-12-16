"""Planos de aula. Os dados nos diálogos são fictícios."""

import json
from pathlib import Path
from functools import lru_cache

ETAPAS = [
    ("Conversa livre", 3),
    ("Recuperação de erros e cartões", 5),
    ("Vocabulário em contexto", 5),
    ("Simulação", 7),
    ("Escuta e pronúncia", 5),
    ("Teste sem pistas", 3),
    ("Balanço e próximo passo", 2),
]

# Meta, fala do interlocutor, imprevisto, áudio para ditado, vocabulário.
CENARIOS = {
    "trem": (
        "Comprar uma ida simples de Genève-Cornavin a Lausanne e confirmar a via.",
        "Bonjour ! Vous avez un abonnement demi-tarif ?",
        "Le prochain train est supprimé. Qu'est-ce que vous préférez faire ?",
        "Le train pour Lausanne partira à huit heures dix de la voie sept.",
        {
            "un aller simple": "uma passagem só de ida",
            "la voie": "a via",
            "le demi-tarif": "o passe de meia tarifa",
        },
    ),
    "aluguel": (
        "Marcar com uma régie a visita de um apartamento em Lausanne.",
        "Vous appelez pour le deux-pièces et demie à louer ?",
        "La visite de jeudi est complète. Vous êtes libre vendredi matin ?",
        "Le loyer est de mille sept cents francs, charges comprises.",
        {
            "la régie": "a administradora do imóvel",
            "les charges": "os encargos",
            "le dossier de candidature": "a documentação da candidatura",
        },
    ),
    "entrevista": (
        "Apresentar uma realização profissional e negociar a disponibilidade em Genebra.",
        "Pouvez-vous me parler d'un projet dont vous êtes fier ?",
        "Le poste est à quatre-vingts pour cent à Genève. Est-ce envisageable ?",
        "Le deuxième entretien aura lieu mardi à onze heures en visioconférence.",
        {
            "un poste": "uma vaga ou um cargo",
            "le taux d'activité": "a porcentagem de jornada",
            "le délai de congé": "o prazo de aviso prévio",
        },
    ),
    "software": (
        "Explicar à equipe uma regressão, o impacto e a previsão de correção.",
        "Où en est la mise en production ?",
        "Le client veut une estimation avant midi. Que lui répond-on ?",
        "Depuis la dernière mise à jour, les commandes restent en attente.",
        {
            "déployer": "implantar",
            "un correctif": "uma correção",
            "revenir à la version précédente": "voltar à versão anterior",
        },
    ),
    "mercado": (
        "Pedir quantidades e conferir um preço no mercado de Genebra.",
        "Bonjour, il vous en faut combien ?",
        "Il ne reste que des barquettes de cinq cents grammes.",
        "Ça fait septante francs et nonante centimes en tout.",
        {
            "une barquette": "uma bandeja pequena",
            "le ticket de caisse": "o cupom fiscal",
            "un cornet": "uma sacola",
        },
    ),
    "restaurante": (
        "Reservar uma mesa em Lausanne e perguntar sobre o prato do dia.",
        "C'est pour le dîner ou pour le souper ?",
        "Nous n'avons plus de place en terrasse. La salle vous convient ?",
        "Le plat du jour coûte vingt-trois francs, boisson non comprise.",
        {
            "le dîner": "o almoço (uso suíço)",
            "le souper": "o jantar (uso suíço)",
            "l'addition": "a conta",
        },
    ),
    "academia": (
        "Pedir uma aula experimental e conciliar o treino com o trabalho.",
        "Vous aimeriez essayer quel cours ?",
        "Le cours du soir est complet. Je vous inscris sur liste d'attente ?",
        "La séance d'essai commence à dix-huit heures et demie au premier étage.",
        {
            "un abonnement": "um plano ou passe",
            "le vestiaire": "o vestiário",
            "une séance d'essai": "uma aula experimental",
        },
    ),
    "vlog": (
        "Gravar uma abertura de vlog sobre um passeio às margens do Léman.",
        "Tu nous emmènes où aujourd'hui ?",
        "Il se met à pleuvoir. Annonce un changement de programme.",
        "On se retrouve à Ouchy, juste à côté du débarcadère.",
        {
            "au bord du lac": "à beira do lago",
            "le débarcadère": "o cais de embarque",
            "ça vaut le détour": "vale a visita",
        },
    ),
    "amigos": (
        "Combinar um encontro informal depois do trabalho em Genebra.",
        "Ça te dit d'aller boire un verre après le boulot ?",
        "J'ai raté mon tram. On décale d'un quart d'heure ?",
        "On se retrouve devant la gare à dix-neuf heures moins le quart.",
        {
            "ça joue ?": "tudo bem assim?",
            "volontiers": "com prazer",
            "à tout à l'heure": "até daqui a pouco",
        },
    ),
}


DURACOES = (5, 15, 30, 45, 60)
NIVEIS = ("A1", "A2", "B1", "B2", "C1", "C2")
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
    cenas = perfil["scenarios"]
    ids = [c["id"] for c in cenas]
    if len(set(ids)) != len(ids) or set(ids) != set(CENARIOS):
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
    return validar(
        json.loads(
            Path(__file__).with_name("teacher_fr.json").read_text(encoding="utf-8")
        )
    )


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
