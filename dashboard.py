"""Painel local em memória. Sem telemetria, CDN, gravação em disco ou API pública."""

import json
import secrets
import webbrowser
from collections import Counter, defaultdict
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import memoria as m
import pedagogia as ped
from curso import perfil


def dados():
    agora = m.agora()
    with m.banco() as db:
        perfis = m._habilidades(db)
        aulas = m.linhas(
            db, "SELECT id,cenario,nivel,inicio,fim FROM aulas ORDER BY id"
        )
        ultimo = db.execute(
            "SELECT corpo FROM relatorios ORDER BY aula DESC LIMIT 1"
        ).fetchone()
        agenda = json.loads(ultimo[0])["planejamento"] if ultimo else None
        aberta = db.execute(
            "SELECT sessoes.plano FROM sessoes JOIN aulas ON aulas.id=sessoes.aula WHERE fim IS NULL"
        ).fetchone()
        if aberta:
            agenda = json.loads(aberta[0]).get("planejamento", agenda)
        eventos = list(ped.tentativas(db))
        limite = (agora.date() - timedelta(days=89)).isoformat()
        rels = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT corpo FROM relatorios JOIN aulas ON aulas.id=relatorios.aula WHERE fim>=? ORDER BY fim",
                (limite,),
            )
        ]
        segundos = Counter()
        for instante, tempo in db.execute("SELECT instante,segundos FROM atividade"):
            segundos[instante[:10]] += tempo
        dias = Counter(r["fim"][:10] for r in aulas if r["fim"])
        periodos = {}
        for janela in (7, 30, 90):
            datas = [
                (agora.date() - timedelta(days=i)).isoformat()
                for i in reversed(range(janela))
            ]
            avaliacoes = [r for r in rels if r["fim"][:10] >= datas[0]]
            revisoes = m.linhas(
                db,
                "SELECT r.nota,r.instante FROM revisoes r WHERE r.instante>=? AND EXISTS(SELECT 1 FROM revisoes t WHERE t.cartao=r.cartao AND t.id<r.id)",
                datas[0],
            )
            atividade = [
                {"data": d, "s": round(segundos[d]), "aulas": dias[d]} for d in datas
            ]
            series = {}
            for h in perfis:
                serie = []
                for rel in avaliacoes:
                    x = rel["competencias"][h]
                    if any(
                        e["aula"] == rel["aula"]
                        and e["habilidade"] == h
                        and e["resultado"] not in ped.INCERTOS
                        and e["confianca"] >= 0.5
                        for e in eventos
                    ):
                        serie.append([rel["fim"][:10], x["pontos"], x["nivel"]])
                series[h] = serie
            periodos[janela] = {
                "dias": atividade,
                "series": series,
                "revisoes": len(revisoes),
                "lembradas": sum(r["nota"] >= 2 for r in revisoes),
                "tempo": round(sum(segundos[d] for d in datas)),
                "aulas": sum(dias[d] for d in datas),
            }
        sons = defaultdict(list)
        for linha in db.execute(
            "SELECT referencia,metricas,instante FROM amostras ORDER BY instante"
        ):
            x = json.loads(linha["metricas"])
            if not x.get("protocolo"):
                continue
            sons[(linha["referencia"], x["protocolo"])].append(
                {
                    "dia": linha["instante"][:10],
                    "tempo": x.get("duracao_s"),
                    "ritmo": x.get("fonemas_por_segundo"),
                    "articulacao": x.get("articulacao_fonemas_s"),
                    "pausas": len(x.get("pausas_s", [])),
                    "som": x.get("som"),
                }
            )
        erros = m.linhas(
            db,
            "SELECT padrao,count(*) AS vezes FROM erros GROUP BY padrao HAVING count(*)>=2 ORDER BY vezes DESC LIMIT 8",
        )
        # Última produção por termo, sem transformar exposição ou tentativa incerta em domínio.
        producoes = {
            r["conteudo"]: r
            for r in eventos
            if r["habilidade"] == "vocabulário"
            and r["instante"][:10] >= limite
            and r["modalidade"] in ("oral", "escrita")
            and r["resultado"] not in ped.INCERTOS
            and r["confianca"] >= 0.7
        }
        ativos = [x for x, v in producoes.items() if ped.certa(v)]
        return {
            "hoje": agora.date().isoformat(),
            "perfis": {
                h: {
                    k: v[k]
                    for k in (
                        "nivel",
                        "pontos",
                        "confianca",
                        "evidencias",
                        "objetivo",
                        "subdivisao",
                        "cor",
                        "conteudos",
                        "ultima_avaliacao",
                    )
                }
                for h, v in perfis.items()
            },
            "nivel": next((a["nivel"] for a in reversed(aulas) if a["fim"]), None),
            "periodos": periodos,
            "agenda": agenda,
            "erros": erros,
            "vocabulario": len(ativos),
            "vencidos": db.execute(
                "SELECT count(*) FROM cartoes WHERE vencimento<=?", (m.iso(agora),)
            ).fetchone()[0],
            "sons": [{"frase": k[0], "amostras": v} for k, v in sons.items()],
            "ultimas": [
                {"dia": a["fim"][:10], "tema": perfil()[a["cenario"]]["name"]}
                for a in reversed(aulas)
                if a["fim"]
            ][:5],
        }


def render(payload, nonce):
    texto = Path(__file__).with_name("painel.html").read_text(encoding="utf-8")
    # JSON em elemento inerte. Os textos do banco só entram no DOM via textContent.
    return (
        texto.replace("@@NONCE@@", nonce)
        .replace(
            "@@DADOS@@",
            json.dumps(payload, ensure_ascii=True, allow_nan=False).replace(
                "<", r"\u003c"
            ),
        )
        .encode()
    )


def servidor():
    rota = "/" + secrets.token_urlsafe(24)

    class Painel(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if (
                self.path != rota
                or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
            ):
                self.send_error(404)
                return
            nonce = secrets.token_hex(18)
            resultado = render(dados(), nonce)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.send_header("Content-Length", str(len(resultado)))
            self.end_headers()
            self.wfile.write(resultado)

    http = ThreadingHTTPServer(("127.0.0.1", 0), Painel)
    return http, f"http://127.0.0.1:{http.server_port}{rota}"


if __name__ == "__main__":
    http, url = servidor()
    with http:
        print("Painel privado. Ctrl+C para fechar.", url, flush=True)
        webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
