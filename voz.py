"""Entrada e saída de áudio sob demanda. Nenhuma gravação é salva."""

import asyncio
import os
import re
import subprocess
import tempfile
import threading
import time
import unicodedata
import uuid
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from filelock import FileLock
from pydantic import Field

import captura
import pronuncia

VOZES = {
    "Ariane": "fr-CH-ArianeNeural",
    "Fabrice": "fr-CH-FabriceNeural",
    "Francisca": "pt-BR-FranciscaNeural",
}
Voz = Literal["Ariane", "Fabrice", "Francisca"]
Idioma = Literal["fr", "pt", "auto"]
AUDIO = threading.Lock()
MODELO = "base"
PARAR = threading.Event()
PEDIDO = ContextVar("pedido_voz", default=None)
ATIVO = None
ULTIMO_SOM = 0.0
REPETIR_EDGE_APOS = {}
EM_USO = FileLock(str(Path(tempfile.gettempdir()) / "romandie-voz.lock"), timeout=0)
CAPTURAS = OrderedDict()
ULTIMOS = OrderedDict()
COMANDOS = {
    "repete": "repetir",
    "repita": "repetir",
    "repetez": "repetir",
    "mais devagar": "devagar",
    "plus lentement": "devagar",
    "traduz": "traduzir",
    "traduis": "traduzir",
    "explica em portugues": "explicar_pt",
    "fala apenas em frances": "so_fr",
    "so frances": "so_fr",
    "corrige minha pronuncia": "pronuncia",
    "sem legenda": "sem_legenda",
    "pausar": "pausar",
    "pausa": "pausar",
    "pause": "pausar",
    "pare": "pausar",
    "so texto": "texto",
    "continuar": "continuar",
    "continue": "continuar",
    "encerrar aula": "encerrar",
    "terminer le cours": "encerrar",
}


def comando(texto):
    sem_acentos = unicodedata.normalize("NFD", texto.lower())
    return COMANDOS.get(" ".join(re.sub("[^a-z ]", "", sem_acentos).split()))


def _guardar(cache, chave, valor):
    cache[chave] = valor
    if len(cache) > 12:
        cache.popitem(last=False)


@contextmanager
def exclusivo():
    global ATIVO
    if not AUDIO.acquire(blocking=False):
        raise RuntimeError("Áudio em uso. Aguarde o fim do turno.")
    try:
        PARAR.clear()
        ATIVO = PEDIDO.get()
        if ATIVO is not None and ATIVO.is_set():
            raise RuntimeError("Pedido cancelado antes de iniciar.")
        with EM_USO:
            yield
    finally:
        ATIVO = None
        AUDIO.release()


def interromper() -> dict[str, Any]:
    """Cancele o turno de áudio atual deste servidor. Não abre o microfone."""
    if not AUDIO.locked():
        return {"interrompido": False}
    PARAR.set()
    try:
        import sounddevice as sd

        sd.stop()
    except Exception:
        pass
    return {"interrompido": True}


@lru_cache(maxsize=1)
def modelo():
    from faster_whisper import WhisperModel

    return WhisperModel(
        MODELO, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True
    )


def preparar_modelo():
    from faster_whisper.utils import download_model

    download_model(MODELO)
    modelo()


def normalizar(amostras, taxa):
    import miniaudio
    import numpy as np

    if taxa != 16000:
        formato = miniaudio.SampleFormat.FLOAT32
        raw = miniaudio.convert_frames(
            formato, 1, taxa, amostras.tobytes(), formato, 1, 16000
        )
        amostras = np.frombuffer(raw, dtype=np.float32)
    return amostras.reshape(-1)


