"""Entrada e saída de áudio sob demanda. Nenhuma gravação é salva."""

import asyncio
import os
import subprocess
import threading
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field

VOZES = {
    "Ariane": "fr-CH-ArianeNeural",
    "Fabrice": "fr-CH-FabriceNeural",
    "Francisca": "pt-BR-FranciscaNeural",
}
Voz = Literal["Ariane", "Fabrice", "Francisca"]
Idioma = Literal["fr", "pt", "auto"]
AUDIO = threading.Lock()
MODELO = "base"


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


def transcrever(amostras, taxa, idioma):
    import miniaudio
    import numpy as np

    if taxa != 16000:
        formato = miniaudio.SampleFormat.FLOAT32
        raw = miniaudio.convert_frames(
            formato, 1, taxa, amostras.tobytes(), formato, 1, 16000
        )
        amostras = np.frombuffer(raw, dtype=np.float32)
    if not amostras.size or np.max(np.abs(amostras)) < 0.001:
        return {"texto": "", "aviso": "Sem sinal. Confira o microfone."}
    segmentos, info = modelo().transcribe(
        amostras.reshape(-1),
        language=None if idioma == "auto" else idioma,
        initial_prompt="Genève, Lausanne, le Léman." if idioma == "fr" else None,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    texto = " ".join(s.text.strip() for s in segmentos if s.no_speech_prob < 0.6)
    return {
        "texto": texto,
        "idioma": info.language,
        "aviso": "Confirme trechos incertos."
        if texto
        else "Fala não detectada. Repita.",
    }


def ouvir(
    idioma: Idioma = "fr", segundos: Annotated[int, Field(ge=2, le=30)] = 8
) -> dict[str, Any]:
    """Somente em aula por voz autorizada. Capture uma resposta após o sinal, por 2 a 30 s."""
    import sounddevice as sd

    with AUDIO:
        modelo()  # Carregue antes de sinalizar.
        taxa = int(sd.query_devices(kind="input")["default_samplerate"])
        if os.name == "nt":
            import winsound

            winsound.Beep(880, 150)
        dados = sd.rec(
            segundos * taxa, samplerate=taxa, channels=1, dtype="float32", blocking=True
        )
        return transcrever(dados, taxa, idioma)


async def sintetizar(texto, voz, devagar):
    import edge_tts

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
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SAPI],
        env=ambiente,
        capture_output=True,
        check=True,
        timeout=100,
    )
    return proc.stdout.decode("ascii", "replace").strip()


def falar(
    texto: Annotated[str, Field(min_length=1, max_length=450, pattern=r"\S")],
    voz: Voz = "Ariane",
    devagar: bool = False,
    online: bool = True,
) -> dict[str, Any]:
    """Reproduza uma frase. Online envia o texto ao Edge. Offline usa vozes SAPI do Windows."""
    with AUDIO:
        falha = None
        if online:
            try:
                audio = asyncio.run(
                    asyncio.wait_for(sintetizar(texto, voz, devagar), 15)
                )
                reproduzir(audio)
                return {"motor": "Edge", "voz": VOZES[voz]}
            except Exception as exc:
                falha = type(exc).__name__
        try:
            cultura = falar_windows(texto, voz, devagar)
            return {"motor": "Windows", "idioma": cultura, "falha_edge": falha}
        except Exception as exc:
            return {
                "motor": "texto",
                "falha_edge": falha,
                "falha_local": type(exc).__name__,
                "aviso": "Sem reprodução. Mostre o texto e suspenda a avaliação de escuta.",
            }
