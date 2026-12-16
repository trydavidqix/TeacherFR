"""Servidor MCP local de uso individual. Transporte stdio."""

import asyncio
import threading
from functools import wraps

from mcp.server.fastmcp import FastMCP

import memoria
import pronuncia
import voz

mcp = FastMCP("Romandie", log_level="WARNING")

for funcao in (
    memoria.progresso,
    memoria.preferencias,
    memoria.relatorio,
    memoria.planejar,
    memoria.iniciar,
    memoria.marcar_etapa,
    memoria.vocabulario,
    memoria.revisar,
    memoria.registrar_erro,
    memoria.encerrar,
    memoria.backup,
):
    mcp.add_tool(funcao)


def em_thread(funcao):
    # Tanto a síntese como o PortAudio são bloqueantes para o servidor.
    @wraps(funcao)
    async def executar(*args, **kwargs):
        # Cancelar uma coroutine não encerra a thread do PortAudio.
        pedido = threading.Event()
        token = voz.PEDIDO.set(pedido)
        try:
            return await asyncio.to_thread(funcao, *args, **kwargs)
        except asyncio.CancelledError:
            pedido.set()
            if voz.ATIVO is pedido:
                voz.interromper()
            raise
        finally:
            voz.PEDIDO.reset(token)

    return executar


mcp.add_tool(em_thread(voz.ouvir))
mcp.add_tool(em_thread(voz.falar))
mcp.add_tool(em_thread(voz.turno))


def guardar_analise(aula: int, captura: str) -> dict[str, object]:
    """Guarde só métricas desta captura autorizada. Compare com a mesma frase, sem inferir melhora."""
    import json

    with memoria.banco() as db:
        memoria.aberta(db, aula)
        anterior = memoria._anterior(db, aula, "analise", captura)
        if anterior:
            return anterior
        if captura not in voz.CAPTURAS:
            raise ValueError("Captura inexistente ou expirada.")
        referencia, dados = voz.CAPTURAS[captura]
        ultima = db.execute(
            """SELECT metricas,count(*) OVER() AS quantidade FROM amostras
               WHERE referencia=? AND coalesce(json_extract(metricas,'$.protocolo'),'')=?
               ORDER BY instante DESC,rowid DESC LIMIT 1""",
            (referencia, dados.get("protocolo", "")),
        ).fetchone()
        db.execute(
            "INSERT INTO amostras VALUES(?,?,?,?,?)",
            (
                aula,
                captura,
                referencia,
                json.dumps(dados),
                memoria.iso(memoria.agora()),
            ),
        )
        antes = json.loads(ultima[0]) if ultima else {}
        diferenca = {
            k: round(dados[k] - antes[k], 3)
            for k in (
                "duracao_s",
                "fracao_falada",
                "contorno_final_semitons",
                "fonemas_por_segundo",
                "articulacao_fonemas_s",
            )
            if k in dados and k in antes
        }
        return memoria._salvar(
            db,
            aula,
            "analise",
            captura,
            {
                "captura": captura,
                "diferenca": diferenca,
                "amostras_compativeis": ultima[1] + 1 if ultima else 1,
                "anterior": antes.get("ipa_estimado"),
            },
        )


mcp.add_tool(pronuncia.exercicio)
mcp.add_tool(guardar_analise)
mcp.add_tool(memoria.desempenho)
mcp.add_tool(voz.interromper)

if __name__ == "__main__":
    mcp.run(transport="stdio")
