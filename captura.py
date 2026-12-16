"""Segmentação em turnos. Só mantém o dispositivo aberto durante um pedido."""

from collections import deque
from typing import Literal

import numpy as np

Tipo = Literal["repeticao", "conversa", "fluencia", "entrevista"]
LIMITES = {"repeticao": 10, "conversa": 22, "fluencia": 45, "entrevista": 60}
SILENCIO = {"repeticao": 8, "conversa": 12, "fluencia": 18, "entrevista": 21}
BLOCO = 1536  # 96 ms, três janelas do Silero


def segmentar(blocos, tipo, parar):
    from faster_whisper.vad import get_vad_model

    modelo = get_vad_model()
    contexto = deque(maxlen=10)
    fala = []
    calado = consecutivos = 0
    motivo = "limite"
    for i, bloco in enumerate(blocos):
        if parar():
            return np.empty(0, dtype="float32"), "cancelado"
        contexto.append(bloco)
        # O Silero incluído no faster-whisper recebe múltiplos de 512.
        prob = modelo(np.concatenate(contexto))
        ativo = np.max(prob[-3:]) >= 0.5
        if not fala:
            consecutivos = consecutivos + 1 if ativo else 0
            if consecutivos >= 2:
                fala.extend(list(contexto)[-5:])
            elif i >= 82:
                break
        else:
            fala.append(bloco)
            calado = 0 if ativo else calado + 1
            if calado >= SILENCIO[tipo]:
                fala = fala[: len(fala) - calado + 2]
                motivo = "fim_da_fala"
                break
    if parar():
        return np.empty(0, dtype="float32"), "cancelado"
    if not fala:
        return np.empty(0, dtype="float32"), "sem_fala"
    return np.concatenate(fala), motivo


def gravar(sd, taxa, tipo, limite, parar, normalizar):
    n = round(taxa * BLOCO / 16000)

    def entrada(stream):
        for _ in range(int(limite * taxa / n)):
            if parar():
                break
            bloco, perda = stream.read(n)
            if perda:
                raise RuntimeError(
                    "Perda de áudio. Confira o dispositivo e tente novamente."
                )
            x = normalizar(bloco, taxa)[:BLOCO]
            yield np.pad(x, (0, BLOCO - len(x)))

    with sd.InputStream(samplerate=taxa, channels=1, dtype="float32") as stream:
        return segmentar(entrada(stream), tipo, parar)