def transcrever(amostras, taxa, idioma):
    import numpy as np

    amostras = normalizar(amostras, taxa)
    if not amostras.size or np.max(np.abs(amostras)) < 0.001:
        return {"texto": "", "aviso": "Sem sinal. Confira o microfone."}
    segmentos, info = modelo().transcribe(
        amostras.reshape(-1),
        language=None if idioma == "auto" else idioma,
        initial_prompt="Genève, Lausanne, le Léman." if idioma == "fr" else None,
        beam_size=3,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    texto = " ".join(s.text.strip() for s in segmentos if s.no_speech_prob < 0.6)
    return {
        "texto": texto,
        "comando": comando(texto),
        "idioma": info.language,
        "aviso": "Confirme trechos incertos."
        if texto
        else "Fala não detectada. Repita.",
    }


def ouvir(
    idioma: Idioma = "fr",
    segundos: Annotated[int, Field(ge=2, le=60)] | None = None,
    referencia: Annotated[str, Field(min_length=1, max_length=180)] | None = None,
    evento: str | None = None,
    tipo: captura.Tipo = "conversa",
    autorizado: bool = False,
    adaptativa: bool = True,
) -> dict[str, Any]:
    """Capture um turno autorizado. Só passe autorizado=true após consentimento de voz nesta sessão."""
    if not autorizado:
        raise ValueError("Peça autorização para voz antes de captar.")
    limite = segundos if segundos is not None else captura.LIMITES[tipo]
    if not 2 <= limite <= 60:
        raise ValueError("Use 2 a 60 segundos.")
    with exclusivo():
        return _ouvir(idioma, limite, referencia, evento, tipo, adaptativa)


def _ouvir(idioma, limite, referencia, evento, tipo, adaptativa):
    if evento and ("ouvir", evento) in ULTIMOS:
        return ULTIMOS["ouvir", evento]
    try:
        import sounddevice as sd
        from faster_whisper.vad import get_vad_model

        modelo()
        get_vad_model()
        taxa = int(sd.query_devices(kind="input")["default_samplerate"])
        # Half-duplex e margem para a cauda do alto-falante.
        if PARAR.wait(max(0, ULTIMO_SOM + 0.28 - time.monotonic())):
            return {"interrompido": True}
        if os.name == "nt":
            import winsound

            winsound.Beep(880, 110)
            if PARAR.wait(0.08):
                return {"interrompido": True}
        if adaptativa:
            audio, fim = captura.gravar(
                sd, taxa, tipo, limite, PARAR.is_set, normalizar
            )
        else:
            audio = normalizar(
                sd.rec(
                    limite * taxa,
                    samplerate=taxa,
                    channels=1,
                    dtype="float32",
                    blocking=True,
                ),
                taxa,
            )
            fim = "fixo"
        if PARAR.is_set() or fim == "cancelado":
            return {"interrompido": True}
        resposta = transcrever(audio, 16000, idioma)
        resposta.update(fim=fim, duracao_audio_s=round(len(audio) / 16000, 3))
    except Exception as erro:
        if PARAR.is_set():
            return {"interrompido": True}
        return {
            "texto": "",
            "aviso": f"Falha de voz ({type(erro).__name__}). Confira Diagnostico.cmd e continue por texto.",
            "fim": "falha",
        }
    if PARAR.is_set():
        return {"interrompido": True}
    if referencia and not resposta.get("comando") and resposta.get("idioma") == "fr":
        try:
            analise = pronuncia.analisar(audio, referencia)
        except Exception as erro:
            analise = {
                "aviso": f"Análise indisponível ({type(erro).__name__}). Continue sem pontuação."
            }
        if PARAR.is_set():
            return {"interrompido": True}
        resposta["analise"] = analise
        if "duracao_s" in analise:
            chave = uuid.uuid4().hex
            _guardar(CAPTURAS, chave, (pronuncia.chave(referencia), analise))
            resposta["captura"] = chave
    if evento:
        _guardar(ULTIMOS, ("ouvir", evento), resposta)
    return resposta


@lru_cache(maxsize=1)
def motor_edge():
    import edge_tts

    # Some a cadeia de confiança do sistema à do certifi. Mantenha validação TLS.
    from edge_tts.network import SSL_CTX

    SSL_CTX.load_default_certs()
    return edge_tts


async def sintetizar(texto, voz, devagar):
    edge_tts = motor_edge()
    fala = edge_tts.Communicate(texto, VOZES[voz], rate="-20%" if devagar else "+0%")
    audio = bytearray()
    async for bloco in fala.stream():
        if bloco["type"] == "audio":
            audio.extend(bloco["data"])
    if not audio:
        raise RuntimeError("Edge sem áudio")
    return bytes(audio)


def reproduzir(audio):
    import miniaudio
    import numpy as np
    import sounddevice as sd

    taxa = int(sd.query_devices(kind="output")["default_samplerate"])
    pcm = miniaudio.decode(
        audio,
        output_format=miniaudio.SampleFormat.FLOAT32,
        nchannels=1,
        sample_rate=taxa,
    )
    if PARAR.is_set():
        return
    sd.play(np.asarray(pcm.samples), samplerate=taxa, blocking=True)


# Só o script fixo vai para -Command. O texto do aluno é dado, nunca código.
SAPI = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $s.GetInstalledVoices() | Where-Object { $_.Enabled } |
    ForEach-Object { $_.VoiceInfo }
$v = $voices | Where-Object { $_.Culture.Name -eq $env:ROM_LANG } | Select-Object -First 1
if (!$v) {
    $v = $voices | Where-Object {
        $_.Culture.TwoLetterISOLanguageName -eq $env:ROM_LANG.Substring(0,2)
    } | Select-Object -First 1
}
if (!$v) { throw 'Idioma ausente no Windows' }
$s.SelectVoice($v.Name)
$s.Rate = [int]$env:ROM_RATE
$s.Speak($env:ROM_TEXT)
Write-Output $v.Culture.Name
$s.Dispose()
"""


def falar_windows(texto, voz, devagar):
    if os.name != "nt":
        raise RuntimeError("SAPI requer Windows")
    ambiente = dict(
        os.environ,
        ROM_TEXT=texto,
        ROM_LANG=VOZES[voz][:5],
        ROM_RATE="-2" if devagar else "0",
    )
    with subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SAPI],
        env=ambiente,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        for _ in range(1000):
            if PARAR.is_set():
                proc.kill()
                return ""
            try:
                saida, _ = proc.communicate(timeout=0.1)
                if proc.returncode:
                    raise RuntimeError("Falha na voz SAPI")
                return saida.decode("ascii", "replace").strip()
            except subprocess.TimeoutExpired:
                continue
        proc.kill()
        raise TimeoutError("SAPI")


def falar(
    texto: Annotated[str, Field(min_length=1, max_length=450, pattern=r"\S")],
    voz: Voz = "Ariane",
    devagar: bool = False,
    online: bool = True,
    evento: str | None = None,
) -> dict[str, Any]:
    """Reproduza uma frase. Online envia o texto ao Edge. Offline usa Windows ou Piper pré-instalado."""
    with exclusivo():
        return _reproduzir_frase(texto, voz, devagar, online, evento)


def _reproduzir_frase(texto, voz, devagar, online, evento):
    if evento and ("falar", evento) in ULTIMOS:
        return ULTIMOS["falar", evento]
    global ULTIMO_SOM
    resultado = _falar(texto, voz, devagar, online)
    ULTIMO_SOM = time.monotonic()
    if PARAR.is_set():
        return {"motor": "interrompido"}
    if evento:
        _guardar(ULTIMOS, ("falar", evento), resultado)
    return resultado


def _falar(texto, voz, devagar, online):
    falha = None
    if online and time.monotonic() < REPETIR_EDGE_APOS.get(voz, 0):
        falha = "Aguardando nova tentativa"
    elif online:
        try:
            audio = asyncio.run(asyncio.wait_for(sintetizar(texto, voz, devagar), 15))
            reproduzir(audio)
            return {"motor": "Edge", "voz": VOZES[voz]}
        except Exception as exc:
            falha = type(exc).__name__
            REPETIR_EDGE_APOS[voz] = time.monotonic() + 45
    if PARAR.is_set():
        return {"motor": "interrompido"}
    try:
        cultura = falar_windows(texto, voz, devagar)
        return {"motor": "Windows", "idioma": cultura, "falha_edge": falha}
    except Exception as exc:
        falha_local = type(exc).__name__
    if PARAR.is_set():
        return {"motor": "interrompido"}
    try:
        import voz_local

        idioma = "pt" if voz == "Francisca" else "fr"
        reproduzir(voz_local.sintetizar(texto, idioma, devagar))
        return {
            "motor": "Piper",
            "idioma": "pt-BR" if idioma == "pt" else "fr-FR",
            "falha_edge": falha,
        }
    except Exception as exc:
        return {
            "motor": "texto",
            "falha_edge": falha,
            "falha_local": falha_local,
            "falha_piper": type(exc).__name__,
            "aviso": "Sem reprodução. Mostre o texto e suspenda a avaliação de escuta.",
        }


def turno(
    texto: Annotated[str, Field(min_length=1, max_length=450, pattern=r"\S")],
    evento: Annotated[str, Field(min_length=1, pattern=r"\S")],
    autorizado: bool = False,
    voz: Voz = "Ariane",
    idioma: Idioma = "fr",
    tipo: captura.Tipo = "conversa",
    devagar: bool = False,
    online: bool = True,
    referencia: Annotated[str, Field(min_length=1, max_length=180)] | None = None,
    segundos: Annotated[int, Field(ge=2, le=60)] | None = None,
) -> dict[str, Any]:
    """Modo contínuo autorizado. Uma fala e uma resposta, sem escuta de fundo. Use um evento novo por troca."""
    if not autorizado:
        raise ValueError("É necessário consentimento para o turno de voz.")
    limite = segundos if segundos is not None else captura.LIMITES[tipo]
    if not 2 <= limite <= 60:
        raise ValueError("Use 2 a 60 segundos.")
    with exclusivo():
        chave = ("turno", evento)
        if chave in ULTIMOS:
            return ULTIMOS[chave]
        saida = _reproduzir_frase(texto, voz, devagar, online, evento)
        resultado = {"saida": saida, "continuar": False}
        if saida["motor"] not in ("interrompido", "texto") and not PARAR.is_set():
            resposta = _ouvir(idioma, limite, referencia, evento, tipo, True)
            resultado.update(resposta)
            resultado["continuar"] = bool(resposta.get("texto")) and resposta.get(
                "comando"
            ) not in {"pausar", "texto", "encerrar"}
        _guardar(ULTIMOS, chave, resultado)
        return resultado
